"""Snake Lab 4.x reporting over the authorized SSH stdio endpoint."""

import asyncio
from contextlib import asynccontextmanager
import json

PROTOCOL = "2025-06-18"
SSH = ("ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
       "neuromancer", "snakelab4-mcp")


class SnakeLabMcp:
    def __init__(self, process):
        self.process = process
        self.sequence = 0
        self.tools = {}

    async def _send(self, method, params, **fields):
        message = dict(jsonrpc="2.0", method=method, params=params, **fields)
        data = json.dumps(message, allow_nan=False).encode() + b"\n"
        if len(data) > 1024 * 1024:
            raise ValueError("Request exceeds Snake Lab's stdio limit")
        self.process.stdin.write(data)
        await self.process.stdin.drain()

    async def _request(self, method, **params):
        self.sequence += 1
        async with asyncio.timeout(30):
            await self._send(method, params, id=self.sequence)
            line = await self.process.stdout.readline()
        if not line.endswith(b"\n"):
            raise ConnectionError("Incomplete Snake Lab MCP reply")
        reply = json.loads(line)
        if (not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0"
                or type(reply.get("id")) is not int or reply["id"] != self.sequence
                or ("result" in reply) == ("error" in reply)):
            raise ValueError("Invalid Snake Lab MCP response")
        if "error" in reply:
            if method == "tools/call" and reply["error"]["code"] == -32602:
                return {"error": reply["error"]}
            raise RuntimeError(f"Snake Lab MCP error {reply['error']['code']}")
        return reply["result"]

    async def discover(self):
        hello = await self._request("initialize", protocolVersion=PROTOCOL, capabilities={},
                                    clientInfo=dict(name="ax3l6", version="6.x"))
        if hello["protocolVersion"] != PROTOCOL or "tools" not in hello["capabilities"]:
            raise ValueError("Incompatible reporting service")
        await self._send("notifications/initialized", {})
        cursors = set()
        page = await self._request("tools/list")
        while True:
            for tool in page["tools"]:
                name = tool["name"]
                if (not name or name in self.tools or tool.get("annotations", {}).get("readOnlyHint") is not True
                        or tool["inputSchema"]["type"] != "object"):
                    raise ValueError("Expected distinct read-only Snake Lab tools")
                self.tools[name] = tool
            if "nextCursor" not in page:
                break
            cursor = page["nextCursor"]
            if not isinstance(cursor, str) or not cursor or cursor in cursors:
                raise ValueError("Invalid MCP catalog cursor")
            cursors.add(cursor)
            page = await self._request("tools/list", cursor=cursor)
        if not self.tools:
            raise ValueError("No reporting tools available")

    async def call(self, name: str, arguments: dict) -> dict:
        if name not in self.tools or not isinstance(arguments, dict):
            raise ValueError("Expected a discovered tool and an arguments object")
        result = await self._request("tools/call", name=name, arguments=arguments)
        if "error" not in result and (not isinstance(result.get("content"), list)
                                      or type(result.get("isError", False)) is not bool):
            raise ValueError("Invalid Snake Lab tool result")
        return result


@asynccontextmanager
async def reporting():
    process = await asyncio.create_subprocess_exec(
        *SSH, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=4 * 1024 * 1024)
    try:
        client = SnakeLabMcp(process)
        await client.discover()
        yield client
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), 5)
        except TimeoutError:
            process.kill()
            await process.wait()
    if process.returncode:
        raise ConnectionError("Snake Lab SSH session did not close cleanly")
