"""UC-06 scoring and the game history shared by Astra and the UC-04 dashboard."""

from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
TRIAL = ROOT / "uc06-04"
EPOCHS = 1500
SEEDS = 3


def simulation(record: dict) -> dict:
    """Only a complete, internally consistent run can supply a peak."""
    request, result = record["request"], record["result"]
    seed, count = request["seed"], request["epochs"]
    if (type(seed) is not int or seed < 0 or type(count) is not int or count < 1
            or result.get("ok") is not True or result.get("status") != "completed"
            or result.get("duplicate") is not False):
        raise ValueError("Expected a completed, independent simulation")
    rows, summary = result["epochs"], result["summary"]
    if len(rows) != count or any(row["episode"] != i for i, row in enumerate(rows, 1)):
        raise ValueError(f"Missing or unordered episodes for seed {seed}")
    scores = [row["score"] for row in rows]
    if any(type(s) is not int or s < 0 for s in scores):
        raise ValueError(f"Invalid score for seed {seed}")
    if any(type(row["steps"]) is not int or row["steps"] < 1
           or not math.isfinite(row["reward"])
           or (row["loss"] is not None and not math.isfinite(row["loss"])) for row in rows):
        raise ValueError(f"Invalid episode for seed {seed}")
    totals = dict(epochs=count, completed_epochs=count, high_score=max(scores),
                  total_steps=sum(row["steps"] for row in rows),
                  total_reward=sum(row["reward"] for row in rows), last_loss=rows[-1]["loss"],
                  epsilon_injections=sum(row["epsilon_injections"] for row in rows),
                  epsilon_nice_injections=sum(row["epsilon_nice_injections"] for row in rows))
    if any(summary[k] != v for k, v in totals.items()):
        raise ValueError(f"Inconsistent summary for seed {seed}")
    return dict(seed=seed, epochs=count, high_score=max(scores), peak_episode=scores.index(max(scores)) + 1,
                first_peak=rows[scores.index(max(scores))],
                moves=totals["total_steps"], outcomes=dict(Counter(row["outcome"] for row in rows)),
                scores=scores)


def experiment(records: list[dict]) -> dict:
    """Exclude exploration, never select a best three or pool different policies."""
    runs = [simulation(record) for record in records]
    qualified = [record for record in records if record["request"]["epochs"] == EPOCHS]
    scored = [run for run in runs if run["epochs"] == EPOCHS]
    if len({r["seed"] for r in scored}) != len(scored) or len(scored) > SEEDS:
        raise ValueError("Scoring requires exactly three different master seeds")
    if scored:
        def identity(record):
            return (record["example"], record["sources"],
                    {k: v for k, v in record["request"].items() if k != "seed"})
        if any(identity(r) != identity(qualified[0]) for r in qualified[1:]):
            raise ValueError("Different configurations or sources cannot share a KPI")
    kpi = mean(r["high_score"] for r in scored) if len(scored) == SEEDS else None
    return dict(kpi=kpi, eligible=len(scored), runs=runs)


def submission(directory: Path) -> tuple[list[int], dict]:
    """Read the seed or seed list and the requested overrides separately."""
    config = json.loads((directory / "config.json").read_text())
    seeds = config.pop("seed")
    if type(seeds) is int:
        seeds = [seeds]
    if not isinstance(seeds, list) or not seeds or any(type(s) is not int or s < 0 for s in seeds):
        raise ValueError("Expected one or more nonnegative integer seeds")
    if len(set(seeds)) != len(seeds):
        raise ValueError("Repeated master seed")
    return seeds, config


def current(directory: Path = TRIAL) -> dict:
    """Use the exact manifest and screened source bytes for this submission."""
    seeds, config = submission(directory)
    expected = json.loads((directory / "defaults.json").read_text())
    for key, value in config.items():
        if isinstance(value, dict):
            expected[key].update(value)
        else:
            expected[key] = value
    sources = {role: sha256((directory / f"{role}.py").read_bytes()).hexdigest()
               for role in ("model", "replay", "training")}
    records = []
    for seed in seeds:
        path = directory / "runs" / f"{seed}.json"
        if not path.exists():
            continue
        record = json.loads(path.read_text())
        expected["seed"] = seed
        if (record["sources"] != sources or record["example"] != directory.name
                or any(record["request"].get(k) != v for k, v in expected.items())):
            raise ValueError(f"Report does not match submission for seed {seed}")
        records.append(record)
    result = experiment(records)
    disposition = directory / "disposition.json"
    if disposition.exists():
        review = json.loads(disposition.read_text())
        if review["status"] != "outside_experiment" or not review["reason"].strip():
            raise ValueError("Unknown trial disposition")
        result.update(outside_experiment=True, eligible=0, kpi=None)
    return result


def observations(trial: dict) -> dict:
    """Lossless score frequencies and compact measured context for the feedback call."""
    return dict(kpi=trial["kpi"], runs=[
        {k: v for k, v in run.items() if k != "scores"} |
        {"score_frequency": {str(score): n for score, n in sorted(Counter(run["scores"]).items())}}
        for run in trial["runs"]
    ])


if __name__ == "__main__":
    print(json.dumps(observations(current()), allow_nan=False, separators=(",", ":")))
