"""UC-06-07 offline contracts. No subscription, journal or project key required."""

from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from ax3l.app.ManagedSession import configuration, managed
from ax3l.interface.Agents import Agents, project_key


class ManagedTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.catalog = {"query": dict(name="query", description="Ask Snake Lab",
                                     inputSchema={"type": "object", "properties": {}})}
        self.lab = SimpleNamespace(tools=self.catalog, call=AsyncMock(return_value={"content": []}))
        self.api = Mock()
        stores = [dict(type="memory", store_id="mem_1"), dict(type="history", store_id="hist_1")]
        self.api.stores.return_value = stores
        agent = configuration("Q", "gpt-6.3-astra", stores, self.catalog)["agent"]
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

    async def invoke(self):
        with patch("ax3l.app.ManagedSession.reporting") as lab, patch("asyncio.sleep", new=AsyncMock()):
            lab.return_value.__aenter__.return_value = self.lab
            return await managed("Q", self.bridge, self.api, self.record)

    async def test_native_results_cumulative_usage_and_history(self):
        text, actual = await self.invoke()
        self.assertEqual(text, "Done")
        request = json.loads(self.api.start.call_args.args[0])
        self.assertEqual(request["input"], "Q")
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
