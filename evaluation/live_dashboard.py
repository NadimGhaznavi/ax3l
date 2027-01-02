"""Read completed Snake Lab episodes and scoped journal receipts outside the web container."""

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import UUID

from ax3l.interface.Astra import Astra
from ax3l.interface.SnakeLabMcp import reporting
from evaluation.score_experiment import ROOT, TRIAL, current
from evaluation.serve_dashboard import FEED_LIMIT


CONTEXT = Path.home() / ".local/state/ax3l6/dashboard/current.json"


def associate(trial, transaction, path=CONTEXT):
    """Only a trial name and the scoped receipt key stay on the evaluation host."""
    if trial.resolve().parent != ROOT or not re.fullmatch(r"uc06-[0-9]+", trial.name):
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    publish(path, dict(trial=trial.name, transaction=str(UUID(transaction))))


def association(path=CONTEXT):
    if not path.exists():
        return None
    context = json.loads(path.read_text())
    if not re.fullmatch(r"uc06-[0-9]+", context["trial"]):
        raise ValueError("Invalid active trial")
    return ROOT / context["trial"], str(UUID(context["transaction"]))


def accounting(rows):
    """Estimate Standard short-context text costs at the 30-minute write rate."""
    counts = Counter()
    ids = set()
    for row in rows:
        key = row["transaction_id"]
        if key in ids or row["application"] != "ax3l6":
            raise ValueError("Invalid journal scope or repeated transaction")
        ids.add(key)
        if row["status"] == "pending":
            counts["pending"] += 1
            continue
        inputs, outputs = row["input_tokens"], row["output_tokens"]
        if inputs is None or outputs is None:
            counts["missing"] += 1
            continue
        if inputs + outputs != row["total_tokens"] or min(inputs, outputs) < 0:
            raise ValueError("Inconsistent journal token counts")
        counts["input"] += inputs
        counts["output"] += outputs
        counts["receipts"] += 1
        cached, writes = row["cached_input_tokens"], row["cache_write_input_tokens"]
        if row["model"] != "gpt-6.3-astra" or cached is None:
            counts["unpriced"] += 1
            continue
        if writes is None:
            writes = inputs - cached
            counts["assumed_writes"] += 1
        fresh = inputs - cached - writes
        if min(cached, writes, fresh) < 0:
            raise ValueError("Inconsistent token breakdown")
        # Tenths of a microdollar. Cached and reasoning tokens are subsets.
        counts["cost"] += 80 * fresh + 4 * cached + 100 * writes + 400 * outputs
    return dict(input=counts["input"], output=counts["output"], pending=counts["pending"],
                missing=counts["missing"], assumed_writes=counts["assumed_writes"],
                estimated_usd=(counts["cost"] / 10_000_000
                               if counts["receipts"] and not counts["unpriced"] else None))


async def query(lab, sql):
    rows = []
    while True:
        reply = await lab.call("query", {"sql": sql, "limit": 1000, "offset": len(rows)})
        if reply.get("isError") is not False:
            raise ValueError("Reporting query failed")
        page = json.loads(reply["content"][0]["text"])
        rows.extend(page["rows"])
        if page["next_offset"] is None:
            return rows
        if not page["rows"] or page["next_offset"] != len(rows):
            raise ValueError("Unexpected reporting cursor")


def binding(path):
    """Match trusted experiment membership to the exact immutable report in Snake Lab."""
    record = json.loads(path.read_text())
    if path.parent.parent == TRIAL:
        ident = "archive-" + path.stem
    else:
        report = record["result"]
        ident = report.pop("simulation_id")
        del report["duplicate"]
        del record["example"]
    if not re.fullmatch("[a-z0-9][a-z0-9_.-]{0,127}", ident):
        raise ValueError("Invalid simulation identifier")
    digest = sha256(json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())
    return ident, digest.hexdigest()


async def database_run(lab, path, checked):
    ident, digest = binding(path)
    rows = await query(lab, "SELECT e.episode, e.score, e.steps, e.outcome FROM episodes e "
                       "JOIN simulations s ON e.simulation_id=s.simulation_id "
                       f"WHERE s.simulation_id='{ident}' AND s.report_sha256='{digest}' ORDER BY e.episode")
    if not rows or any(row["episode"] != i for i, row in enumerate(rows, 1)):
        raise ValueError("Expected an indexed report with ordered episodes")
    scores = [row["score"] for row in rows]
    result = dict(seed=checked["seed"], epochs=len(rows), scores=scores, high_score=max(scores),
                  peak_episode=scores.index(max(scores)) + 1, moves=sum(row["steps"] for row in rows),
                  outcomes=dict(Counter(row["outcome"] for row in rows)))
    if any(checked[k] != v for k, v in result.items()):
        raise ValueError("Database episodes do not match the submitted run")
    return result


async def collect(lab, journal, trials, active=None):
    records = []
    for directory in trials:
        name = directory.name
        if not re.fullmatch(r"uc06-[0-9]+", name):
            raise ValueError("Expected an Ax3l trial directory")
        usage = directory / "usage.json"
        accounts = []
        if active and directory == active[0]:
            accounts = journal(active[1])
        elif usage.exists():
            calls = json.loads(usage.read_text())["calls"]
            dates = {r["started_at"] for r in calls}
            accounts = [r for r in journal() if r["started_at"] in dates]
            if len(accounts) != len(calls):
                raise ValueError("Journal entries do not match this trial")
        reading = accounting(accounts)
        scored = current(directory) if (directory / "config.json").exists() else dict(runs=[], eligible=0, kpi=None)
        runs = [await database_run(lab, directory / "runs" / f"{run['seed']}.json", run)
                for run in scored["runs"]]
        records.append(dict(id="UC-06-" + name.split("-")[1],
                            outside_experiment=scored.get("outside_experiment", False),
                            runs=runs, kpi=scored["kpi"], eligible=scored["eligible"], usage=reading,
                            tokens=None if not accounts or reading["pending"] or reading["missing"]
                            else reading["input"] + reading["output"]))
    return dict(updated=datetime.now(timezone.utc).isoformat(), records=records)


def publish(path, feed):
    data = json.dumps(feed, allow_nan=False, separators=(",", ":"))
    if len(data.encode()) > FEED_LIMIT:
        raise ValueError("Feed exceeds the 512 KiB delivery limit")
    with NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--active", nargs=2, metavar=("TRIAL", "SESSION"), type=Path)
    args = parser.parse_args()
    active = association() if not args.active else None
    trials = [TRIAL]
    for directory in sorted(ROOT.glob("uc06-*")):
        if directory != TRIAL and (directory / "runs").is_dir():
            trials.append(directory)
    if args.active:
        trial, session = args.active
        with (session / "session.jsonl").open() as stream:
            first = next(item for line in stream if "begin" in (item := json.loads(line)))
        active = trial.resolve(), first["begin"]["transaction_id"]
    if active and active[0] not in trials:
        trials.append(active[0])
    async with reporting() as lab:
        feed = await collect(lab, Astra().client.usage, trials, active)
    publish(args.output, feed)


if __name__ == "__main__":
    asyncio.run(main())
