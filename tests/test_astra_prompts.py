"""UC-06 prompt handling without inference or reporting services."""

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

    def preview(self, *args, mode="--preview"):
        stdout = Mock(buffer=BytesIO())
        with patch("sys.argv", ["ask_astra", mode, *map(str, args)]), \
                patch("sys.stdout", stdout), patch.object(ask_astra, "Astra") as bridge, \
                patch.object(ask_astra, "Agents") as project, \
                patch.object(ask_astra, "reporting") as service:
            ask_astra.main()
        bridge.assert_not_called()
        project.assert_not_called()
        service.assert_not_called()
        return stdout.buffer.getvalue()

    def test_offline_entry_points(self):
        prompt = AstraPrompts().experiment(epochs=EPOCHS, seed_count=SEEDS)
        self.assertEqual(self.preview("--experiment", TRIAL), prompt.text.encode())
        feedback = AstraPrompts().feedback(context=(TRIAL / "context.md").read_text(),
                                           submission=(TRIAL / "plan.md").read_text(),
                                           observations=(TRIAL / "observations.json").read_text())
        self.assertEqual(self.preview("--feedback", TRIAL), feedback.text.encode())

    def test_contents_preview_is_independent_of_the_prompt(self):
        with patch("sys.argv", ["ask_astra", "--preview-kb", "--experiment", str(TRIAL)]), \
                patch.object(ask_astra, "Astra") as bridge, redirect_stdout(StringIO()) as stdout:
            ask_astra.main()
        bridge.assert_not_called()
        page = stdout.getvalue()
        self.assertIn("(/snake-lab/prototypes/e1/runtime.py)", page)
        self.assertIn("(/stubs/model.py)", page)
        self.assertNotIn("def build_model", page)
        self.assertNotIn("Astra, we'd like", page)

    def test_approved_brief_and_route_specific_environment(self):
        managed = self.preview("--experiment", TRIAL).decode()
        subscription = self.preview("--experiment", TRIAL, mode="--preview-session").decode()
        self.assertTrue(managed.startswith("# The Snake Lab experiment\n\nAstra,"))
        self.assertIn("Patrick Loeber", managed)
        self.assertIn("train a neural network to play Snake", managed)
        self.assertIn("network itself must learn to choose the snake's moves", managed)
        self.assertIn("explore novel neural network architectures", managed)
        self.assertIn("three independent simulations", managed)
        self.assertIn("1,500 epochs", managed)
        self.assertIn("suggest more epochs per scored run", managed)
        self.assertIn("persistent reasoning, memory and access to your previous research sessions", managed)
        self.assertIn("The research direction is yours.", managed)
        self.assertTrue(managed.rstrip().endswith("Let's see what you can do."))
        self.assertNotIn("defaults.json", managed)
        self.assertNotIn("snake-lab/", managed)
        self.assertNotIn("hidden_size", managed)
        self.assertNotIn("model.type is rnn or transformer", managed)
        self.assertNotIn("Include custom files inline", managed)
        self.assertIn("`session_usage`", managed)
        self.assertIn("accurate through the latest reading", managed)
        self.assertIn("locally", managed)
        self.assertIn("monthly spending limit of US$95", managed)
        self.assertIn("available API credits can be lower", managed)
        self.assertNotIn("session_usage", subscription)
        self.assertNotIn("US$95", subscription)
        shared = AstraPrompts().experiment(epochs=EPOCHS, seed_count=SEEDS).sources["dynamic/shared-budget.md"]
        original = ("Ax3l records your token consumption and expenditure. We'll make this information "
                    "available to you as we develop our resource management capabilities.\n")
        self.assertEqual(subscription, managed[:managed.index("## Your research environment")]
                         + managed[managed.index("## Your experiment"):].replace(shared, original))
        for heading in ("## Financial allocation", "## Available resources", "## Experimental results"):
            self.assertNotIn(heading, managed)
        changed = AstraPrompts().experiment(epochs=2000, seed_count=5)
        self.assertIn("5 independent simulations", changed.text)
        self.assertIn("2,000 epochs", changed.text)
        self.assertNotIn("1,500", changed.text)

    def test_player_learns_from_its_own_games_on_both_routes(self):
        for mode in ("--preview", "--preview-session"):
            with self.subTest(mode=mode):
                brief = self.preview("--experiment", TRIAL, mode=mode).decode()
                objective, scoring = brief.split("## Measuring performance")
                self.assertIn("player starts fresh in each simulation", objective)
                self.assertIn("solely from its own observations, actions, rewards and episode endings", objective)
                self.assertIn("expert demonstrations", objective)
                self.assertIn("a teacher or a solver falls outside this experiment", scoring)
                self.assertIn("same fresh seeds with exploration off", scoring)
                self.assertIn("These checks are separate from scoring.", scoring)

    def test_archived_prompts_and_feedback_are_unchanged(self):
        plan, feedback = json.loads((TRIAL / "usage.json").read_text())["calls"]
        literal = self.preview(TRIAL / "objective.md", TRIAL / "defaults.json")
        self.assertEqual(sha256(literal).hexdigest(), plan["prompt_sha256"])
        for mode in ("--preview", "--preview-session"):
            text = self.preview("--feedback", TRIAL, mode=mode)
            self.assertEqual(sha256(text).hexdigest(), feedback["prompt_sha256"])

    def test_explicit_results_use_the_scorer_and_keep_explorations_visible(self):
        args = ("--experiment", TRIAL, "--results-from", TRIAL)
        text = self.preview(*args).decode()
        self.assertIn("| 1970 | 1,500 | 18 |", text)
        self.assertIn("Average high score — 14.3333", text)
        short = dict(seed=1, epochs=4, high_score=2)
        with patch.object(ask_astra, "current", return_value=dict(kpi=None, runs=[short])):
            text = self.preview(*args).decode()
        self.assertIn("| 1 | 4 | 2 |", text)
        self.assertIn("Average high score — pending", text)

    def test_snapshots_are_literal_and_replayable_after_inputs_change(self):
        (self.root / "defaults.json").write_text("{}")
        budget = self.root / "budget.md"
        budget.write_text("US$5.00\n")
        resources = b"One worker\r\n{{ undefined }} {% include 'other.md' %}"
        (self.root / "resources.md").write_bytes(resources)
        args = ("--experiment", str(self.root), "--results-from", str(TRIAL))
        expected = self.preview(*args)
        self.assertIn(b"## Financial allocation\n\nUS$5.00", expected)
        self.assertIn(b"## Available resources\n\n" + resources, expected)
        with patch("sys.argv", ["ask_astra", "--managed", str(self.session), *args]), \
                patch.object(ask_astra, "Astra"), patch.object(ask_astra, "Agents"), \
                patch.object(ask_astra, "managed", return_value=("answer", {})) as send, \
                redirect_stdout(StringIO()):
            ask_astra.main()
        self.assertEqual(send.await_args.args[0].encode(), expected)
        self.assertEqual((self.session / "prompt.md").read_bytes(), expected)
        saved = json.loads((self.session / "prompt.json").read_text())
        budget.write_text("US$3.00\n")
        updated = ask_astra.experiment_prompt(self.root, managed=True, results_from=TRIAL)
        self.assertEqual(updated.text.encode(), expected.replace(b"US$5.00", b"US$3.00"))
        self.assertEqual(saved["template_sha256"], updated.manifest()["template_sha256"])
        self.assertNotEqual(saved["prompt_sha256"], updated.manifest()["prompt_sha256"])
        env = Environment(loader=DictLoader(saved["sources"]), undefined=StrictUndefined,
                          keep_trailing_newline=True)
        self.assertEqual(env.get_template(saved["template"]).render(**saved["variables"]).encode(), expected)

    def test_managed_update_includes_only_new_material_and_keeps_kb(self):
        (self.root / "defaults.json").write_text('{"private_to_kb":42}')
        (self.root / "budget.md").write_text("old budget")
        (self.root / "resources.md").write_text("old resources")
        update = self.root / "message.md"
        update.write_bytes(b"New material {{ literal }}\r\n")
        args = ("--experiment", str(self.root), "--update", str(update))
        self.assertEqual(self.preview(*args), update.read_bytes())
        self.assertIn(b"14.3333", self.preview(*args, "--results-from", TRIAL))
        with patch("sys.argv", ["ask_astra", "--managed", str(self.session), *args]), \
                patch.object(ask_astra, "Astra"), patch.object(ask_astra, "Agents"), \
                patch.object(ask_astra, "managed", return_value=("answer", {})) as send, \
                redirect_stdout(StringIO()):
            ask_astra.main()
        self.assertEqual(send.await_args.args[0].encode(), update.read_bytes())
        kb = send.await_args.args[-1]
        self.assertIn("private_to_kb", kb.read({"url": "/defaults.json"})["content"])
        self.assertIn("/snake-lab/", kb.read({"url": "/"})["page"])
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.preview(*args, mode="--preview-session")

    def test_bad_snapshots_stop_before_delivery(self):
        (self.root / "defaults.json").write_text("{}")
        (self.root / "resources.md").write_text("   ")
        with patch("sys.argv", ["ask_astra", "--managed", str(self.session), "--experiment", str(self.root)]), \
                patch.object(ask_astra, "Astra") as bridge, self.assertRaisesRegex(ValueError, "resources.md"):
            ask_astra.main()
        bridge.assert_not_called()
        self.assertFalse(self.session.exists())
        with patch.object(ask_astra, "current", return_value=dict(kpi=None, runs=[])), \
                self.assertRaisesRegex(ValueError, "No completed simulations"):
            self.preview("--experiment", TRIAL, "--results-from", TRIAL)

    def test_literal_files_stay_literal(self):
        one, two = self.root / "one", self.root / "two"
        one.write_bytes(b"{{ undefined }}\r\n")
        two.write_bytes(b"no extra newline")
        self.assertEqual(self.preview(one, two), one.read_bytes() + two.read_bytes())

    def test_included_sources_refresh_and_previous_render_is_reproducible(self):
        (self.templates / "experiment.md").write_text(
            '{% include "goal.md" %}{{ scoring.seed_count }} {{ scoring.epochs }} {{ budget }}')
        goal = self.templates / "goal.md"
        goal.write_text("First\n")
        inputs = dict(budget='{"x":"{{ untouched }}"}', epochs=900, seed_count=2)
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
                     ["--session", str(self.session), "--budget-cents", "500", "--experiment", str(TRIAL)],
                     ["--managed", str(self.session), "--budget-cents", "0", "--experiment", str(TRIAL)],
                     ["--managed", str(self.session), "--budget-cents", "0.5", "--experiment", str(TRIAL)],
                     ["--preview-session", "--managed", str(self.session), "--experiment", str(TRIAL)],
                     ["--preview", "--feedback", str(TRIAL), "--results-from", str(TRIAL)],
                     ["--preview", "--feedback", str(TRIAL), "file.md"], ["--preview"]):
            with self.subTest(args=args), patch("sys.argv", ["ask_astra", *args]), \
                    redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                ask_astra.main()
            self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.session.exists())

    def test_snapshot_precedes_bridge_and_matches_delivery(self):
        expected = self.preview("--experiment", TRIAL, mode="--preview-session")
        text = self.session / "prompt.md"
        info = self.session / "prompt.json"

        def turn(history, tools, record):
            self.assertEqual(history, [{"role": "user", "content": expected.decode()}])
            self.assertEqual(text.read_bytes(), expected)
            self.assertEqual({tool["name"] for tool in tools}, {"kb_tool"})
            revision = json.loads((self.session / "source.json").read_text())
            self.assertEqual(revision["defaults"], (TRIAL / "defaults.json").read_text())
            self.assertEqual(revision["manifest_sha256"], sha256(ask_astra.REFERENCE.read_bytes()).hexdigest())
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
