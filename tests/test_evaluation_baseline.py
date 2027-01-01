"""UC-05 client checks. The isolated Snake Lab trial exercises the actual worker."""

import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from evaluation.run_baseline import DEFAULT, request_baseline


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
