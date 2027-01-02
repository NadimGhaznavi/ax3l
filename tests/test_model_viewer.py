"""Build the reviewed Ax3l diagrams without opening a window or publishing."""

import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build-model"


@unittest.skipUnless((ROOT / ".venv-model/bin/python").is_file(), "set up .venv-model for viewer checks")
class ModelViewerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "model with spaces"

    def build(self, *args):
        result = subprocess.run([SCRIPT, "--output", self.output, *args], cwd=self.output.parent,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = (self.output / "model.js").read_text()
        model = json.loads(payload.strip().removeprefix("window.bmumlModel=").removesuffix(";"))
        self.assertEqual(model["project"], "Ax3l")
        self.assertEqual([(item["path"], item["view"]["type"]) for item in model["entries"]], [
            ("docs/up/use-cases.md", "use-case"),
            ("docs/up/analysis.md", "analysis-class"), ("docs/up/analysis.md", "analysis-class"),
            ("docs/up/analysis.md", "analysis-class"),
            ("docs/up/design.md", "design-class"), ("docs/up/design.md", "design-class"),
            ("docs/up/design.md", "design-class"),
            ("docs/up/UC-05.md", "sequence"),
            ("docs/up/UC-05.md", "deployment"), ("docs/up/UC-06.md", "sequence"),
            ("docs/up/UC-06.md", "deployment"), ("docs/up/UC-06.md", "sequence"),
            ("docs/up/UC-04.md", "sequence")])
        for entry in model["entries"]:
            lines = (ROOT / entry["path"]).read_text().splitlines()
            block = lines[entry["line"] - 1:entry["end"]]
            self.assertEqual((block[0], block[-1]), ("```json bmuml", "```"))
            self.assertEqual(json.loads("\n".join(block[1:-1])), entry["view"])
        for scenario, shared in (("UC-05", "evaluation/run_baseline.py"),
                                 ("UC-06", "replay/batch"),
                                 ("UC-04", "dashboard/snapshot")):
            views = {e["view"]["type"]: e["view"] for e in model["entries"]
                     if e["view"]["title"].startswith(scenario)}
            for kind in ("analysis-class", "design-class"):
                classes = views[kind]["classes"]
                members = [m for c in classes for m in c.get("operations", [])]
                links = {item.get("modelId") for item in classes + members}
                self.assertIn(scenario, links)
                self.assertIn(shared, links)
            sequence = views["sequence"]
            self.assertIn(shared, {i.get("modelId") for i in sequence["lifelines"] + sequence["messages"]})
            if scenario == "UC-05":
                self.assertIn(shared, {i.get("modelId") for i in views["deployment"]["artifacts"]})
        return model

    def test_offline_browser_and_navigation(self):
        entries = self.build()["entries"]
        html = (self.output / "index.html").read_text()
        self.assertIn("data-bmuml-browser", html)
        for asset in re.findall(r'(?:href|src)="([^"]+)"', html):
            self.assertTrue((self.output / asset).is_file(), asset)
        for entry in entries:
            self.assertEqual((self.output / entry["url"]).resolve(), ROOT / entry["path"])
        self.assertEqual({u["modelId"] for u in entries[0]["view"]["useCases"]}, {"UC-04", "UC-05", "UC-06"})

    def test_site_links_target_pinned_source_ranges(self):
        revision = "ab" * 20
        model = self.build("--site", "--repository", "NadimGhaznavi/ax3l", "--revision", revision)
        self.assertFalse((self.output / "index.html").exists())
        for item in model["entries"]:
            self.assertEqual(item["url"], f"https://github.com/NadimGhaznavi/ax3l/blob/{revision}/"
                             f"{item['path']}?plain=1#L{item['line']}-L{item['end']}")
