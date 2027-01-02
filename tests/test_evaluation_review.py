"""Check UC-06 conversations and observed reports without inference or Snake Lab."""

from hashlib import sha256
import json
import unittest

from evaluation.run_baseline import DEFAULT, REVIEWED, REVISED, check_replay_batches


class ReviewEvidenceTests(unittest.TestCase):
    def test_observation_only_adds_the_measured_batch_counts(self):
        for name, example, expected in (
            ("uniform", DEFAULT, [(0, 0), (0, 0), (0, 0), (0, 1)]),
            ("terminal", REVIEWED, [(1, 0)] * 4),
        ):
            with self.subTest(policy=name):
                observed = json.loads((DEFAULT.parent / "uc06-02" / f"{name}.json").read_text())
                check_replay_batches(observed["result"], observed["request"]["training"]["batch_size"])
                batches = observed["result"].pop("replay_batches")
                self.assertEqual(observed, json.loads((example / "result.json").read_text()))
                self.assertEqual([(b["terminal"], b["positive_reward"]) for b in batches], expected)

    def test_conversation_and_usage(self):
        self.check_calls(REVIEWED, {
            "plan": [REVIEWED / "brief.md", DEFAULT / "result.json", DEFAULT / "model.py",
                     DEFAULT / "replay.py", DEFAULT / "training.py"],
            "feedback": [REVIEWED.parent / "feedback-form.md", DEFAULT / "result.json",
                         REVIEWED / "plan.md", REVIEWED / "result.json"],
        })
        self.check_calls(REVISED, {
            "plan": [REVISED / "brief.md", REVISED / "controls.json", REVIEWED / "replay.py"],
            "feedback": [REVISED.parent / "feedback-form.md", REVISED / "controls.json",
                         REVISED / "plan.md", REVISED / "result.json"],
        })

    def check_calls(self, directory, inputs):
        usage = json.loads((directory / "usage.json").read_text())
        self.assertEqual(usage["experiment"], directory.name.upper().replace("UC06", "UC-06"))
        self.assertEqual([call["phase"] for call in usage["calls"]], list(inputs))
        for call in usage["calls"]:
            phase = call["phase"]
            prompt = b"".join(path.read_bytes() for path in inputs[phase])
            response = (directory / f"{phase}.md").read_bytes().removesuffix(b"\n")
            for key, data in (("prompt", prompt), ("response", response)):
                self.assertEqual(len(data), call[f"{key}_bytes"])
                self.assertEqual(sha256(data).hexdigest(), call[f"{key}_sha256"])
            self.assertEqual(call["input_tokens"] + call["output_tokens"], call["total_tokens"])
        for key, total in usage["totals"].items():
            self.assertEqual(sum(call[key] for call in usage["calls"]), total)

    def test_reviewed_source_matches_the_proposal(self):
        for previous, current in ((DEFAULT, REVIEWED), (REVIEWED, REVISED)):
            plan = (current / "plan.md").read_text()
            source = plan.split("```python\n")[1].split("```")[0]
            self.assertEqual(source, (current / "replay.py").read_text())
            self.assertNotEqual(source, (previous / "replay.py").read_text())

    def test_reconsideration_used_observed_controls(self):
        controls = json.loads((REVISED / "controls.json").read_text())
        for policy in ("uniform", "terminal"):
            report = json.loads((DEFAULT.parent / "uc06-02" / f"{policy}.json").read_text())
            self.assertEqual(controls["request"], report["request"])
            self.assertEqual(controls[policy], {key: report["result"][key] for key in
                             ("epochs", "summary", "replay_calls", "replay_batches")})
