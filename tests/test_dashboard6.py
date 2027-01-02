"""UC-04 acceptance for the isolated ax3l6 dashboard backend."""

import http.client
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from evaluation.serve_dashboard import DashboardServer


ROOT = Path(__file__).resolve().parents[1]


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The release tests need only Python. Container build supplies the real locked JS.
        with TemporaryDirectory() as temp:
            script = Path(temp) / "plotly.min.js"
            script.write_text("/* local chart asset */")
            cls.page = subprocess.check_output([
                sys.executable, "-B", str(ROOT / "evaluation/build_dashboard.py"), "--plotly", str(script)])
        cls.server = DashboardServer(("127.0.0.1", 0), cls.page)
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, method="GET", **headers):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(client.close)
        client.request(method, path, headers=headers)
        reply = client.getresponse()
        return reply, reply.read()

    def test_verified_results_and_brand(self):
        reply, data = self.request("/", Accept="text/html")
        self.assertEqual(reply.status, 200)
        self.assertEqual(data, self.page)
        self.assertEqual(reply.getheader("Content-Type"), "text/html; charset=utf-8")
        for placeholder in (b"/*LOGO*/", b"/*LANDSCAPE*/", b"/*PLOTLY*/", b"/*HISTORY*/"):
            self.assertNotIn(placeholder, data)
        self.assertIn(b"/* local chart asset */", data)
        self.assertEqual(data.count(b"data:image/png;base64,"), 2)
        history = json.loads(data.split(b"const records=", 1)[1].split(b";", 1)[0])
        trial = history[-1]
        self.assertEqual([r["high_score"] for r in trial["runs"]], [18, 13, 12])
        self.assertEqual(sum(len(r["scores"]) for r in trial["runs"]), 4500)
        self.assertAlmostEqual(trial["kpi"], 43 / 3)
        self.assertTrue(all(item["kpi"] is None for item in history[:-1]))

    def test_revalidation_and_readiness(self):
        first, _ = self.request("/", Accept="text/html")
        reply, data = self.request("/", Accept="text/html", **{"If-None-Match": first.getheader("ETag")})
        self.assertEqual((reply.status, data), (304, b""))
        self.assertEqual(reply.getheader("Vary"), "Accept")
        reply, data = self.request("/", Accept="text/html", **{"If-None-Match": '"old"'})
        self.assertEqual((reply.status, data), (200, self.page))
        reply, data = self.request("/health")
        self.assertEqual(reply.status, 200)
        self.assertEqual(data, b'{"status":"ok","components":{"http":"ok"}}')

    def test_bmops_identity_and_html_do_not_share_a_cache_entry(self):
        html, page = self.request("/", Accept="text/html,application/xhtml+xml,*/*;q=0.8")
        self.assertEqual(page, self.page)
        self.assertEqual(html.getheader("Vary"), "Accept")
        for accept in (None, "*/*", "application/json", "text/html;q=0", "text/html;q=bad"):
            headers = {"Accept": accept} if accept else {}
            headers["If-None-Match"] = html.getheader("ETag")
            reply, data = self.request("/", **headers)
            self.assertEqual(reply.status, 200)
            self.assertEqual(reply.getheader("Vary"), "Accept")
            self.assertEqual(reply.getheader("Content-Type"), "application/json")
            self.assertEqual(data, b'{"app":"ax3l6"}')

    def test_no_file_server_or_mutations(self):
        for path in ("/index.html", "/../serve_dashboard.py", "/?path=other", "/evaluation/credentials.json"):
            self.assertEqual(self.request(path)[0].status, 404)
        for method in ("POST", "PUT", "DELETE"):
            self.assertGreaterEqual(self.request("/", method)[0].status, 400)

    def test_incomplete_dashboard_refuses_startup(self):
        with self.assertRaises(ValueError):
            DashboardServer(("127.0.0.1", 0), self.page[:100])
