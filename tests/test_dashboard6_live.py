"""UC-04. Refresh the display from completed simulations and scoped receipts."""

from contextlib import closing
from datetime import datetime, timezone
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from evaluation.live_dashboard import accounting, associate, association, collect, publish
from evaluation.score_experiment import TRIAL
from evaluation.serve_dashboard import DashboardServer, FEED_LIMIT, MEDIA, public_feed


def receipt(**changes):
    return dict(application="ax3l6", transaction_id="private", status="succeeded", model="gpt-6.3-astra",
                input_tokens=1000, cached_input_tokens=700, cache_write_input_tokens=100,
                output_tokens=200, reasoning_output_tokens=80, total_tokens=1200) | changes


class AccountingTests(TestCase):
    def test_private_trial_binding_and_size_limit(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "private" / "current.json"
            self.assertIsNone(association(path))
            key = "edc15f64-1250-4d33-a601-33731684d066"
            associate(TRIAL, key, path)
            self.assertEqual(association(path), (TRIAL, key))
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            with self.assertRaises(ValueError):
                publish(path, {"records": "x" * FEED_LIMIT})
            self.assertEqual(association(path), (TRIAL, key))
            path.write_bytes(b"x" * (FEED_LIMIT + 1))
            with self.assertRaisesRegex(ValueError, "Oversized"):
                public_feed(path)
            publish(path, dict(trial="../other", transaction=key))
            with self.assertRaises(ValueError):
                association(path)

    def test_cost_counts_cached_and_reasoning_only_once(self):
        result = accounting([receipt()])
        self.assertAlmostEqual(result["estimated_usd"], (200*8 + 700*0.4 + 100*10 + 200*40)/1e6)
        result = accounting([receipt(cache_write_input_tokens=None)])
        self.assertEqual(result["assumed_writes"], 1)
        self.assertAlmostEqual(result["estimated_usd"], (700*0.4 + 300*10 + 200*40)/1e6)
        self.assertIsNone(accounting([receipt(status="pending")])["estimated_usd"])
        self.assertIsNone(accounting([receipt(input_tokens=None)])["estimated_usd"])
        self.assertIsNone(accounting([receipt(cached_input_tokens=None)])["estimated_usd"])

    def test_wrong_scope_duplicates_and_inconsistent_counters(self):
        for rows in ([receipt(application="other")], [receipt(), receipt()],
                     [receipt(cached_input_tokens=999)], [receipt(total_tokens=200)]):
            with self.assertRaises(ValueError):
                accounting(rows)


class ReaderTests(IsolatedAsyncioTestCase):
    async def test_reference_scores_survive_refresh_without_a_kpi(self):
        trial = TRIAL.parent / "uc06-10"
        lab = AsyncMock()
        lab.call.side_effect = [
            dict(isError=False, content=[dict(text=json.dumps(dict(
                rows=json.loads(path.read_text())["result"]["epochs"], next_offset=None)))])
            for path in sorted((trial / "runs").glob("*.json"))
        ]
        feed = await collect(lab, lambda key: [receipt()], [trial], (trial, "private"))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "dashboard.json"
            publish(path, feed)
            record, = json.loads(public_feed(path))["records"]
            self.assertTrue(record["outside_experiment"])
            self.assertEqual([r["high_score"] for r in record["runs"]], [397] * 3)
            self.assertEqual((record["eligible"], record["kpi"]), (0, None))
            feed["records"][0].update(kpi=397, eligible=3)
            publish(path, feed)
            with self.assertRaisesRegex(ValueError, "KPI"):
                public_feed(path)

    async def test_new_receipt_without_simulations(self):
        with TemporaryDirectory() as temp:
            trial = Path(temp) / "uc06-12"
            def journal(key):
                self.assertEqual(key, "private")
                return [receipt(status="pending", total_tokens=None)]
            lab = AsyncMock()
            feed = await collect(lab, journal, [trial], (trial, "private"))
            self.assertNotIn("private", json.dumps(feed))
            self.assertIsNone(feed["records"][0]["tokens"])
            self.assertEqual(feed["records"][0]["usage"]["pending"], 1)
            lab.call.assert_not_awaited()

    async def test_episodes_must_match_the_checked_trial(self):
        lab = AsyncMock()
        pages = []
        for path in sorted((TRIAL / "runs").glob("*.json")):
            episodes = json.loads(path.read_text())["result"]["epochs"]
            for batch, offset in [(episodes[:1000], 1000), (episodes[1000:], None)]:
                data = dict(rows=batch, next_offset=offset)
                pages.append(dict(isError=False, content=[dict(text=json.dumps(data))]))
        lab.call.side_effect = pages
        calls = json.loads((TRIAL / "usage.json").read_text())["calls"]
        journal = lambda: [dict(row, transaction_id=str(i)) for i, row in enumerate(calls)]
        feed = await collect(lab, journal, [TRIAL])
        record, = feed["records"]
        self.assertEqual(record["tokens"], 8542)
        self.assertAlmostEqual(record["kpi"], 43 / 3)
        self.assertEqual(lab.call.await_count, 6)
        self.assertNotIn("transaction_id", json.dumps(feed))
        lab.call.side_effect = pages[2:4]
        with self.assertRaisesRegex(ValueError, "match"):
            await collect(lab, journal, [TRIAL])


class RefreshTests(TestCase):
    def test_same_server_fresh_reads_reject_untrusted_payloads(self):
        page = b'<title>Ax3l 6.x</title><script>const records=[{}];Plotly.react()</script></html>'
        with TemporaryDirectory() as temp:
            path = Path(temp) / "dashboard.json"
            def get():
                with closing(http.client.HTTPConnection(*server.server_address, timeout=4)) as client:
                    client.request("GET", "/", headers={"Accept":MEDIA})
                    reply = client.getresponse()
                    self.assertEqual(reply.getheader("Vary"), "Accept")
                    self.assertEqual(reply.getheader("Cache-Control"), "no-store")
                    return reply.status, json.loads(reply.read())

            with DashboardServer(("127.0.0.1", 0), page, path) as server:
                thread = Thread(target=server.serve_forever)
                thread.start()
                try:
                    self.assertEqual(get()[0], 503)
                    record = dict(id="UC-06-10", label="private", usage=accounting([receipt()]),
                                  tokens=1200, runs=[], eligible=0, kpi=None, secret="private")
                    feed = dict(updated=datetime.now(timezone.utc).isoformat(), records=[record])
                    publish(path, feed)
                    status, value = get()
                    self.assertEqual(status, 200)
                    self.assertNotIn("private", json.dumps(value))
                    record.update(runs=[dict(seed=1, scores=[0,2], high_score=2, peak_episode=2,
                                             moves=9, epochs=2, outcomes={"wall":2})])
                    publish(path, feed)
                    self.assertEqual(get()[1]["records"][0]["runs"][0]["scores"], [0,2])
                    record["kpi"] = 2
                    publish(path, feed)
                    self.assertEqual(get()[0], 503)
                    record.update(kpi=None, id="<img>")
                    publish(path, feed)
                    self.assertEqual(get()[0], 503)
                    path.write_bytes(b"{")
                    self.assertEqual(get()[0], 503)
                finally:
                    server.shutdown()
                    thread.join()
