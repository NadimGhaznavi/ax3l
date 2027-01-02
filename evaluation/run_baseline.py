"""Local Ax3l 6.x evaluation against Snake Lab 4.x's Python prototype API."""

import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
from unittest.mock import patch

DEFAULT = Path(__file__).resolve().parent / "default-0.0.0"
REVIEWED = DEFAULT.parent / "uc06-01"
REVISED = DEFAULT.parent / "uc06-03"


@contextmanager
def disposable_catalogue():
    """Use Snake Lab's E1 fixture only with a new private Unix socket."""
    from tests.test_e1_catalogue import CatalogueTests

    with tempfile.TemporaryDirectory(prefix="ax3l6-", dir="/tmp") as directory:
        root = Path(directory)
        data = root / "data"
        socket = root / "db.sock"
        subprocess.run(["/usr/bin/mariadb-install-db", "--no-defaults", f"--datadir={data}",
                        "--auth-root-authentication-method=normal", "--skip-test-db"],
                       check=True, stdout=subprocess.DEVNULL)
        with (root / "server.log").open("w") as log, subprocess.Popen(
            ["/usr/sbin/mariadbd", "--no-defaults", f"--datadir={data}", "--skip-networking",
             f"--socket={socket}", f"--pid-file={root / 'db.pid'}", "--innodb-buffer-pool-size=64M"],
            stdout=log, stderr=subprocess.STDOUT,
        ) as server:
            try:
                deadline = time.monotonic() + 25
                while subprocess.run(["/usr/bin/mariadb-admin", "--no-defaults", "--user=root",
                                      f"--socket={socket}", "--protocol=socket", "ping"],
                                     capture_output=True).returncode:
                    if server.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError((root / "server.log").read_text())
                    time.sleep(0.1)
                with patch.dict(os.environ, SNAKELAB_TEST_DB_SOCKET=str(socket)):
                    os.environ.pop("SNAKELAB_TEST_GALERA", None)
                    fixture = CatalogueTests()
                    try:
                        fixture.setUp()
                        yield fixture
                    finally:
                        fixture.doCleanups()
            finally:
                server.terminate()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def request_baseline(catalogue, reader, execute, versions, *, example=DEFAULT, observe_replay=False):
    observe_replay = observe_replay or example == REVISED
    config = json.loads((DEFAULT / "config.json").read_text())
    if example != DEFAULT:
        baseline = json.loads((DEFAULT / "result.json").read_text())
        controls = {k: v for k, v in baseline["request"].items() if k not in versions.values()}
        if config != controls:
            raise RuntimeError("Settings differ from the recorded baseline")
    for role, field in versions.items():
        directory = example if role == "replay" else DEFAULT
        source = (directory / f"{role}.py").read_text()
        registration = catalogue.register(role, source)
        if registration.error:
            raise RuntimeError(f"{role} registration failed: {registration.error}")
        version = registration.version
        if type(version) is not int or version <= 0:
            raise RuntimeError(f"Invalid {role} version")
        if reader.read(role, version).source != source:
            raise RuntimeError(f"{role} {version} source mismatch")
        config[field] = version

    result = execute(config, observe_replay=True) if observe_replay else execute(config)
    if result["status"] != "completed":
        raise RuntimeError(f"{example.name} request failed: {result}")
    rows = result["epochs"]
    summary = result["summary"]
    if ([row["episode"] for row in rows] != list(range(1, config["epochs"] + 1))
            or summary["epochs"] != config["epochs"]
            or summary["completed_epochs"] != config["epochs"]
            or sum(row["steps"] for row in rows) != summary["total_steps"]
            or max(row["score"] for row in rows) != summary["high_score"]
            or sum(row["reward"] for row in rows) != summary["total_reward"]
            or rows[-1]["loss"] != summary["last_loss"]
            or not any(row["loss"] is not None for row in rows)):
        raise RuntimeError("Incomplete baseline result or no training update")
    report = {"example": example.name, "request": config, "result": result}
    if observe_replay:
        check_replay_batches(result, config["training"]["batch_size"])
    if example != DEFAULT:
        report["review"] = check_replacement(result, baseline["result"], example=example)
    return report


def check_replay_batches(result: dict, batch_size: int) -> None:
    """UC-06-02 uses a trainer that samples once per episode and reports loss per batch."""
    batches = result.get("replay_batches")
    calls = result.get("replay_calls")
    epochs = result["epochs"]
    trained = [row["episode"] for row in epochs if row["loss"] is not None]
    expected = {"append": result["summary"]["total_steps"], "sample": len(epochs),
                "batches": len(trained)}
    if (not isinstance(batches, list) or len(batches) != len(trained)
            or not isinstance(calls, dict)
            or any(type(calls.get(k)) is not int or calls[k] != v for k, v in expected.items())):
        raise RuntimeError("Missing or inconsistent replay batch evidence")
    for episode, batch in zip(trained, batches):
        fields = ("episode", "sample", "size", "terminal", "positive_reward")
        if (not isinstance(batch, dict) or any(type(batch.get(k)) is not int for k in fields)
                or batch["episode"] != episode or batch["sample"] != episode
                or batch["size"] != batch_size
                or not 0 <= batch["terminal"] <= batch_size
                or not 0 <= batch["positive_reward"] <= batch_size):
            raise RuntimeError(f"Invalid replay batch for episode {episode}")


def check_replacement(result: dict, baseline: dict, *, example=REVIEWED) -> dict:
    """Distinguish invalid evidence from a missed prediction."""
    rows = result["epochs"]
    calls = result["replay_calls"]
    if (result["ok"] is not True or result["duplicate"] is not False
            or [row["seed"] for row in rows] != [row["seed"] for row in baseline["epochs"]]
            or calls["append"] != result["summary"]["total_steps"]
            or calls["sample"] != len(rows) or calls["batches"] != len(rows)
            or any(row["loss"] is None or not math.isfinite(row["loss"]) for row in rows)):
        raise RuntimeError("Invalid replacement run, replay counts or training losses")
    if example == REVISED:
        counts = [(b["terminal"], b["positive_reward"]) for b in result["replay_batches"]]
        return {"matches_predicted_counts": counts == [(1, 0), (1, 1), (1, 1), (1, 1)]}
    return {"episode_one_loss_above_1": rows[0]["loss"] > 1.0}


if __name__ == "__main__":
    # Snake Lab is needed only by this checkout integration test.
    from prototypes.e1.activity.Experiment import Experiment
    from prototypes.e1.entity import VERSIONS

    parser = argparse.ArgumentParser(description=__doc__)
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--uc06-01", dest="example", action="store_const", const=REVIEWED,
                        help="Use the reviewed terminal replay")
    policy.add_argument("--uc06-03", dest="example", action="store_const", const=REVISED,
                        help="Observe the revised terminal and food replay")
    parser.set_defaults(example=DEFAULT)
    parser.add_argument("--observe-replay", action="store_true",
                        help="Request and verify terminal and positive-reward counts per batch")
    args = parser.parse_args()
    with disposable_catalogue() as fixture:
        experiment = Experiment(fixture.store, fixture.worker)
        report = request_baseline(fixture.catalogue, fixture.connect(), experiment.run, VERSIONS,
                                  example=args.example, observe_replay=args.observe_replay)
    print(json.dumps(report, indent=2, allow_nan=False))
