#!/usr/bin/env python3
"""Local bridge: official gemini-api CLI -> Gemini API via Muse's secure
credential flow (custom.gemini).

The CLI is pointed at this proxy with --server-url http://127.0.0.1:8799
and a dummy --api-key. The proxy rebuilds each request against
https://generativelanguage.googleapis.com, drops the dummy credential
headers, applies a per-request surrogate through dynamic_credentials
(the same mechanism as custom.gemini's helper), and streams the response
back. The real API key never appears in this process, the CLI, or any
file: Muse swaps the surrogate for the real key at egress, only for
the registered host.
"""
import sys
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request

BASE = "https://generativelanguage.googleapis.com"
HOSTS = ["generativelanguage.googleapis.com"]
DROP_HEADERS = {"x-goog-api-key", "authorization", "host", "content-length",
                "transfer-encoding", "accept-encoding"}
PORT = 8799


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _read_body(self):
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            chunks = []
            while True:
                size_line = self.rfile.readline(65536).strip()
                if not size_line:
                    continue
                size = int(size_line.split(b";")[0], 16)
                if size == 0:
                    while True:
                        trailer = self.rfile.readline(65536)
                        if trailer in (b"\r\n", b"\n", b""):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else None

    def _forward(self, method):
        body = self._read_body()
        request = urllib.request.Request(BASE + self.path, data=body, method=method)
        for key, value in self.headers.items():
            if key.lower() not in DROP_HEADERS:
                request.add_header(key, value)
        add_surrogate_to_request(request, "custom.gemini", allowed_hosts=HOSTS)
        opener = urllib.request.build_opener(NoRedirect())
        try:
            response = opener.open(request, timeout=300)
            status = response.status
            resp_headers = response.headers
        except urllib.error.HTTPError as err:
            response = err
            status = err.code
            resp_headers = err.headers
        self.send_response(status)
        ctype = resp_headers.get("Content-Type")
        if ctype:
            self.send_header("Content-Type", ctype)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        while True:
            chunk = response.read(8192)
            if not chunk:
                break
            self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n")
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()

    def do_GET(self):
        self._forward("GET")

    def do_POST(self):
        self._forward("POST")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"gemini bridge listening on 127.0.0.1:{PORT}", flush=True)
    server.serve_forever()
