"""Run one Astra research turn in a fresh OpenAI-managed session."""

import asyncio
from collections import Counter
from contextlib import AsyncExitStack
from time import monotonic

from ax3l.interface.Agents import Agents, encode, identifier
from ax3l.interface.SnakeLabMcp import reporting
from ax3l.interface.SourceCopy import SourceCopy


def configuration(prompt, model, stores, catalog):
    # Agents function definitions use the original MCP schema without Responses' strict field.
    functions = [dict(type="function", name=t["name"], description=t["description"],
                      parameters=t["inputSchema"]) for t in catalog.values()]
    agent = dict(model=model, reasoning=dict(effort="persistent"),
                 experimental=dict(time_awareness=True), tools=stores + functions)
    return dict(agent=agent, environment=dict(type="none"), input=prompt, stream=False)


def confirm_agent(session, requested):
    agent = session["agent"]
    if (agent["model"] != requested["model"] or agent["reasoning"]["effort"] != "persistent"
            or agent["experimental"]["time_awareness"] is not True):
        raise ValueError("The managed session did not confirm the requested Astra settings")
    for tool in requested["tools"]:
        key = "name" if tool["type"] == "function" else "store_id"
        if not any(t["type"] == tool["type"] and t.get(key) == tool[key] for t in agent["tools"]):
            raise ValueError("The managed session did not confirm the requested tools")


async def results(actions, catalog, record, submitted, source: SourceCopy | None):
    """An accepted result may still be listed while the service resumes the turn."""
    pending = []
    for action in actions:
        if action["type"] != "function_call" or action["name"] not in catalog:
            raise ValueError("Unexpected action from the managed session")
        key = identifier(action["turn_id"]), identifier(action["call_id"])
        if key in submitted:
            original, sent = submitted[key]
            if original != action or monotonic() - sent > 60:
                raise ValueError("Changed or unacknowledged function call. Inspect the session")
            continue
        pending.append(action)
        submitted[key] = action, monotonic()
    if not pending:
        return []
    events = []
    # Discover again after any long period of reasoning rather than holding an idle SSH channel.
    async with AsyncExitStack() as stack:
        lab = None
        for action in pending:
            name = action["name"]
            record("call", action)
            if source and name == source.name:
                result = source.read(action["arguments"])
            else:
                if lab is None:
                    lab = await stack.enter_async_context(reporting())
                if lab.tools.get(name) != catalog[name]:
                    raise ValueError("Snake Lab catalog changed during the session")
                result = await lab.call(name, action["arguments"])
            event = dict(type="agent.session.input.tool_result", turn_id=action["turn_id"],
                         call_id=action["call_id"], success=True, output=encode(result).decode())
            record("result", event)
            events.append(event)
    return events


def answer(items, record):
    messages = []
    counts = Counter()
    for item in items:
        kind = item["type"]
        counts[kind] += 1
        if kind == "message":
            record("message", item)
            if (item["role"] == "assistant" and item["status"] == "completed"
                    and item.get("phase") != "commentary"):
                messages.append("".join(p["text"] for p in item["content"] if p["type"] == "output_text"))
    if not messages or not messages[-1].strip():
        raise ValueError("No completed assistant answer in the managed session")
    return messages[-1], dict(counts)


async def managed(prompt, astra, api: Agents, record, source: SourceCopy | None = None):
    stores = api.stores()
    async with reporting() as lab:
        catalog = source.catalog(lab.tools) if source else lab.tools
    request = configuration(prompt, astra.settings.MODEL, stores, catalog)
    record("start", request)
    submitted = {}
    data = encode(request)
    with astra.metered(data, record, effort="persistent") as (metrics, _):
        session = api.start(data)
        ident = identifier(session["id"])
        metrics.provider_id = ident
        record("session", dict(id=ident, agent=session["agent"]))
        confirm_agent(session, request["agent"])
        while True:
            if session["id"] != ident:
                raise ValueError("Unexpected agent session ID")
            status = session["status"]
            if status not in ("in_progress", "requires_action"):
                break
            if status == "requires_action":
                if not session["required_actions"]:
                    raise ValueError("Missing pending actions")
                events = await results(session["required_actions"], catalog, record, submitted, source)
                if events:
                    api.submit(ident, events)
            await asyncio.sleep(2)
            session = api.session(ident)

        # Usage is cumulative. Intermediate snapshots and tool submissions are not new turns.
        record("outcome", dict(status=status, usage=session.get("usage"),
                               spend_control=session.get("spend_control"), error=session.get("error")))
        astra.measure(dict(id=ident, model=session["agent"]["model"], usage=session.get("usage")), metrics)
        if status != "idle" or session.get("error"):
            raise RuntimeError("Managed session did not complete. Inspect the private outcome")
        if (metrics.input_tokens is None or metrics.output_tokens is None
                or metrics.input_tokens + metrics.output_tokens != session["usage"]["total_tokens"]):
            raise ValueError("Incomplete or inconsistent session usage")
        text, counts = answer(api.items(ident), record)
        metrics.response_bytes = len(text.encode())
    return text, dict(api="agents", effort="persistent", time_awareness=True, items=counts,
                      function_calls=len(submitted), spend_control=session.get("spend_control"))
