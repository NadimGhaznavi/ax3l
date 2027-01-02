"""Private ax3l6 backend. BMOps owns the HTTPS listener and audience."""

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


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
                         "script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_body(self.server.page)

    def send_json(self, data):
        self.send_response(200)
        if self.path == "/":
            self.send_header("Vary", "Accept")
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_body(data)

    def send_body(self, data):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, address, page: bytes):
        if (b"<title>Ax3l 6.x" not in page or b"const records=[{" not in page
                or b"Plotly.react(" not in page or b"/*PLOTLY*/" in page
                or not page.rstrip().endswith(b"</html>")):
            raise ValueError("Incomplete ax3l6 dashboard")
        self.page = page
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
