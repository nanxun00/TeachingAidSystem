"""Synthetic Java API responses for the Vue gateway smoke test."""

import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class BackendFixture(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type, **headers):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def respond_json(self, status, value):
        self.respond(status, json.dumps(value).encode(), "application/json",
                     **{"Cache-Control": "public, max-age=60"})

    def echo(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.respond_json(200, {
            "method": self.command,
            "target": self.path,
            "authorization": self.headers.get("Authorization"),
            "contentType": self.headers.get("Content-Type"),
            "host": self.headers.get("Host"),
            "forwardedProto": self.headers.get("X-Forwarded-Proto"),
            "forwardedFor": self.headers.get("X-Forwarded-For"),
            "body": base64.b64encode(body).decode(),
        })

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, b"ok\n", "text/plain")
        elif path in ("/", "/edu/profile", "/api/probe"):
            self.echo()
        elif path == "/v3/api-docs":
            self.respond_json(200, {
                "openapi": "3.1.0",
                "info": {"title": "Vue smoke backend fixture", "version": "1"},
                "paths": {},
            })
        elif path == "/file/download":
            self.respond(200, b"fixture\x00\xff", "application/octet-stream",
                         **{"Content-Disposition": 'attachment; filename="fixture.bin"'})
        elif path == "/backend-error":
            self.respond_json(500, {"error": "synthetic upstream failure"})
        else:
            self.respond_json(404, {"error": "missing fixture route"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path in ("/", "/auth/login", "/edu/auth/login", "/edu/student/auth/login", "/file/upload"):
            self.echo()
        else:
            self.respond_json(404, {"error": "missing fixture route"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), BackendFixture).serve_forever()
