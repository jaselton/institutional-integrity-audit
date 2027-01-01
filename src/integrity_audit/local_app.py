"""A loopback-only front end. Uploaded bytes never become a client-selected path."""
from __future__ import annotations

import json
import secrets
import subprocess
import sys
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .intake import EXTENSIONS, MAX_BYTES


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, kind="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; connect-src 'self'; frame-ancestors 'none'; "
                         "style-src 'unsafe-inline'; script-src 'nonce-" + self.server.token + "'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path != "/":
            return self.reply(404, "{}")
        html = Path(__file__).with_name("intake.html").read_text(encoding="utf-8")
        for marker, ext in [("<!-- REPORT_ACTIONS -->", "html"), ("/* REPORT_CSS */", "css"), ("/* REPORT_JS */", "js")]:
            html = html.replace(marker, Path(__file__).with_name("actions." + ext).read_text(encoding="utf-8"))
        self.reply(200, html.replace("__NONCE__", self.server.token), "text/html")

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host or self.path != "/run"
                or self.headers.get("Origin") != "http://" + self.server.host
                or self.headers.get("X-Audit") != self.server.token):
            return self.reply(403, "{}")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                return self.reply(413, '{"error":"Choose a nonempty file up to 25 MB."}')
            data = self.rfile.read(size)
            ext = self.headers.get("X-Format", "")
            cmd = [sys.executable, "-m", "integrity_audit", "investigate"]
            with tempfile.TemporaryDirectory() as work:
                if ext:
                    if ext not in EXTENSIONS:
                        return self.reply(400, '{"error":"Choose a PDF, CSV, TSV, XLSX or XLSM."}')
                    path = Path(work) / ("upload" + ext)
                    path.write_bytes(data)
                    cmd.extend(["--file", str(path)])
                    if self.headers.get("X-Online") == "yes":
                        cmd.append("--online")
                    if self.headers.get("X-Images") == "yes":
                        cmd.append("--allow-images")
                else:
                    payload = json.loads(data)
                    if payload.get("author"):
                        cmd.append("--author-id=" + payload["author"])
                    if payload.get("grants"):
                        cmd.append("--grants")
                    cmd.extend(["--", payload["query"]])
                result = subprocess.run(cmd, capture_output=True, timeout=600, stdin=subprocess.DEVNULL)
                if result.returncode:
                    return self.reply(400, '{"error":"Check your DOI, published name or document format."}')
                self.reply(200, result.stdout)
        except subprocess.TimeoutExpired:
            self.reply(408, '{"error":"Run exceeded ten minutes. No complete report was produced."}')
        except (ValueError, KeyError, AttributeError, OSError, TypeError):
            self.reply(400, '{"error":"The input could not be processed."}')


def make_server():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.token = secrets.token_urlsafe(32)
    server.host = f"127.0.0.1:{server.server_port}"
    return server


def serve(open_browser=True):
    with make_server() as server:
        url = "http://" + server.host + "/"
        print(f"Open {url} in your browser. Press Ctrl+C to stop.", flush=True)
        if open_browser:
            webbrowser.open(url)
        server.serve_forever()
