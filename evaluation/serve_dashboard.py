"""Private ax3l6 backend. BMOps owns the HTTPS listener and audience."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re


MEDIA = "application/vnd.ax3l.metrics+json"
FEED_LIMIT = 512 * 1024
TITLES = {"UC-06-04": "Hamiltonian Sweep", "UC-06-10": "Hamiltonian Shortcuts"}


def natural(value):
    if type(value) is not int or value < 0 or value > 2**53 - 1:
        raise ValueError("Invalid counter")
    return value


def public_feed(path):
    """Allow only plot data and counters through the web boundary."""
    with path.open("rb") as stream:
        raw = stream.read(FEED_LIMIT + 1)
    if len(raw) > FEED_LIMIT:
        raise ValueError("Oversized feed")
    feed = json.loads(raw)
    stamp = datetime.fromisoformat(feed["updated"])
    if stamp.tzinfo is None or stamp.utcoffset().total_seconds() or (stamp - datetime.now(timezone.utc)).total_seconds() > 30:
        raise ValueError("Invalid feed time")
    records = []
    seen = set()
    for item in feed["records"]:
        name = item["id"]
        if not re.fullmatch(r"UC-06-[0-9]+", name) or name in seen:
            raise ValueError("Invalid experiment")
        seen.add(name)
        source = item["usage"]
        usage = {key: natural(source[key]) for key in ("input", "output", "pending", "missing", "assumed_writes")}
        cost = source["estimated_usd"]
        if cost is not None and (type(cost) not in (float, int) or not math.isfinite(cost) or cost < 0):
            raise ValueError("Invalid cost")
        usage["estimated_usd"] = cost
        tokens = item["tokens"]
        if tokens is not None and (natural(tokens) != usage["input"] + usage["output"]
                                   or usage["pending"] or usage["missing"]):
            raise ValueError("Inconsistent accounting")
        runs = []
        for row in item["runs"]:
            run = {k: natural(row[k]) for k in ("seed", "epochs", "high_score", "moves", "peak_episode")}
            scores = [natural(score) for score in row["scores"]]
            if (not scores or len(scores) != run["epochs"] or max(scores) != run["high_score"]
                    or max(scores) > 100000 or scores.index(max(scores)) + 1 != run["peak_episode"]):
                raise ValueError("Inconsistent scores")
            outcomes = {k: natural(row["outcomes"].get(k, 0))
                        for k in ("snake", "wall", "max_moves", "board_filled")}
            if sum(outcomes.values()) != run["epochs"]:
                raise ValueError("Inconsistent game outcomes")
            runs.append(dict(run, outcomes=outcomes, scores=scores))
        outside = item.get("outside_experiment", False)
        if type(outside) is not bool:
            raise ValueError("Invalid experiment status")
        eligible = [r for r in runs if r["epochs"] == 1500 and not outside]
        if len({r["seed"] for r in runs}) != len(runs) or len(eligible) > 3:
            raise ValueError("Invalid seeds")
        kpi = sum(r["high_score"] for r in eligible) / 3 if len(eligible) == 3 else None
        if item["kpi"] != kpi or item["eligible"] != len(eligible):
            raise ValueError("Inconsistent KPI")
        records.append(dict(id=name, label=TITLES.get(name, "Astra experiment"), outside_experiment=outside,
                            usage=usage, tokens=tokens, runs=runs, eligible=len(eligible), kpi=kpi))
    if not records:
        raise ValueError("Empty feed")
    return json.dumps(dict(updated=stamp.isoformat(), records=records), allow_nan=False,
                      separators=(",", ":")).encode()


def accepts_html(header: str) -> bool:
    # Generic probes and wildcard requests get the BMOps identity response.
    for item in header.lower().split(","):
        media, *params = item.strip().split(";")
        if media.strip() != "text/html":
            continue
        for param in params:
            key, _, value = param.partition("=")
            if key.strip() == "q":
                try:
                    return 0 < float(value) <= 1
                except ValueError:
                    return False
        return True
    return False


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "ax3l6"
    sys_version = ""
    timeout = 10

    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        if self.path == "/health":
            self.send_json(b'{"status":"ok","components":{"http":"ok"}}')
            return

        if self.headers.get("Accept") == MEDIA:
            try:
                body = public_feed(self.server.feed)
            except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
                self.send_json(b'{"status":"unavailable"}', 503)
                return
            self.send_json(body, media=MEDIA)
            return
        html = any(accepts_html(value) for value in self.headers.get_all("Accept", []))
        if not html:
            self.send_json(b'{"app":"ax3l6"}')
            return
        unchanged = self.headers.get("If-None-Match") == self.server.etag
        self.send_response(304 if unchanged else 200)
        self.send_header("Vary", "Accept")
        self.send_header("ETag", self.server.etag)
        self.send_header("Cache-Control", "private, no-cache")
        if unchanged:
            self.end_headers()
            return
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_body(self.server.page)

    def send_json(self, data, status=200, media="application/json"):
        self.send_response(status)
        if self.path == "/":
            self.send_header("Vary", "Accept")
        self.send_header("Content-Type", media)
        self.send_header("Cache-Control", "no-store")
        self.send_body(data)

    def send_body(self, data):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, address, page: bytes, feed=Path("/run/ax3l6/dashboard.json")):
        if (b"<title>Ax3l 6.x" not in page or b"const records=[{" not in page
                or b"Plotly.react(" not in page or b"/*PLOTLY*/" in page
                or not page.rstrip().endswith(b"</html>")):
            raise ValueError("Incomplete ax3l6 dashboard")
        self.page = page
        self.feed = feed
        self.etag = '"' + sha256(page).hexdigest() + '"'
        super().__init__(address, DashboardHandler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate the page and bind only a temporary loopback socket")
    args = parser.parse_args()
    address = ("127.0.0.1", 0) if args.check else ("0.0.0.0", 8080)
    with DashboardServer(address, Path(__file__).with_name("index.html").read_bytes()) as server:
        if not args.check:
            server.serve_forever()
