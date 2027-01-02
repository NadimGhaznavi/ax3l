"""UC-06-09. Exercise the copy without importing or running Snake Lab."""

import ast
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import unittest
from unittest.mock import AsyncMock, Mock, patch

from ax3l.app.ManagedSession import results
from ax3l.interface.SourceCopy import SourceCopy
from ax3l.presentation.AstraPrompts import AstraPrompts
from evaluation.ask_astra import REFERENCE, converse


class CopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SourceCopy(REFERENCE, "{}", AstraPrompts().contents)

    def test_single_expanded_contents_links_directly_to_every_file_once(self):
        page = self.source.read({"url": "/"})["page"]
        links = re.findall(r"\]\(([^)]+)\)", page)
        self.assertEqual(len(links), 230)
        self.assertCountEqual(links, self.source.files.keys())
        self.assertIn("- **snake-lab/**", page)
        self.assertIn("  - **prototypes/**", page)
        self.assertIn("    - **e1/**", page)
        self.assertIn("      - [`runtime.py`](/snake-lab/prototypes/e1/runtime.py)", page)
        self.assertIn("/snake-lab/snakelab/server/Simulator.py", links)
        self.assertIn("/snake-lab/tests/test_e1_runtime.py", links)
        for url in links:
            reply = self.source.read({"url": url})
            self.assertEqual(reply["url"], url)
            self.assertEqual(reply["content"], self.source.files[url])

    def test_three_factory_signatures(self):
        stubs = [name for name in self.source.files if name.startswith("/stubs/")]
        self.assertEqual(stubs, ["/stubs/model.py", "/stubs/replay.py", "/stubs/training.py"])

        def signatures(path):
            text = self.source.read({"url": path})["content"]
            return {f.name: [a.arg for a in f.args.args] for f in ast.parse(text).body
                    if isinstance(f, ast.FunctionDef) and not f.name.startswith("_")}

        for stub in stubs:
            self.assertEqual(signatures(stub), signatures(stub.replace("stubs/", "snake-lab/prototypes/e1/builtin/")))

    def test_exact_bytes_ranges_and_paged_search(self):
        path = "/snake-lab/prototypes/e1/runtime.py"
        content = self.source.read(dict(url=path))["content"]
        self.assertEqual(content.encode(), (REFERENCE.with_suffix("") / path[1:]).read_bytes())
        hit, = self.source.read(dict(url=path, search=".build_trainer,"))["matches"]
        part = self.source.read(dict(url=path, start=hit["line"], end=hit["line"]))
        self.assertEqual(part["content"], hit["text"] + "\n")
        page = self.source.read(dict(url="/", search="def "))
        self.assertEqual(page["next_offset"], 50)
        more = self.source.read(dict(url="/", search="def ", offset=page["next_offset"]))
        self.assertTrue(more["matches"])
        self.assertNotIn(more["matches"][0], page["matches"])

    def test_no_host_paths_writes_or_name_collisions(self):
        for path in ("/etc/passwd", "../reference.json", "/snake-lab/../stubs/model.py", "unlisted"):
            self.assertIn("error", self.source.read(dict(url=path)))
        for args in ({}, {"url": []}, {"url": "/stubs/model.py", "start": True},
                     {"url": "/stubs/model.py", "write": "new text"}):
            self.assertIn("error", self.source.read(args))
        with self.assertRaises(TypeError):
            self.source.files["/stubs/model.py"] = ""
        with self.assertRaises(ValueError):
            self.source.catalog({"kb_tool": {}})

    def test_session_is_frozen_and_next_load_rejects_drift_or_links(self):
        with TemporaryDirectory() as folder:
            manifest = Path(folder) / "copy.json"
            name = "snake-lab/file.py"
            path = manifest.with_suffix("") / name
            path.parent.mkdir(parents=True)
            path.write_bytes(b"original\r\n")
            manifest.write_text(json.dumps(dict(release="test", commit="abc",
                                                files={name: sha256(path.read_bytes()).hexdigest()})))
            source = SourceCopy(manifest, "{}", AstraPrompts().contents)
            path.write_bytes(b"changed")
            self.assertEqual(source.read(dict(url="/" + name))["content"], "original\r\n")
            with self.assertRaisesRegex(ValueError, "Changed reference"):
                SourceCopy(manifest, "{}", AstraPrompts().contents)
            path.unlink()
            other = Path(folder) / "private"
            other.write_bytes(b"original\r\n")
            path.symlink_to(other)
            with self.assertRaisesRegex(ValueError, "Invalid reference"):
                SourceCopy(manifest, "{}", AstraPrompts().contents)


class RoutingTests(unittest.IsolatedAsyncioTestCase):
    async def test_managed_local_only_and_mixed_actions(self):
        source = SourceCopy(REFERENCE, "{}", AstraPrompts().contents)
        catalog = source.catalog({"query": {"name": "query"}})
        read = dict(type="function_call", name="kb_tool", arguments=dict(url="/stubs/model.py"),
                    call_id="call_1", turn_id="turn_1")
        query = dict(read, name="query", call_id="call_2", arguments={"sql": "SELECT 1"})
        with patch("ax3l.app.ManagedSession.reporting") as reporting:
            events = await results([read], catalog, Mock(), {}, source)
            reporting.assert_not_called()
            self.assertIn("def build_model", json.loads(events[0]["output"])["content"])
            lab = reporting.return_value.__aenter__.return_value
            lab.tools = {"query": catalog["query"]}
            lab.call = AsyncMock(return_value={"content": []})
            events = await results([query, read], catalog, Mock(), {}, source)
            self.assertEqual([item["call_id"] for item in events], ["call_2", "call_1"])
            lab.call.assert_awaited_once_with("query", query["arguments"])

    async def test_subscription_source_reads_stay_local(self):
        source = SourceCopy(REFERENCE, "{}", AstraPrompts().contents)
        lab = Mock(tools={}, call=AsyncMock())
        bridge = Mock()
        bridge.turn.side_effect = [
            [dict(type="function_call", call_id="one", name="kb_tool", arguments='{"url":"/"}')],
            [dict(type="message", content=[dict(type="output_text", text="done")])],
        ]
        record = Mock()
        self.assertEqual(await converse("question", lab, bridge, record, source), "done")
        lab.call.assert_not_awaited()
        result, = [value for (event, value), _ in record.call_args_list if event == "result"]
        self.assertIn("stubs/training.py", json.loads(result["output"])["page"])
