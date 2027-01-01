"""Local Ax3l 6.x evaluation against Snake Lab 4.x's Python prototype API."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from unittest.mock import patch

DEFAULT = Path(__file__).resolve().parent / "default-0.0.0"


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


def request_baseline(catalogue, reader, execute, versions):
    config = json.loads((DEFAULT / "config.json").read_text())
    for role, field in versions.items():
        source = (DEFAULT / f"{role}.py").read_text()
        registration = catalogue.register(role, source)
        if registration.error:
            raise RuntimeError(f"{role} registration failed: {registration.error}")
        version = registration.version
        if reader.read(role, version).source != source:
            raise RuntimeError(f"{role} {version} source mismatch")
        config[field] = version

    result = execute(config)
    if result["status"] != "completed":
        raise RuntimeError(f"Baseline request failed: {result}")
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
    return {"example": DEFAULT.name, "request": config, "result": result}


if __name__ == "__main__":
    # Snake Lab is needed only by this checkout integration test.
    from prototypes.e1.activity.Experiment import Experiment
    from prototypes.e1.entity import VERSIONS

    with disposable_catalogue() as fixture:
        experiment = Experiment(fixture.store, fixture.worker)
        report = request_baseline(fixture.catalogue, fixture.connect(), experiment.run, VERSIONS)
    print(json.dumps(report, indent=2, allow_nan=False))
