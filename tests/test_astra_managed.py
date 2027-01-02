"""UC-06-07 offline contracts. No subscription, journal or project key required."""

from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from ax3l.app.ManagedSession import USAGE, configuration, managed
from ax3l.interface.Agents import Agents, project_key


class ManagedTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.catalog = {"query": dict(name="query", description="Ask Snake Lab",
                                     inputSchema={"type": "object", "properties": {}})}
        self.lab = SimpleNamespace(tools=self.catalog, call=AsyncMock(return_value={"content": []}))
        self.api = Mock()
        stores = [dict(type="memory", store_id="mem_1"), dict(type="history", store_id="hist_1")]
        self.api.stores.return_value = stores
        agent = configuration("Q", "gpt-6.3-astra", stores, self.catalog | {USAGE["name"]: USAGE})["agent"]
        self.action = dict(type="function_call", name="query", arguments={"sql": "SELECT 1"},
                           turn_id="turn_1", call_id="call_1")
        self.waiting = dict(id="as_1", status="requires_action", agent=agent,
                            usage=dict(total_tokens=3), required_actions=[self.action])
        self.done = dict(id="as_1", status="idle", agent=agent, spend_control=dict(consumed=2),
                         usage=dict(input_tokens=5, output_tokens=3, total_tokens=8))
        self.api.start.return_value = self.waiting
        self.api.session.side_effect = [self.waiting, self.done]
        final = dict(type="message", role="assistant", status="completed", phase="final_answer",
                     content=[dict(type="output_text", text="Done")])
        self.api.items.return_value = [dict(type="history_search"), final]
        self.metrics = SimpleNamespace()
        self.record = Mock()

        @contextmanager
        def metered(data, record, effort):
            self.assertEqual(effort, "persistent")
            yield self.metrics, 0

        def measure(value, metrics):
            vars(metrics).update(value["usage"])

        self.bridge = SimpleNamespace(settings=SimpleNamespace(MODEL="gpt-6.3-astra"),
                                      metered=metered, measure=Mock(side_effect=measure))

    async def invoke(self, **options):
        with patch("ax3l.app.ManagedSession.reporting") as lab, patch("asyncio.sleep", new=AsyncMock()):
            lab.return_value.__aenter__.return_value = self.lab
            return await managed("Q", self.bridge, self.api, self.record, **options)

    def budgeted(self):
        self.action.update(name=USAGE["name"], arguments={})
        self.waiting["spend_control"] = dict(limit=500, consumed=None)
        self.done["spend_control"] = dict(limit=500, consumed=2)

    async def test_budget_and_live_usage_are_local_and_cumulative(self):
        self.budgeted()
        _, summary = await self.invoke(budget_cents=500)
        request = json.loads(self.api.start.call_args.args[0])
        self.assertEqual(request["spend_control"], {"limit": 500})
        self.assertEqual(request["agent"]["tools"][-1]["name"], "session_usage")
        self.api.submit.assert_called_once()
        event, = self.api.submit.call_args.args[1]
        self.assertEqual(json.loads(event["output"]), dict(usage={"total_tokens": 3},
                                                           spend_control={"limit": 500, "consumed": None}))
        self.lab.call.assert_not_awaited()
        self.assertEqual(summary["spend_control"], {"limit": 500, "consumed": 2})
        self.assertEqual(self.metrics.total_tokens, 8)
        self.assertEqual(sum(a.args[0] == "reading" for a in self.record.call_args_list), 2)
        self.api.turn_usage.assert_not_called()

    async def test_uncapped_session_can_read_active_turn_before_receipt(self):
        self.action.update(name="session_usage", arguments={})
        control = dict(limit=None, consumed=1)
        self.waiting.update(usage=None, spend_control=control)
        tokens = dict(input_tokens=4, input_tokens_details=dict(cached_tokens=3),
                      output_tokens=1, total_tokens=5)
        self.api.turn_usage.return_value = tokens
        await self.invoke()
        request = json.loads(self.api.start.call_args.args[0])
        self.assertNotIn("spend_control", request)
        self.assertEqual(request["agent"]["tools"][-1]["name"], "session_usage")
        self.api.turn_usage.assert_called_once_with("as_1", "turn_1")
        self.api.submit.assert_called_once()
        event, = self.api.submit.call_args.args[1]
        self.assertEqual(json.loads(event["output"]), dict(usage=tokens, spend_control=control,
                         ax3l=dict(estimated_usd=0.0000512, assumed_cache_writes=True)))
        self.lab.call.assert_not_awaited()
        self.bridge.measure.assert_called_once()
        self.assertEqual(self.metrics.total_tokens, 8)

    async def test_missing_counts_do_not_hide_spend_or_imply_zero(self):
        self.action.update(name="session_usage", arguments={})
        self.waiting.update(usage=None, spend_control=dict(limit=None, consumed=1))
        self.api.turn_usage.return_value = None
        await self.invoke()
        event, = self.api.submit.call_args.args[1]
        self.assertEqual(json.loads(event["output"]), dict(usage=None, spend_control=self.waiting["spend_control"]))

    async def test_optional_turn_read_failure_does_not_end_research(self):
        self.action.update(name="session_usage", arguments={})
        self.waiting.update(usage=None)
        self.api.turn_usage.side_effect = ConnectionError("unavailable")
        await self.invoke()
        self.record.assert_any_call("turn_usage_unavailable", "ConnectionError")
        event, = self.api.submit.call_args.args[1]
        self.assertEqual(json.loads(event["output"]), dict(usage=None, spend_control=None))
        self.assertEqual(self.metrics.total_tokens, 8)

    async def test_unconfirmed_limit_cancels_once_without_answering(self):
        self.budgeted()
        self.waiting["spend_control"]["limit"] = None
        with self.assertRaisesRegex(RuntimeError, "confirm the requested budget"):
            await self.invoke(budget_cents=500)
        self.api.submit.assert_called_once_with("as_1", [{"type": "agent.session.input.cancel"}])
        self.lab.call.assert_not_awaited()
        self.api.items.assert_not_called()
        self.assertEqual(self.metrics.total_tokens, 8)

    async def test_budget_exhaustion_stops_and_measures(self):
        self.budgeted()
        self.api.start.return_value = dict(self.done, status="budget_reached",
                                           spend_control=dict(limit=500, consumed=501))
        with self.assertRaisesRegex(RuntimeError, "reached its budget"):
            await self.invoke(budget_cents=500)
        self.api.start.assert_called_once()
        self.api.submit.assert_not_called()
        self.assertEqual(self.metrics.total_tokens, 8)

    async def test_idle_can_precede_usage_without_a_second_turn(self):
        self.budgeted()
        early = dict(self.done, usage=None)
        self.api.start.return_value = early
        self.api.session.side_effect = [early, self.done]
        _, result = await self.invoke(budget_cents=500)
        self.api.start.assert_called_once()
        self.api.submit.assert_not_called()
        self.assertEqual(self.metrics.total_tokens, 8)
        self.bridge.measure.assert_called_once()
        self.record.assert_any_call("waiting_for_usage", "idle")
        self.assertEqual(result["spend_control"]["consumed"], 2)

    async def test_reject_bad_budgets_and_tool_collision(self):
        for limit in (True, -1, 0, 1.1, "200"):
            with self.assertRaises(ValueError):
                await self.invoke(budget_cents=limit)
        self.catalog["session_usage"] = USAGE
        with self.assertRaisesRegex(ValueError, "overlap"):
            await self.invoke()
        with self.assertRaisesRegex(ValueError, "overlap"):
            await self.invoke(budget_cents=500)
        self.api.start.assert_not_called()

    async def test_native_results_cumulative_usage_and_history(self):
        text, actual = await self.invoke()
        self.assertEqual(text, "Done")
        request = json.loads(self.api.start.call_args.args[0])
        self.assertEqual(request["input"], "Q")
        self.assertNotIn("spend_control", request)
        self.assertEqual(request["agent"]["tools"][:2], self.api.stores.return_value)
        self.assertEqual(request["agent"]["reasoning"], {"effort": "persistent"})
        self.assertNotIn("strict", request["agent"]["tools"][2])
        self.assertEqual(request["environment"], {"type": "none"})
        self.lab.call.assert_awaited_once_with("query", {"sql": "SELECT 1"})
        self.api.submit.assert_called_once()
        ident, results = self.api.submit.call_args.args
        self.assertEqual((ident, results[0]["turn_id"], results[0]["call_id"]), ("as_1", "turn_1", "call_1"))
        self.assertEqual(json.loads(results[0]["output"]), {"content": []})
        self.bridge.measure.assert_called_once()
        self.assertEqual(self.metrics.total_tokens, 8)
        self.assertEqual(actual["items"]["history_search"], 1)
        self.assertEqual(actual["spend_control"]["consumed"], 2)

    async def test_refuse_wrong_store_and_unknown_actions(self):
        self.waiting["agent"]["tools"] = []
        with self.assertRaisesRegex(ValueError, "requested tools"):
            await self.invoke()
        self.lab.call.assert_not_awaited()

    async def test_no_execution_on_unrequested_tool(self):
        self.action["name"] = "run"
        with self.assertRaisesRegex(ValueError, "Unexpected action"):
            await self.invoke()
        self.lab.call.assert_not_awaited()

    async def test_record_failure_without_resubmitting(self):
        self.api.start.return_value = dict(self.done, status="failed", error={"code": "model"})
        with self.assertRaises(RuntimeError):
            await self.invoke()
        self.api.start.assert_called_once()
        self.assertEqual(self.metrics.total_tokens, 8)

    async def test_usage_and_final_answer_must_be_confirmed(self):
        self.api.start.return_value = self.done
        self.api.items.return_value = [dict(type="message", role="assistant", status="completed",
                                            phase="commentary", content=[])]
        with self.assertRaisesRegex(ValueError, "assistant answer"):
            await self.invoke()
        self.done["usage"]["total_tokens"] = 18
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            await self.invoke()


