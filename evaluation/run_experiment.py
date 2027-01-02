"""Submit the screened UC-06-04 sources to Snake Lab E1 on Neuromancer."""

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

    def __init__(self, directory: str):
        if not re.fullmatch(r"/var/tmp/ax3l6-uc0604\.[A-Za-z0-9]+", directory):
            raise ValueError("Expected a private UC-06-04 run directory")
        self.command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                        "-o", "ServerAliveInterval=30", "neuromancer", "sh", directory + "/worker.sh"]

    def call(self, operation: str, **inputs) -> dict:
        request = json.dumps(dict(operation=operation, **inputs), allow_nan=False)
        reply = subprocess.run(self.command, input=request, text=True, stdout=subprocess.PIPE,
                               timeout=7200 if operation == "run" else 90, check=True)
        result = json.loads(reply.stdout)
        if result.get("ok") is not True:
            raise RuntimeError(f"Unconfirmed E1 {operation} reply")
        return result


def run(directory: str, output: Path) -> None:
    from prototypes.e1.activity.Catalogue import Catalogue
    from prototypes.e1.activity.Experiment import Experiment
    from prototypes.e1.entity import VERSIONS
    from snakelab.server.Configuration import simulation_config_template

    worker = Neuromancer(directory)
    seeds, selected = submission(SUBMISSION)
    requests = [simulation_config_template().resolve(selected | {"seed": seed}) for seed in seeds]
    output.mkdir(exist_ok=False)
    with disposable_catalogue() as fixture:
        catalogue = Catalogue(fixture.store, worker)
        reader = fixture.connect()
        experiment = Experiment(fixture.store, worker)
        versions, sources = {}, {}
        for role, field in VERSIONS.items():
            source = (SUBMISSION / f"{role}.py").read_text()
            registration = catalogue.register(role, source)
            if registration.error:
                raise RuntimeError(f"{role} registration failed: {registration.error}")
            if reader.read(role, registration.version).source != source:
                raise RuntimeError(f"{role} source mismatch")
            versions[field] = registration.version
            sources[role] = hashlib.sha256(source.encode()).hexdigest()
        for settings in requests:
            config = dict(model_options={}, replay_options={}, training_options={}) | settings | versions
            seed = config["seed"]
            print(f"Starting seed {seed} on Neuromancer", flush=True)
            result = experiment.run(config, observe_replay=True)
            record = dict(example=SUBMISSION.name, request=config, sources=sources, result=result)
            with (output / f"{seed}.json").open("x") as stream:
                json.dump(record, stream, allow_nan=False, separators=(",", ":"))
                stream.write("\n")
            if result["status"] != "completed":
                raise RuntimeError(f"Execution stopped: {result}")
            simulation(record)
            print(seed, result["summary"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", help="Staged directory on Neuromancer")
    parser.add_argument("output", type=Path, help="New directory for the returned reports")
    args = parser.parse_args()
    run(args.directory, args.output)
