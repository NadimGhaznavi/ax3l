"""UC-06-04 and UC-06-10 acceptance. No worker or model calls."""

from copy import deepcopy
from hashlib import sha256
import json
import re
import unittest

from evaluation.score_experiment import TRIAL, current, experiment, observations, simulation


class SupervisedTests(unittest.TestCase):
    def test_reference_results_keep_their_scores_but_do_not_qualify(self):
        result = current(TRIAL.parent / "uc06-10")
        self.assertTrue(result["outside_experiment"])
        self.assertIsNone(result["kpi"])
        self.assertEqual(result["eligible"], 0)
        self.assertEqual([r["seed"] for r in result["runs"]], [1970, 42137, 8675309])
        for run in result["runs"]:
            self.assertEqual((run["epochs"], run["high_score"], run["peak_episode"]), (1500, 397, 1484))
            self.assertEqual(run["outcomes"]["board_filled"], 17)

    def test_exact_submission_and_short_run(self):
        trial = TRIAL.parent / "uc06-10"
        smoke = trial / "integration"
        usage = json.loads((trial / "usage.json").read_text())
        for name, key in (("prompt.md", "prompt_sha256"), ("plan.md", "response_sha256")):
            self.assertEqual(sha256((trial / name).read_bytes()).hexdigest(), usage[key])
        blocks = re.findall(r"```python\n(.*?)```", (trial / "plan.md").read_text(), re.S)
        for directory in (smoke, trial):
            self.assertEqual(blocks[:3], [(directory / name).read_text()
                                         for name in ("model.py", "replay.py", "training.py")])
        check = current(smoke)
        self.assertIsNone(check["kpi"])
        run, = check["runs"]
        self.assertEqual((run["epochs"], run["moves"], run["high_score"]), (66, 46320, 397))
        self.assertEqual(run["first_peak"]["outcome"], "board_filled")
        self.assertEqual(usage["totals"]["total_tokens"], 3579484)
        self.assertEqual(usage["spend_control"]["limit"], 500)


class ScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = [json.loads(p.read_text()) for p in sorted((TRIAL / "runs").glob("*.json"))]

    def test_actual_reports_and_feedback(self):
        trial = current()
        self.assertEqual(trial["kpi"], (18 + 13 + 12) / 3)
        self.assertEqual(observations(trial), json.loads((TRIAL / "observations.json").read_text()))
        self.assertEqual(sum(r["epochs"] for r in trial["runs"]), 4500)
        self.assertTrue(all(r["result"]["summary"]["last_loss"] is None for r in self.runs))

    def test_exploration_and_incomplete_set_have_no_kpi(self):
        short = json.loads((TRIAL.parent / "uc06-03/result.json").read_text())
        self.assertIsNone(experiment([short])["kpi"])
        self.assertIsNone(experiment([short, *self.runs[:2]])["kpi"])
        self.assertEqual(experiment([short, *self.runs])["kpi"], current()["kpi"])

    def test_distinct_seeds_same_policy_and_settings(self):
        with self.assertRaisesRegex(ValueError, "different master seeds"):
            experiment([self.runs[0], self.runs[0], self.runs[2]])
        for field, key in [("sources", "model"), ("request", "epsilon")]:
            changed = deepcopy(self.runs[0])
            changed[field][key] = "different"
            with self.assertRaisesRegex(ValueError, "configurations or sources"):
                experiment([changed, *self.runs[1:]])

    def test_reject_partial_or_misreported_scores_but_count_zero(self):
        record = deepcopy(self.runs[0])
        for row in record["result"]["epochs"]:
            row["score"] = 0
        with self.assertRaises(ValueError):
            simulation(record)
        record["result"]["summary"]["high_score"] = 0
        self.assertEqual(experiment([record, *self.runs[1:]])["kpi"], 25 / 3)
        record["result"]["epochs"].pop()
        with self.assertRaises(ValueError):
            simulation(record)

    def test_submission_and_metered_inputs(self):
        outputs = re.findall(r"```(?:json|python)\n(.*?)```", (TRIAL / "plan.md").read_text(), re.S)
        self.assertEqual(outputs, [(TRIAL / name).read_text() for name in
                                   ("config.json", "model.py", "replay.py", "training.py")])
        paths = {"plan": ["objective.md", "defaults.json"],
                 "feedback": ["context.md", "plan.md", "observations.json", "feedback-form.md"]}
        usage = json.loads((TRIAL / "usage.json").read_text())
        self.assertEqual([call["phase"] for call in usage["calls"]], list(paths))
        for call in usage["calls"]:
            phase = call["phase"]
            prompt = b"".join((TRIAL / name).read_bytes() for name in paths[phase])
            answer = (TRIAL / f"{phase}.md").read_bytes().removesuffix(b"\n")
            self.assertEqual(sha256(prompt).hexdigest(), call["prompt_sha256"])
            self.assertEqual(sha256(answer).hexdigest(), call["response_sha256"])
            self.assertEqual(call["input_tokens"] + call["output_tokens"], call["total_tokens"])
        for key, total in usage["totals"].items():
            self.assertEqual(sum(c[key] for c in usage["calls"]), total)
