"""Project-authenticated OpenAI Agents API. No subscription or automatic retries."""

from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlencode

KEY = Path.home() / ".config/bmcredentials/ax3l6/openai/value"
STORES = Path.home() / ".config/ax3l6/stores"
KINDS = ("history", "memory")


def identifier(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", value):
        raise ValueError("Invalid Agents resource ID")
    return value


def project_key(path: Path) -> str:
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
            or info.st_mode & 0o077 or path.resolve() != path or path.parent.stat().st_mode & 0o077):
        raise PermissionError("Expected a private Ax3l project key")
    key = path.read_bytes().strip()
    if not re.fullmatch(rb"sk-(?:proj|svcacct)-[A-Za-z0-9_-]{20,}", key):
        raise ValueError("Expected a project or service account key")
    return key.decode("ascii")


def encode(body: dict) -> bytes:
    return json.dumps(body, ensure_ascii=False, allow_nan=False).encode()


class Agents:
    def __init__(self, path: Path = KEY):
        self.key = project_key(path)

    def request(self, path: str, data: bytes | None = None) -> dict:
        headers = {"Authorization": "Bearer " + self.key, "Content-Type": "application/json",
                   "OpenAI-Beta": "agents=v1"}
        connection = HTTPSConnection("api.openai.com", timeout=120)
        try:
            connection.request("GET" if data is None else "POST", "/v1/" + path, data, headers)
            with connection.getresponse() as reply:
                if not 200 <= reply.status < 300:
                    # Never print provider messages which can contain prompt or credential data.
                    details = {}
                    if reply.headers.get_content_type() == "application/json":
                        error = json.loads(reply.read()).get("error")
                        if isinstance(error, dict):
                            details = {k: v for k, v in error.items() if k in ("code", "type", "param")
                                       and isinstance(v, str) and re.fullmatch(r"[\w.\[\]-]{1,100}", v)}
                    raise ConnectionError(f"Agents HTTP {reply.status} {details}")
                if reply.status == 202 and path.endswith("/events"):
                    return {}
                result = json.loads(reply.read())
                if not isinstance(result, dict):
                    raise ValueError("Expected an Agents API object")
                return result
        finally:
            connection.close()

    def check(self, model: str):
        if self.request("models/" + identifier(model))["id"] != model:
            raise ValueError("The project did not confirm the requested model")
        if not isinstance(self.request("agents/sessions?limit=1")["data"], list):
            raise ValueError("Expected an Agents session list")

    def stores(self, directory: Path = STORES, *, prepare: bool = False) -> list[dict]:
        """One pair per project. Leave a visible reservation after uncertain creation."""
        if prepare:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        tools = []
        for kind in KINDS:
            path = directory / kind
            if prepare and not path.exists():
                with path.open("x") as stream:
                    store = self.request(f"agents/{kind}_stores", b"{}")
                    stream.write(identifier(store["id"]))
            ident = identifier(path.read_text())
            if prepare and self.request(f"agents/{kind}_stores/{ident}")["id"] != ident:
                raise ValueError("Unconfirmed project store")
            tools.append(dict(type=kind, store_id=ident))
        return tools

    def start(self, data: bytes) -> dict:
        return self.request("agents/sessions", data)

    def session(self, ident: str) -> dict:
        return self.request("agents/sessions/" + identifier(ident))

    def turn_usage(self, session: str, turn: str) -> dict | None:
        item = self.request(f"agents/sessions/{identifier(session)}/turns/{identifier(turn)}")
        if item["session_id"] != session or item["id"] != turn:
            raise ValueError("Unexpected agent turn")
        # A delegated turn cannot account for the entire session.
        return None if item.get("subagent_id") else item.get("usage")

    def submit(self, ident: str, events: list[dict]):
        self.request(f"agents/sessions/{identifier(ident)}/events", encode(dict(events=events)))

    def items(self, ident: str):
        base = f"agents/sessions/{identifier(ident)}/items?order=asc&limit=100"
        path, seen = base, set()
        while True:
            page = self.request(path)
            yield from page["data"]
            if page["has_more"] is False:
                return
            cursor = identifier(page["last_id"])
            if cursor in seen or page["has_more"] is not True:
                raise ValueError("Invalid session item cursor")
            seen.add(cursor)
            path = base + "&" + urlencode(dict(after=cursor))
