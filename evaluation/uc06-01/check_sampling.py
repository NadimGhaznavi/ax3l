"""Probe the two reviewed samplers with synthetic move IDs, without a game."""

import json
from pathlib import Path
import runpy
import unittest


TRIAL = Path(__file__).resolve().parent
BASELINE = TRIAL.parent / "default-0.0.0"


class SamplingTests(unittest.TestCase):
    def probe(self, directory: Path) -> list[int]:
        report = json.loads((directory / "result.json").read_text())
        config = report["request"]
        replay = runpy.run_path(str(directory / "replay.py"))["build_replay"](config)
        counts = []
        move = 0
        for episode in report["result"]["epochs"]:
            for step in range(1, episode["steps"] + 1):
                move += 1
                terminal = step == episode["steps"]
                replay.append(dict(state=(float(move),) * 24, next_state=(float(move + 1),) * 24,
                                   action=0, reward=-10.0 if terminal else 0.0, done=terminal))
            batch = replay.sample()
            ids = batch["states"][:, -1, 0].tolist()
            self.assertEqual(len(set(ids)), config["training"]["batch_size"])
            if directory == TRIAL:
                self.assertEqual(ids.count(move), 1)
            counts.append(int(batch["dones"].sum()))
        return counts

    def test_terminal_counts(self):
        self.assertEqual(self.probe(BASELINE), [0, 0, 0, 0])
        self.assertEqual(self.probe(TRIAL), [1, 1, 1, 1])


if __name__ == "__main__":
    unittest.main()
