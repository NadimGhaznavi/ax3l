"""Give Astra a prompt and Snake Lab's live native reporting tools."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys

from ax3l.app.ManagedSession import managed
from ax3l.interface.Agents import Agents
from ax3l.entities.RenderedPrompt import RenderedPrompt
from ax3l.interface.Astra import Astra
from ax3l.interface.SnakeLabMcp import reporting
from ax3l.presentation.AstraPrompts import AstraPrompts
from evaluation.score_experiment import EPOCHS, SEEDS


def trial_input(directory: Path, name: str) -> str:
    path = directory / name
    text = path.read_bytes().decode("utf-8")
    if not text.strip():
        raise ValueError(f"Empty prompt input: {path}")
    if path.suffix == ".json":
        json.loads(text)
    return text


def functions(tools):
    # Preserve optional MCP parameters such as limit and offset.
    return [dict(type="function", name=t["name"], description=t["description"],
                 parameters=t["inputSchema"], strict=False) for t in tools]


def final_text(output):
    text = "".join(part["text"] for item in output if item["type"] == "message"
                   for part in item["content"] if part["type"] == "output_text")
    if not text.strip():
        raise ValueError("Astra returned neither a tool call nor an answer")
    return text


async def converse(prompt, lab, astra, record):
    history = [{"role": "user", "content": prompt}]
    tools = functions(lab.tools.values())
    record("start", dict(prompt=prompt, catalog=list(lab.tools.values())))
    seen = set()
    while True:
        output = astra.turn(history, tools, record)
        # Carry the entire provider output in memory, including opaque state.
        history.extend(output)
        record("output", [item for item in output if item["type"] in ("message", "function_call")])
        calls = [item for item in output if item["type"] == "function_call"]
        if not calls:
            return final_text(output)
        for call in calls:
            ident = call["call_id"]
            if not isinstance(ident, str) or not ident or ident in seen:
                raise ValueError("Invalid or repeated native call ID")
            seen.add(ident)
            result = await lab.call(call["name"], json.loads(call["arguments"]))
            reply = dict(type="function_call_output", call_id=ident,
                         output=json.dumps(result, ensure_ascii=False, allow_nan=False))
            record("result", reply)
            history.append(reply)


def usage_summary(prompt: str, answer: str, receipts: list[dict]) -> dict:
    """Exclude private provider and journal identifiers from the review record."""
    counters = ("input_tokens", "output_tokens", "total_tokens")
    fields = ("application", "model", "effective_model", "status", "started_at", "finished_at",
              "duration_ms", "prompt_bytes", "response_bytes", "first_text_ms",
              "cached_input_tokens", "cache_write_input_tokens", "reasoning_output_tokens", *counters)
    calls = [dict(sequence=i, **{key: row[key] for key in fields}) for i, row in enumerate(receipts, 1)]
    return dict(scope="ax3l6/dev", store=False, stream=True, calls=calls,
                prompt_sha256=sha256(prompt.encode()).hexdigest(),
                response_sha256=sha256(answer.encode()).hexdigest(),
                totals={key: sum(row[key] for row in calls) for key in counters})


async def run(prompt: str, directory: Path, *, manifest: dict | None = None, use_agents=False):
    if not prompt.strip():
        raise ValueError("Expected a nonempty prompt")
    directory.mkdir(mode=0o700)
    (directory / "prompt.md").write_bytes(prompt.encode())
    if manifest is not None:
        (directory / "prompt.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    receipts = []
    with (directory / "session.jsonl").open("x", encoding="utf-8") as stream:
        def record(event, value):
            print(json.dumps({event: value}, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
            if event == "usage":
                receipts.append(value)
                print(f"Metered turn: {value['total_tokens']} tokens", file=sys.stderr)
            if event == "output":
                for item in value:
                    if item["type"] == "function_call":
                        print("Calling", item["name"], file=sys.stderr)

        astra = Astra()
        if use_agents:
            answer, session = await managed(prompt, astra, Agents(), record)
        else:
            async with reporting() as lab:
                answer = await converse(prompt, lab, astra, record)
    (directory / "answer.md").write_text(answer, encoding="utf-8")
    summary = usage_summary(prompt, answer, receipts)
    if use_agents:
        summary.pop("store")
        summary.update(session, stream=False)
    (directory / "usage.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(answer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--session", type=Path, help="Send to Astra and save in a new private directory")
    mode.add_argument("--preview", action="store_true", help="Write only the exact prompt to stdout offline")
    mode.add_argument("--managed", type=Path, metavar="DIR", help="Run one managed project session")
    mode.add_argument("--prepare-agents", action="store_true", help="Check project access and provision persistent stores")
    templates = parser.add_mutually_exclusive_group()
    templates.add_argument("--experiment", type=Path, metavar="DIR", help="Trial with defaults.json")
    templates.add_argument("--feedback", type=Path, metavar="DIR",
                           help="Trial with context.md, plan.md and observations.json")
    parser.add_argument("files", type=Path, nargs="*", help="Literal files instead of a template, in order")
    args = parser.parse_args()
    if args.prepare_agents:
        if args.files or args.experiment or args.feedback:
            parser.error("Preparation does not send prompts")
        astra = Astra()
        api = Agents()
        api.check(astra.settings.MODEL)
        api.stores(prepare=True)
        print("Verified Astra model access, Agents endpoint and both stores.")
        return
    if bool(args.files) == bool(args.experiment or args.feedback):
        parser.error("Choose one template or supply literal files")

    rendered: RenderedPrompt | None = None
    if args.experiment:
        rendered = AstraPrompts().experiment(defaults=trial_input(args.experiment, "defaults.json"),
                                             epochs=EPOCHS, seed_count=SEEDS)
    elif args.feedback:
        rendered = AstraPrompts().feedback(context=trial_input(args.feedback, "context.md"),
                                           submission=trial_input(args.feedback, "plan.md"),
                                           observations=trial_input(args.feedback, "observations.json"))
    prompt = rendered.text if rendered else b"".join(path.read_bytes() for path in args.files).decode()
    if args.preview:
        if not prompt.strip():
            parser.error("Expected a nonempty prompt")
        sys.stdout.buffer.write(prompt.encode())
    else:
        asyncio.run(run(prompt, args.managed or args.session, use_agents=bool(args.managed),
                        manifest=rendered.manifest() if rendered else None))


if __name__ == "__main__":
    main()
