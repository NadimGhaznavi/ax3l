"""Check the screened replay with synthetic transition IDs, without running a game."""

import json
from pathlib import Path
import unittest

from replay import build_replay


class SamplingTests(unittest.TestCase):
    def setUp(self):
        config = json.loads(Path(__file__).with_name("controls.json").read_text())["request"]
        self.replay = build_replay(config)

    def append(self, move, *, terminal=False, reward=0):
        self.replay.append(dict(state=(float(move),) * 24, next_state=(float(move + 1),) * 24,
                                action=0, reward=float(reward), done=terminal))

    def sample_ids(self):
        batch = self.replay.sample()
        ids = batch["states"][:, -1, 0].tolist()
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(set(ids)), 8)
        return set(ids)

    def test_before_and_after_food(self):
        for move in range(1, 8):
            self.append(move)
        self.assertIsNone(self.replay.sample())
        self.append(8, terminal=True, reward=-10)
        self.assertEqual(self.sample_ids(), set(range(1, 9)))
        self.append(9, reward=10)
        for move in range(10, 18):
            self.append(move)
        for move in (18, 19, 20):
            self.append(move, terminal=True, reward=-10)
            ids = self.sample_ids()
            self.assertIn(9, ids)
            self.assertIn(move, ids)
            self.assertFalse(ids.intersection({8, *range(18, move)}))

    def test_too_few_ordinary_transitions(self):
        for move in range(1, 9):
            self.append(move, terminal=move % 2 == 0, reward=10 if move % 2 else -10)
        self.assertEqual(self.sample_ids(), set(range(1, 9)))


if __name__ == "__main__":
    unittest.main()
