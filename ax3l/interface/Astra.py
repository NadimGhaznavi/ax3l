"""Native Responses turns using the workstation's private ax3l6/dev bridge."""

from contextlib import contextmanager
from datetime import datetime, timezone
from http.client import HTTPException, HTTPSConnection
import json
from pathlib import Path
import sys
from time import monotonic


def completed(stream, metrics, started, remaining, measure):
    """Consume only the completed output, never run tools from streaming deltas."""
    while remaining > 0:
        line = stream.readline(remaining + 1)
        if not line or line.strip() == b"data: [DONE]":
            break
        remaining -= len(line)
        if remaining < 0 or monotonic() - started > metrics.timeout_seconds:
            raise TimeoutError("Astra stream limit")
        if not line.startswith(b"data:"):
            continue
        event = json.loads(line[5:])
        kind = event["type"]
        if kind == "response.output_text.delta" and metrics.first_text_ms is None:
            metrics.first_text_ms = round((monotonic() - started) * 1000)
        if kind == "error":
            raise ValueError("Astra provider error")
        if kind in ("response.failed", "response.incomplete", "response.completed"):
            response = event["response"]
            measure(response, metrics)
            if kind != "response.completed" or response["status"] != "completed" or not response["output"]:
                raise ValueError("Incomplete Astra response")
            return response["output"]
    raise ValueError("Missing completed Astra response")


def request(host, token, body, metrics, started, limit, measure):
    connection = HTTPSConnection(host, timeout=metrics.timeout_seconds)
    try:
        connection.request("POST", "/v1/responses", body, {
            "Authorization": "Bearer " + token, "Content-Type": "application/json",
            "Accept": "text/event-stream"})
        with connection.getresponse() as stream:
            if stream.status != 200:
                raise ConnectionError(f"Astra returned HTTP {stream.status}")
            return completed(stream, metrics, started, limit, measure)
    finally:
        connection.close()


class Astra:
    """One authenticated usage receipt per request, including tool-only turns."""

    def __init__(self):
        # Use the registration, scope guard and accounting adapter installed for
        # this client. Neither the model nor Snake Lab selects an endpoint.
        root = Path.home() / ".local/share/ax3l6"
        if not (root / "ask.py").is_file():
            raise RuntimeError("The workstation ax3l6/dev bridge is not installed")
        sys.path.insert(0, str(root))
        import ask
        from ai.constants.DInference import DInference
        from ai.interface.Astra import measure
        from ai.interface.codex import CodexMetrics

        self.client = ask
        self.settings = DInference
        self.measure = measure
        self.metrics = CodexMetrics
        ask.usage()
        self.journal = ask.Accounting(ask.config)

    def turn(self, history, tools, receipt):
        cfg = self.settings
        body = json.dumps(dict(model=cfg.MODEL, input=history, tools=tools, stream=True,
                               store=False), ensure_ascii=False, allow_nan=False)
        data = body.encode()
        token = self.client.access_token()
        with self.metered(data, receipt) as (metrics, started):
            output = request(cfg.HOST, token, data, metrics, started, cfg.MAX_STREAM, self.measure)
            metrics.response_bytes = len(json.dumps(output, ensure_ascii=False, allow_nan=False).encode())
            return output

    @contextmanager
    def metered(self, data, receipt, *, effort=None):
        """One accounting transaction per Responses request or managed session."""
        cfg = self.settings
        metrics = self.metrics(timestamp_utc=datetime.now(timezone.utc).isoformat(),
                               model=cfg.MODEL, effort=effort, verbosity=None, context_window=None,
                               timeout_seconds=cfg.PROVIDER_TIMEOUT, structured=False,
                               prompt_chars=len(data.decode()), prompt_bytes=len(data))
        self.journal.begin(metrics)
        started = monotonic()
        try:
            receipt("begin", {"transaction_id": metrics.transaction_id})
            yield metrics, started
            metrics.success = True
        except (OSError, HTTPException, ValueError, TypeError, KeyError, RuntimeError) as error:
            metrics.error_type = type(error).__name__
            raise
        finally:
            metrics.finish(started)
            if metrics.success or metrics.error_type:
                self.journal.finish(metrics)
                row, = self.client.usage(metrics.transaction_id)
                receipt("usage", row)
                if (row["status"] != ("succeeded" if metrics.success else "failed")
                        or any(row[key] != getattr(metrics, key) for key in (
                            "model", "provider_id", "input_tokens", "output_tokens", "total_tokens"))
                        or (metrics.success and (metrics.input_tokens is None or metrics.output_tokens is None))):
                    raise RuntimeError("Unconfirmed Astra usage. Check the transaction before continuing.")
