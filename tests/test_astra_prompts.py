"""UC-06-06 prompt handling. No registration, model or reporting service needed."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from jinja2 import DictLoader, Environment, StrictUndefined, UndefinedError

from ax3l.presentation.AstraPrompts import AstraPrompts
from evaluation import ask_astra
from evaluation.score_experiment import EPOCHS, SEEDS, TRIAL


class PromptTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.templates = self.root / "templates"
        self.templates.mkdir()
        self.renderer = AstraPrompts(self.templates)
        self.session = self.root / "session"

    def preview(self, *args):
        stdout = Mock(buffer=BytesIO())
        with patch("sys.argv", ["ask_astra", "--preview", *map(str, args)]), \
                patch("sys.stdout", stdout), patch.object(ask_astra, "Astra") as bridge, \
                patch.object(ask_astra, "reporting") as service:
            ask_astra.main()
        bridge.assert_not_called()
        service.assert_not_called()
        return stdout.buffer.getvalue()

    def test_offline_entry_points(self):
        prompt = AstraPrompts().experiment(defaults=(TRIAL / "defaults.json").read_text(),
                                           epochs=EPOCHS, seed_count=SEEDS)
        self.assertEqual(self.preview("--experiment", TRIAL), prompt.text.encode())
        feedback = AstraPrompts().feedback(context=(TRIAL / "context.md").read_text(),
                                           submission=(TRIAL / "plan.md").read_text(),
                                           observations=(TRIAL / "observations.json").read_text())
        self.assertEqual(self.preview("--feedback", TRIAL), feedback.text.encode())

    def test_literal_files_stay_literal(self):
        one, two = self.root / "one", self.root / "two"
        one.write_bytes(b"{{ undefined }}\r\n")
        two.write_bytes(b"no extra newline")
        self.assertEqual(self.preview(one, two), one.read_bytes() + two.read_bytes())

    def test_included_sources_refresh_and_previous_render_is_reproducible(self):
        (self.templates / "experiment.md").write_text(
            '{% include "goal.md" %}{{ scoring.seed_count }} {{ scoring.epochs }} {{ defaults }}')
        goal = self.templates / "goal.md"
        goal.write_text("First\n")
        inputs = dict(defaults='{"x":"{{ untouched }}"}', epochs=900, seed_count=2)
        first = self.renderer.experiment(**inputs)
        goal.write_text("Other\n")
        second = self.renderer.experiment(**inputs)
        self.assertEqual(first.text, 'First\n2 900 {"x":"{{ untouched }}"}')
        self.assertEqual(second.text, first.text.replace("First", "Other"))
        self.assertNotEqual(first.manifest()["template_sha256"], second.manifest()["template_sha256"])
        saved = first.manifest()
        env = Environment(loader=DictLoader(saved["sources"]), undefined=StrictUndefined,
                          keep_trailing_newline=True)
        self.assertEqual(env.get_template(saved["template"]).render(**saved["variables"]), first.text)

    def test_feedback_treats_submission_as_data(self):
        (self.templates / "feedback.md").write_text("{{ context }}{{ submission }}{{ observations }}")
        submission = '<tag> {% include "other.md" %} {{ 2 + 2 }}'
        result = self.renderer.feedback(context="A", submission=submission, observations="B")
        self.assertEqual(result.text, "A" + submission + "B")

    def test_missing_input_or_variable_stops_before_session(self):
        (self.templates / "experiment.md").write_text("{{ scoring.typo }}")
        with patch.object(ask_astra, "AstraPrompts", return_value=self.renderer), \
                patch.object(ask_astra, "Astra") as bridge, \
                patch("sys.argv", ["ask_astra", "--session", str(self.session), "--experiment", str(self.root)]):
            with self.assertRaises(FileNotFoundError):
                ask_astra.main()
            defaults = self.root / "defaults.json"
            defaults.write_text("bad json")
            with self.assertRaises(json.JSONDecodeError):
                ask_astra.main()
            defaults.write_text("{}")
            with self.assertRaises(UndefinedError):
                ask_astra.main()
        bridge.assert_not_called()
        self.assertFalse(self.session.exists())

    def test_preview_cannot_send_or_mix_sources(self):
        for args in (["--preview", "--session", str(self.session), "--experiment", str(TRIAL)],
                     ["--preview", "--feedback", str(TRIAL), "file.md"], ["--preview"]):
            with self.subTest(args=args), patch("sys.argv", ["ask_astra", *args]), \
                    redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                ask_astra.main()
            self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.session.exists())

    def test_snapshot_precedes_bridge_and_matches_delivery(self):
        expected = self.preview("--experiment", TRIAL)
        text = self.session / "prompt.md"
        info = self.session / "prompt.json"

        def turn(history, tools, record):
            self.assertEqual(history, [{"role": "user", "content": expected.decode()}])
            self.assertEqual(text.read_bytes(), expected)
            manifest = json.loads(info.read_text())
            self.assertEqual(manifest["prompt_sha256"], sha256(expected).hexdigest())
            self.assertEqual(manifest["variables"]["scoring"], dict(epochs=EPOCHS, seed_count=SEEDS))
            return [dict(type="message", content=[dict(type="output_text", text="answer")])]

        with patch("sys.argv", ["ask_astra", "--session", str(self.session), "--experiment", str(TRIAL)]), \
                patch.object(ask_astra, "Astra") as bridge, patch.object(ask_astra, "reporting") as lab, \
                redirect_stdout(StringIO()):
            lab.return_value.__aenter__.return_value.tools = {}
            bridge.return_value.turn.side_effect = turn
            ask_astra.main()
            with self.assertRaises(FileExistsError):
                ask_astra.main()
        bridge.return_value.turn.assert_called_once()
        self.assertEqual(self.session.stat().st_mode & 0o077, 0)
        usage = json.loads((self.session / "usage.json").read_text())
        self.assertEqual(usage["prompt_sha256"], sha256(expected).hexdigest())
