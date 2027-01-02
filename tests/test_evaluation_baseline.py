"""UC-05 and UC-06 client checks. The isolated trials exercise the actual worker."""

import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from evaluation.run_baseline import (
    DEFAULT, REVIEWED, REVISED, check_replacement, check_replay_batches, request_baseline,
)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((DEFAULT / "result.json").read_text())
        self.fields = {"model": "model_version", "replay": "replay_memory_version",
                       "training": "training_version"}
        self.versions = {"model": 7, "replay": 2, "training": 13}
        self.catalogue = Mock()
        self.catalogue.register.side_effect = lambda role, source: SimpleNamespace(
            version=self.versions[role], error=None)
        self.reader = Mock()
        self.reader.read.side_effect = lambda role, number: SimpleNamespace(
            source=(DEFAULT / f"{role}.py").read_text())
        self.execute = Mock(return_value=self.record["result"])

    def request(self):
        return request_baseline(self.catalogue, self.reader, self.execute, self.fields)

    def test_use_each_registration_once_even_with_different_ids(self):
        expected = self.record["request"]
        for role, field in self.fields.items():
            expected[field] = self.versions[role]
        report = self.request()
        self.execute.assert_called_once_with(expected)
        self.assertEqual(report["request"], expected)
        self.assertEqual(self.catalogue.register.call_count, 3)
        for role, version in self.versions.items():
            self.reader.read.assert_any_call(role, version)

    def test_rejected_module_stops_before_execution(self):
        self.catalogue.register.side_effect = None
        self.catalogue.register.return_value = SimpleNamespace(error="missing build_model")
        with self.assertRaisesRegex(RuntimeError, "model registration failed"):
            self.request()
        self.execute.assert_not_called()

    def test_observation_is_outside_config_and_requires_evidence_without_retry(self):
        with self.assertRaisesRegex(RuntimeError, "replay batch evidence"):
            request_baseline(self.catalogue, self.reader, self.execute, self.fields,
                             observe_replay=True)
        expected = self.record["request"].copy()
        for role, field in self.fields.items():
            expected[field] = self.versions[role]
        self.execute.assert_called_once_with(expected, observe_replay=True)

    def test_batch_evidence_follows_successful_samples_and_counts_can_overlap(self):
        result = self.record["result"]
        result["epochs"][0]["loss"] = None
        result["replay_calls"]["batches"] = 3
        result["replay_batches"] = [
            dict(episode=i, sample=i, size=8, terminal=8, positive_reward=8) for i in range(2, 5)]
        report = request_baseline(self.catalogue, self.reader, self.execute, self.fields,
                                  observe_replay=True)
        self.assertEqual(report["result"], result)

    def test_missing_misordered_or_invalid_observations_stop_review(self):
        result = self.record["result"]
        batches = [dict(episode=i, sample=i, size=8, terminal=0, positive_reward=0)
                   for i in range(1, 5)]
        for broken in (None, {}, batches[:-1], batches[::-1], [None, *batches[1:]]):
            with self.subTest(broken=broken), self.assertRaises(RuntimeError):
                check_replay_batches(result | {"replay_batches": broken}, 8)
        for change in ({"terminal": -1}, {"terminal": True}, {"positive_reward": 9},
                       {"positive_reward": 0.0}, {"size": 7}, {"sample": 2}, {"episode": 2}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                broken = [batches[0] | change, *batches[1:]]
                check_replay_batches(result | {"replay_batches": broken}, 8)
        for key in ("append", "sample", "batches"):
            calls = result["replay_calls"] | {key: 3}
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check_replay_batches(result | {"replay_batches": batches, "replay_calls": calls}, 8)

    def test_review_changes_only_replay_and_binds_fresh_versions(self):
        self.check_trial(REVIEWED)

    def test_revision_requires_observation_and_preserves_missed_predictions(self):
        trial = self.check_trial(REVISED)
        result = trial["result"]
        self.assertTrue(trial["review"]["matches_predicted_counts"])
        result["replay_batches"][1]["positive_reward"] = 0
        review = check_replacement(result, self.record["result"], example=REVISED)
        self.assertFalse(review["matches_predicted_counts"])

    def check_trial(self, example):
        trial = json.loads((example / "result.json").read_text())
        self.execute.return_value = trial["result"]
        replay = (example / "replay.py").read_text()
        original = self.reader.read.side_effect
        self.reader.read.side_effect = lambda role, number: (
            SimpleNamespace(source=replay) if role == "replay" else original(role, number))
        report = request_baseline(self.catalogue, self.reader, self.execute, self.fields, example=example)
        for role, field in self.fields.items():
            source = replay if role == "replay" else (DEFAULT / f"{role}.py").read_text()
            self.catalogue.register.assert_any_call(role, source)
            trial["request"][field] = self.versions[role]
        options = {"observe_replay": True} if example == REVISED else {}
        self.execute.assert_called_once_with(trial["request"], **options)
        self.assertEqual(report, trial)
        return report

    def test_invalid_registration_version_stops_before_execution(self):
        self.versions["replay"] = 0
        with self.assertRaisesRegex(RuntimeError, "Invalid replay version"):
            request_baseline(self.catalogue, self.reader, self.execute, self.fields, example=REVIEWED)
        self.execute.assert_not_called()

    def test_valid_missed_prediction_is_distinct_from_invalid_evidence(self):
        result = self.record["result"]
        self.assertFalse(check_replacement(result, result)["episode_one_loss_above_1"])
        for key in ("append", "sample", "batches"):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                check_replacement(result | {"replay_calls": result["replay_calls"] | {key: 0}}, result)
        for change in ({"loss": None}, {"loss": float("inf")}, {"seed": 0}):
            rows = [result["epochs"][0] | change, *result["epochs"][1:]]
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                check_replacement(result | {"epochs": rows}, result)

    def test_wrong_source_stops_before_execution(self):
        self.reader.read.side_effect = None
        self.reader.read.return_value = SimpleNamespace(source="wrong source")
        with self.assertRaisesRegex(RuntimeError, "model 7 source mismatch"):
            self.request()
        self.execute.assert_not_called()

    def test_no_retry_or_result_on_worker_failure(self):
        self.execute.return_value = {"status": "failed", "role": "training"}
        with self.assertRaisesRegex(RuntimeError, "training"):
            self.request()
        self.execute.assert_called_once()

    def test_partial_or_reordered_rows_fail(self):
        rows = self.record["result"]["epochs"]
        for broken in (rows[:-1], rows[::-1]):
            self.execute.return_value = self.record["result"] | {"epochs": broken}
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                self.request()

    def test_each_summary_field_must_agree(self):
        summary = self.record["result"]["summary"]
        for field in ("epochs", "completed_epochs", "total_steps", "high_score",
                      "total_reward", "last_loss"):
            with self.subTest(field=field):
                self.execute.return_value = self.record["result"] | {"summary": summary | {field: -999}}
                with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                    self.request()

    def test_zero_score_and_zero_loss_are_valid_but_no_update_fails(self):
        result = self.record["result"]
        for row in result["epochs"]:
            row.update(score=0, loss=None)
        result["summary"].update(high_score=0, last_loss=None)
        with self.assertRaisesRegex(RuntimeError, "no training update"):
            self.request()
        result["epochs"][-1]["loss"] = 0.0
        result["summary"]["last_loss"] = 0.0
        self.assertEqual(self.request()["result"]["summary"]["high_score"], 0)
