"""Offline UC-06-05 checks and an opt-in read-only test against Neuromancer."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from time import monotonic

from ax3l.interface.Astra import Astra, completed
from ax3l.interface.SnakeLabMcp import SnakeLabMcp, reporting
from evaluation.ask_astra import converse


TRIAL = Path(__file__).resolve().parents[1] / "evaluation/uc06-05"


def call(ident, name="query", **args):
    return dict(type="function_call", name=name, arguments=json.dumps(args), call_id=ident)


def message(text):
    return dict(type="message", content=[dict(type="output_text", text=text)])


def tool(name):
    return dict(name=name, description="Published tool", annotations=dict(readOnlyHint=True),
                inputSchema=dict(type="object", properties={}, additionalProperties=False))


class RelayTests(unittest.IsolatedAsyncioTestCase):
    async def test_order_state_native_only_and_refusal(self):
        lab = SnakeLabMcp(None)
        lab.tools = {"query": tool("query"), "other": tool("other")}
        results = [dict(content=[dict(type="text", text="[]")], isError=False),
                   dict(content=[dict(type="text", text="unavailable")], isError=True)]
        lab._request = AsyncMock(side_effect=results)
        state = dict(type="reasoning", encrypted_content="opaque")
        first = [state, call("one", sql="SELECT 1"), call("two", "other")]
        text = json.dumps(call("ignored"))
        requests = []

        def turn(history, tools, record):
            requests.append((list(history), tools))
            return first if len(requests) == 1 else [message(text)]

        record = Mock()
        answer = await converse("unchanged", lab, SimpleNamespace(turn=turn), record)
        self.assertEqual(answer, text)
        history, tools = requests[0]
        self.assertEqual(history, [dict(role="user", content="unchanged")])
        self.assertEqual(tools[1]["parameters"], lab.tools["other"]["inputSchema"])
        self.assertIs(tools[1]["strict"], False)
        self.assertEqual(requests[1][0][:4], history + first)
        replies = requests[1][0][4:]
        self.assertEqual([item["call_id"] for item in replies], ["one", "two"])
        self.assertEqual([json.loads(item["output"]) for item in replies], results)
        self.assertEqual(lab._request.await_count, 2)
        self.assertNotIn("opaque", str(record.call_args_list))

    async def test_unknown_tool_and_unconfirmed_turn_stop(self):
        lab = SnakeLabMcp(None)
        lab._request = AsyncMock()
        for reply, error in [([call("id", "run")], ValueError), (RuntimeError(), RuntimeError)]:
            bridge = Mock()
            bridge.turn.side_effect = [reply]
            with self.assertRaises(error):
                await converse("prompt", lab, bridge, Mock())
            bridge.turn.assert_called_once()
        lab._request.assert_not_awaited()

    async def test_discovery_and_invalid_request(self):
        client = SnakeLabMcp(None)
        client._send = AsyncMock()
        client._request = AsyncMock(side_effect=[
            dict(protocolVersion="2025-06-18", capabilities={"tools": {}}),
            dict(tools=[tool("discover")], nextCursor="more"), dict(tools=[tool("query")])])
        await client.discover()
        self.assertEqual(list(client.tools), ["discover", "query"])
        client._send.assert_awaited_once_with("notifications/initialized", {})
        with self.assertRaises(ValueError):
            await client.call("query", [])

    async def test_bad_id_and_protocol_refusal(self):
        process = SimpleNamespace(stdout=AsyncMock())
        client = SnakeLabMcp(process)
        client._send = AsyncMock()
        error = {"code": -32602, "message": "Missing arguments"}
        process.stdout.readline.return_value = (json.dumps(dict(jsonrpc="2.0", id=2, error=error))+"\n").encode()
        with self.assertRaises(ValueError):
            await client._request("tools/call")
        self.assertEqual(await client._request("tools/call"), {"error": error})

    @unittest.skipUnless(os.getenv("AX3L_CHECK_REPORTING") == "1", "requires Neuromancer SSH")
    async def test_archive(self):
        async with reporting() as lab:
            async def query(sql):
                result = await lab.call("query", dict(sql=sql))
                self.assertFalse(result["isError"], result)
                return json.loads(result["content"][0]["text"])["rows"]

            schema = await lab.call("describe_table", {"table": "episodes"})
            self.assertIn("traced", schema["content"][0]["text"])
            archives = "simulation_id IN ('archive-1970','archive-42137','archive-8675309')"
            runs = await query("SELECT simulation_id, report_sha256 FROM simulations WHERE " + archives)
            self.assertEqual(len(runs), 3)
            for run in runs:
                seed = run["simulation_id"].removeprefix("archive-")
                source = TRIAL.parent / "uc06-04/runs" / (seed + ".json")
                canonical = json.dumps(json.loads(source.read_text()), sort_keys=True, separators=(",", ":"))
                self.assertEqual(sha256(canonical.encode()).hexdigest(), run["report_sha256"])
            rows = await query("SELECT outcome, COUNT(*) AS games FROM episodes WHERE " + archives +
                               " AND epsilon_injections=0 AND epsilon_nice_injections=0 GROUP BY outcome")
            self.assertEqual(rows, [{"outcome": "max_moves", "games": 480}])
            self.assertEqual(await query("SELECT * FROM moves WHERE " + archives + " LIMIT 1"), [])
            result = await lab.call("query", {"sql": "DELETE FROM simulations WHERE 1=0"})
            self.assertTrue(result["isError"])


    async def test_catalog_refuses_write_tools(self):
        client = SnakeLabMcp(None)
        client._send = AsyncMock()
        unsafe = tool("run")
        unsafe["annotations"]["readOnlyHint"] = False
        client._request = AsyncMock(side_effect=[
            dict(protocolVersion="2025-06-18", capabilities={"tools": {}}), dict(tools=[unsafe])])
        with self.assertRaises(ValueError):
            await client.discover()

    async def test_no_tool_turn(self):
        lab = SnakeLabMcp(None)
        bridge = Mock()
        bridge.turn.return_value = [message("No lookup needed.")]
        self.assertEqual(await converse("question", lab, bridge, Mock()), "No lookup needed.")
        bridge.turn.assert_called_once()


class EvidenceTests(unittest.TestCase):
    def test_accounting_and_prompt(self):
        usage = json.loads((TRIAL / "usage.json").read_text())
        for file, field in (("question.md", "prompt_sha256"), ("answer.md", "response_sha256")):
            self.assertEqual(sha256((TRIAL / file).read_bytes()).hexdigest(), usage[field])
        self.assertEqual(len(usage["tool_calls"]), 10)
        self.assertEqual(len(usage["calls"]), 5)
        for row in usage["calls"]:
            self.assertEqual(row["application"], "ax3l6")
            self.assertEqual(row["status"], "succeeded")
            self.assertFalse({"transaction_id", "provider_id"} & row.keys())
            self.assertEqual(row["total_tokens"], row["input_tokens"] + row["output_tokens"])
        for field, total in usage["totals"].items():
            self.assertEqual(sum(row[field] for row in usage["calls"]), total)


class BridgeTests(unittest.TestCase):
    def test_tool_only_completion_and_cut_stream(self):
        metrics = SimpleNamespace(timeout_seconds=10)
        delta = b'data: {"type":"response.function_call_arguments.delta"}\n'
        measure = Mock()
        with self.assertRaises(ValueError):
            completed(BytesIO(delta), metrics, monotonic(), 4096, measure)
        response = dict(status="completed", output=[call("id")])
        event = json.dumps(dict(type="response.completed", response=response)).encode()
        stream = BytesIO(delta + b"data: " + event + b"\n")
        self.assertEqual(completed(stream, metrics, monotonic(), 4096, measure), response["output"])
        measure.assert_called_once_with(response, metrics)

    @patch("ax3l.interface.Astra.request")
    def test_mismatch_stops_before_dispatch(self, provider):
        bridge = Astra.__new__(Astra)
        bridge.settings = SimpleNamespace(MODEL="test", PROVIDER_TIMEOUT=20, MAX_STREAM=10, HOST="example")
        bridge.metrics = Mock(return_value=Mock(success=False, model="test", transaction_id="id",
                                                input_tokens=4, output_tokens=2, total_tokens=6, provider_id="p"))
        bridge.measure = Mock()
        bridge.journal = Mock()
        bridge.client = Mock()
        bridge.client.usage.return_value = [dict(status="succeeded", model="test", provider_id="p",
                                                  input_tokens=4, output_tokens=2, total_tokens=7)]
        provider.return_value = [call("one")]
        with self.assertRaisesRegex(RuntimeError, "Unconfirmed"):
            bridge.turn([], [], Mock())
        bridge.journal.finish.assert_called_once()
        bridge.client.usage.assert_called_once_with("id")
        self.assertFalse(json.loads(provider.call_args.args[2])["store"])
