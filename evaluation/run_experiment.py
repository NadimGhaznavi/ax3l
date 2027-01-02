"""Submit reviewed modules to the isolated Snake Lab worker on Neuromancer."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from run_baseline import disposable_catalogue
from score_experiment import simulation, submission

HERE = Path(__file__).resolve().parent
SUBMISSION = HERE / "uc06-04"


class Neuromancer:
    """Keep SSH and the catalogue outside the untrusted learning container."""

    def __init__(self, directory: str | None):
        if directory is not None and not re.fullmatch(r"/var/tmp/ax3l6-uc0604\.[A-Za-z0-9]+", directory):
            raise ValueError("Expected a private UC-06-04 run directory")
        self.command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                        "-o", "ServerAliveInterval=30", "neuromancer"]
        self.command.extend(["sh", directory + "/worker.sh"] if directory else ["snakelab4-worker"])

    def call(self, operation: str, **inputs) -> dict:
        request = json.dumps(dict(operation=operation, **inputs), allow_nan=False)
        reply = subprocess.run(self.command, input=request, text=True, stdout=subprocess.PIPE,
                               timeout=7200 if operation == "run" else 90, check=True)
        result = json.loads(reply.stdout)
        if result.get("ok") is not True:
            raise RuntimeError(f"Unconfirmed E1 {operation} reply")
        return result


def run(directory: str | None, output: Path, trial: Path = SUBMISSION) -> None:
    from prototypes.e1.activity.Catalogue import Catalogue
    from prototypes.e1.activity.Experiment import Experiment
    from prototypes.e1.entity import VERSIONS
    from snakelab.server.Configuration import simulation_config_template

    worker = Neuromancer(directory)
    seeds, selected = submission(trial)
    options = {key: selected.pop(key, {}) for key in ("model_options", "replay_options", "training_options")}
    requests = [simulation_config_template().resolve(selected | {"seed": seed}) for seed in seeds]
    output.mkdir(exist_ok=False)
    with disposable_catalogue() as fixture:
        catalogue = Catalogue(fixture.store, worker)
        reader = fixture.connect()
        experiment = Experiment(fixture.store, worker)
        versions, sources = {}, {}
        for role, field in VERSIONS.items():
            source = (trial / f"{role}.py").read_text()
            registration = catalogue.register(role, source)
            if registration.error:
                raise RuntimeError(f"{role} registration failed: {registration.error}")
            if reader.read(role, registration.version).source != source:
                raise RuntimeError(f"{role} source mismatch")
            versions[field] = registration.version
            sources[role] = hashlib.sha256(source.encode()).hexdigest()
        for settings in requests:
            config = options | settings | versions
            seed = config["seed"]
            print(f"Starting seed {seed} on Neuromancer", flush=True)
            result = experiment.run(config, observe_replay=True)
            record = dict(example=trial.name, request=config, sources=sources, result=result)
            staging = output / f".{seed}.partial"
            with staging.open("x") as stream:
                json.dump(record, stream, allow_nan=False, separators=(",", ":"))
                stream.write("\n")
            if result["status"] != "completed" or (directory is None and not result.get("simulation_id")):
                raise RuntimeError(f"Execution not confirmed. Inspect {staging}")
            simulation(record)
            staging.rename(output / f"{seed}.json")
            print(seed, result["summary"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", type=Path, metavar="TRIAL", help="Reviewed trial for the reporting worker")
    parser.add_argument("directory", nargs="?", help="Legacy staged directory on Neuromancer")
    parser.add_argument("output", type=Path, help="New directory for the returned reports")
    args = parser.parse_args()
    if (args.directory is None) == (args.service is None):
        parser.error("Choose --service TRIAL or a legacy staged directory")
    run(args.directory, args.output, args.service or SUBMISSION)