class ProjectTests(TestCase):
    def test_turn_usage_only_returns_matching_root_counters(self):
        client = Agents.__new__(Agents)
        turn = dict(session_id="as_1", id="turn_1", usage=dict(total_tokens=5))
        client.request = Mock(return_value=turn)
        self.assertEqual(client.turn_usage("as_1", "turn_1"), turn["usage"])
        client.request.assert_called_once_with("agents/sessions/as_1/turns/turn_1")
        turn["subagent_id"] = "worker"
        self.assertIsNone(client.turn_usage("as_1", "turn_1"))
        with self.assertRaisesRegex(ValueError, "Unexpected agent turn"):
            client.turn_usage("as_1", "turn_2")

    def test_store_reuse_and_interrupted_provisioning(self):
        client = Agents.__new__(Agents)
        client.request = Mock(side_effect=[{"id": i} for i in ("hist", "hist", "mem", "mem", "hist", "mem")])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pair = client.stores(root, prepare=True)
            self.assertEqual(pair, client.stores(root, prepare=True))
            self.assertEqual(pair, client.stores(root))
            self.assertEqual(client.request.call_count, 6)
            (root / "history").write_text("")
            with self.assertRaises(ValueError):
                client.stores(root, prepare=True)
            self.assertEqual(client.request.call_count, 6)

    def test_private_file_only_and_redaction(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "key"
            secret = "sk-svcacct-" + "s" * 60
            path.write_text(secret)
            path.chmod(0o644)
            with self.assertRaises(PermissionError):
                project_key(path)
            path.chmod(0o600)
            with patch("ax3l.interface.Agents.HTTPSConnection") as https:
                response = https.return_value.getresponse.return_value.__enter__.return_value
                response.status = 403
                response.headers.get_content_type.return_value = "application/json"
                response.read.return_value = json.dumps(dict(error=dict(code="denied", message=secret))).encode()
                with self.assertRaisesRegex(ConnectionError, "denied") as failure:
                    Agents(path).check("gpt-6.3-astra")
                self.assertNotIn(secret, str(failure.exception))
                https.return_value.request.assert_called_once()

    def test_pagination(self):
        client = Agents.__new__(Agents)
        client.request = Mock(side_effect=[dict(data=[1], has_more=True, last_id="last"),
                                           dict(data=[2], has_more=False)])
        self.assertEqual(list(client.items("as_1")), [1, 2])
        self.assertIn("after=last", client.request.call_args.args[0])


class CredentialTests(TestCase):
    def test_preview_delivery_redaction_reinstall_and_revocation(self):
        from evaluation.scripts import credentials

        with TemporaryDirectory() as directory, patch.object(credentials, "FILE_ROOT", Path(directory)), \
                patch.object(credentials, "lookup", return_value=b"external-fixture") as source, \
                patch("builtins.print") as log, patch.object(credentials, "command") as ipa:
            target = Path(directory) / "openai/value"
            provision, = credentials.prepare("provision")
            self.assertFalse(target.exists())
            provision()
            credentials.prepare("verify")
            inode = target.stat().st_ino
            credentials.prepare("provision")[0]()
            self.assertEqual(inode, target.stat().st_ino)
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("external-fixture", str(log.call_args_list))
            target.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "Unsafe credential"):
                credentials.prepare("verify")
            target.chmod(0o600)
            credentials.prepare("revoke", "openai")[0]()
            self.assertFalse(target.exists())
            ipa.assert_not_called()
            source.return_value = None
            with self.assertRaisesRegex(ValueError, "Missing source vault"):
                credentials.prepare("provision")
