#!/usr/bin/env python3
"""Small loopback-only backend router; public dashboards share the original port."""
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import re
from urllib.parse import urlsplit

PUBLIC_PORT = int(os.environ.get("PUBLIC_PORT", "20048"))
BACKENDS = {
    "/primary": ("127.0.0.1", int(os.environ.get("PRIMARY_BACKEND_PORT", "20049"))),
    "/sell": ("127.0.0.1", int(os.environ.get("SELLER_BACKEND_PORT", "20050"))),
}
HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-length",
}
ROOT_PATH_RE = re.compile(
    rb'(["\'])/(?!/|primary(?:/|["\'?#])|sell(?:/|["\'?#]))', re.IGNORECASE
)
CSS_ROOT_RE = re.compile(
    rb'(url\(\s*)/(?!/|primary(?:/|[\)\s])|sell(?:/|[\)\s]))', re.IGNORECASE
)


class DashboardGateway(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, _format, *_args):
        # Avoid logging query strings, cookies, or user-supplied content.
        return

    def do_GET(self):
        self._dispatch()

    def do_HEAD(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def do_PUT(self):
        self._dispatch()

    def do_PATCH(self):
        self._dispatch()

    def do_DELETE(self):
        self._dispatch()

    def do_OPTIONS(self):
        self._dispatch()

    def _reply(self, status, body, location=None):
        payload = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        if location:
            self.send_header("Location", location)
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)
        self.close_connection = True

    def _dispatch(self):
        parsed = urlsplit(self.path)
        path = parsed.path or "/"
        if path in ("", "/"):
            self._reply(302, "", "/primary/")
            return

        prefix = next((p for p in BACKENDS if path == p or path.startswith(p + "/")), None)
        if prefix is None:
            self._reply(404, "استخدم /primary/ أو /sell/ للوصول إلى لوحة التحكم.")
            return

        host, port = BACKENDS[prefix]
        upstream_path = path[len(prefix):] or "/"
        if not upstream_path.startswith("/"):
            upstream_path = "/" + upstream_path
        target = upstream_path + (("?" + parsed.query) if parsed.query else "")

        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            self._reply(400, "طول الطلب غير صالح.")
            return
        if length > 8 * 1024 * 1024:
            self._reply(413, "الطلب أكبر من الحد المسموح.")
            return
        body = self.rfile.read(length) if length else None
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            self._reply(501, "الطلبات ذات النقل المجزأ غير مدعومة.")
            return

        headers = {
            key: value for key, value in self.headers.items()
            if key.lower() not in HOP_HEADERS
            and key.lower() not in {"host", "accept-encoding", "x-forwarded-prefix", "x-forwarded-proto", "x-forwarded-host", "x-forwarded-for"}
        }
        public_host = self.headers.get("Host", "localhost")
        client_proto = self.headers.get("X-Forwarded-Proto", "https").split(",", 1)[0].strip().lower()
        if client_proto not in {"http", "https"}:
            client_proto = "https"
        old_forwarded_for = self.headers.get("X-Forwarded-For", "").strip()
        forwarded_for = (old_forwarded_for + "," if old_forwarded_for else "") + self.client_address[0]
        headers.update({
            "Host": public_host,
            "X-Forwarded-Host": public_host,
            "X-Forwarded-Proto": client_proto,
            "X-Forwarded-Prefix": prefix,
            "X-Forwarded-For": forwarded_for,
            "Accept-Encoding": "identity",
            "Connection": "close",
        })

        connection = HTTPConnection(host, port, timeout=60)
        try:
            connection.request(self.command, target, body=body, headers=headers)
            response = connection.getresponse()
            response_body = response.read()
            response_headers = response.getheaders()
            content_type = next((v.lower() for k, v in response_headers if k.lower() == "content-type"), "")
            if response_body and any(t in content_type for t in ("text/html", "text/css", "javascript")):
                response_body = ROOT_PATH_RE.sub(lambda m: m.group(1) + prefix.encode() + b"/", response_body)
                response_body = CSS_ROOT_RE.sub(lambda m: m.group(1) + prefix.encode() + b"/", response_body)

            self.send_response(response.status, response.reason)
            for key, value in response_headers:
                lower = key.lower()
                if lower in HOP_HEADERS or lower == "content-encoding":
                    continue
                if lower == "location" and value.startswith("/") and not value.startswith("//"):
                    if value != prefix and not value.startswith(prefix + "/"):
                        value = prefix + value
                if lower == "content-length":
                    continue
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(response_body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(response_body)
            self.close_connection = True
        except (OSError, TimeoutError, ConnectionError):
            self._reply(502, "لوحة التحكم غير جاهزة مؤقتاً؛ حاول مرة أخرى بعد لحظات.")
        finally:
            connection.close()


class ThreadedServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    server = ThreadedServer(("0.0.0.0", PUBLIC_PORT), DashboardGateway)
    print(f"Dashboard gateway listening on original public port {PUBLIC_PORT}", flush=True)
    server.serve_forever(poll_interval=0.5)
