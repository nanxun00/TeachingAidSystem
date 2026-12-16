#!/usr/bin/env python3
"""Run the candidate Vue image and a synthetic API on a disposable Compose network."""

import argparse
import base64
import http.client
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
from html.parser import HTMLParser
import unittest
from uuid import uuid4

HERE = Path(__file__).resolve().parent


def docker(*args, env=None, capture=False, timeout=60):
    return subprocess.run(
        ("docker", *args), env=env, text=True, check=True,
        stdout=subprocess.PIPE if capture else None, timeout=timeout,
    ).stdout


class Stack:
    def __init__(self, image):
        self.image_id = docker("image", "inspect", image, "--format", "{{.Id}}", capture=True).strip()
        self.project = f"vue-smoke-{uuid4().hex[:12]}"
        self.env = {**os.environ, "VUE_SMOKE_IMAGE": image}

    def compose(self, *args, **kwargs):
        return docker(
            "compose", "--env-file", "/dev/null", "-f", str(HERE / "compose.yaml"),
            "--project-name", self.project, *args, env=self.env, **kwargs,
        )

    def address(self, service):
        binding = self.compose("port", service, "8080", capture=True).strip()
        host, port = binding.rsplit(":", 1)
        if host != "127.0.0.1":
            raise RuntimeError(f"{service} must bind only to 127.0.0.1, got {binding}")
        return host, int(port)


def request(address, path, method="GET", body=None, headers=None):
    conn = http.client.HTTPConnection(*address, timeout=8)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, response.headers, response.read()
    finally:
        conn.close()


class EntryAssets(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.assets = []
        self.feed(html.decode())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("type") == "module":
            self.assets.append((attrs["src"], "javascript"))
        elif tag == "link" and attrs.get("rel") == "stylesheet":
            self.assets.append((attrs["href"], "text/css"))


class SmokeCase(unittest.TestCase):
    stack = None
    frontend = None
    gateway = None

    def expect(self, address, path, status, cache=None, **kwargs):
        actual, headers, body = request(address, path, **kwargs)
        self.assertEqual(actual, status, path)
        if cache is not None:
            self.assertIn(cache, headers.get("Cache-Control", ""), path)
        return headers, body

    def test_01_running_image(self):
        container_id = self.stack.compose("ps", "-q", "frontend", capture=True).strip()
        state = json.loads(docker("inspect", container_id, capture=True))[0]
        self.assertEqual(state["Image"], self.stack.image_id)
        self.assertEqual(state["State"]["Health"]["Status"], "healthy")
        self.assertEqual(state["Config"]["User"], "101:101")
        self.assertTrue(state["HostConfig"]["ReadonlyRootfs"])
        for address in (self.frontend, self.gateway):
            _, body = self.expect(address, "/healthz", 200, "no-store")
            self.assertEqual(body, b"ok\n")

    def test_02_spa_paths(self):
        _, entry = self.expect(self.frontend, "/", 200, "no-cache")
        self.assertIn(b'id="app"', entry)
        for path in ("/", "/admin/login", "/teacher/login", "/student/index", "/student/test-take", "/apiary"):
            with self.subTest(path=path):
                _, body = self.expect(self.gateway, path, 200, "no-cache")
                self.assertEqual(body, entry)

    def test_03_assets_and_cache(self):
        _, entry = self.expect(self.gateway, "/index.html", 200, "no-cache")
        entries = EntryAssets(entry).assets
        self.assertEqual({content_type for _, content_type in entries}, {"text/css", "javascript"})
        for path, content_type in entries:
            self.assertTrue(path.startswith("/static/"), path)
            headers, body = self.expect(self.gateway, path, 200, "immutable")
            self.assertIn(content_type, headers.get("Content-Type", ""))
            self.assertTrue(body, path)
        for path in ("/favicon.ico", "/static/css/loading.css"):
            _, body = self.expect(self.gateway, path, 200, "no-cache")
            self.assertTrue(body, path)
        for path in ("/static/js/missing-abcde123.js", "/static/css/missing.css", "/missing.svg", "/.env"):
            headers, _ = self.expect(self.gateway, path, 404)
            self.assertNotIn("immutable", headers.get("Cache-Control", ""))

    def test_04_api_routing(self):
        for path in ("/api", "/api/", "/api/edu/profile"):
            headers, _ = self.expect(self.frontend, path, 503, "no-store")
            self.assertEqual(headers.get_content_type(), "application/json")
        headers, _ = self.expect(self.gateway, "/api?q=a%2Fb", 308, "no-store", method="POST", body=b"{}")
        self.assertEqual(headers["Location"], "/api/?q=a%2Fb")
        for path, target in (
            ("/api/?q=a%2Fb", "/?q=a%2Fb"),
            ("/api/edu/profile?q=a%2Fb&k=two+words", "/edu/profile?q=a%2Fb&k=two+words"),
            ("/api/api/probe", "/api/probe"),
        ):
            _, body = self.expect(self.gateway, path, 200, "no-store")
            echo = json.loads(body)
            self.assertEqual(echo["target"], target)
            self.assertEqual(echo["method"], "GET")

    def test_05_login_requests(self):
        for path in ("/auth/login", "/edu/auth/login", "/edu/student/auth/login"):
            with self.subTest(path=path):
                sent = b'{"clientId":"vue-smoke-fixture"}'
                _, body = self.expect(
                    self.gateway, f"/api{path}?source=smoke", 200, "no-store", method="POST", body=sent,
                    headers={"Content-Type": "application/json", "Authorization": "Bearer fixture-token",
                             "X-Forwarded-For": "203.0.113.12", "X-Forwarded-Proto": "https"},
                )
                echo = json.loads(body)
                self.assertEqual(echo["target"], f"{path}?source=smoke")
                self.assertEqual(echo["method"], "POST")
                self.assertEqual(echo["authorization"], "Bearer fixture-token")
                self.assertEqual(echo["contentType"], "application/json")
                self.assertEqual(base64.b64decode(echo["body"]), sent)
                self.assertEqual(echo["host"], f"{self.gateway[0]}:{self.gateway[1]}")
                self.assertEqual(echo["forwardedProto"], "http")
                ipaddress.ip_address(echo["forwardedFor"])
                self.assertNotEqual(echo["forwardedFor"], "203.0.113.12")

    def test_06_upload_and_download(self):
        sent = (b'--vue-smoke\r\nContent-Disposition: form-data; name="file"; filename="fixture.bin"\r\n'
                b'Content-Type: application/octet-stream\r\n\r\nfixture\x00\xff\r\n--vue-smoke--\r\n')
        content_type = "multipart/form-data; boundary=vue-smoke"
        _, body = self.expect(self.gateway, "/api/file/upload", 200, "no-store",
                              method="POST", body=sent, headers={"Content-Type": content_type})
        echo = json.loads(body)
        self.assertEqual(echo["method"], "POST")
        self.assertEqual(echo["target"], "/file/upload")
        self.assertEqual(echo["contentType"], content_type)
        self.assertEqual(base64.b64decode(echo["body"]), sent)

        headers, body = self.expect(self.gateway, "/api/file/download", 200, "no-store")
        self.assertEqual(headers.get_content_type(), "application/octet-stream")
        self.assertEqual(headers["Content-Disposition"], 'attachment; filename="fixture.bin"')
        self.assertEqual(body, b"fixture\x00\xff")

    def test_07_openapi_and_backend_errors(self):
        headers, body = self.expect(self.gateway, "/api/v3/api-docs", 200, "no-store")
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertEqual(json.loads(body)["info"]["title"], "Vue smoke backend fixture")
        for path, status, error in (
            ("/api/absent", 404, "missing fixture route"),
            ("/api/backend-error", 500, "synthetic upstream failure"),
        ):
            headers, body = self.expect(self.gateway, path, status, "no-store")
            self.assertEqual(headers.get_content_type(), "application/json")
            self.assertEqual(json.loads(body)["error"], error)


class OutageCase(unittest.TestCase):
    gateway = None

    def test_static_site_stays_available(self):
        status, headers, _ = request(self.gateway, "/api/edu/profile")
        self.assertIn(status, (502, 504))
        self.assertEqual(headers["Cache-Control"], "no-store")
        status, _, body = request(self.gateway, "/healthz")
        self.assertEqual((status, body), (200, b"ok\n"))
        status, _, body = request(self.gateway, "/student/test-take")
        self.assertEqual(status, 200)
        self.assertIn(b'id="app"', body)


def run_suite(case, **settings):
    for key, value in settings.items():
        setattr(case, key, value)
    return unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(case))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="teaching-aid-vue:local", help="Local image under test")
    args = parser.parse_args()
    try:
        stack = Stack(args.image)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Cannot inspect candidate image {args.image}: {error}", file=sys.stderr)
        return 1
    print(f"Testing {args.image} ({stack.image_id}) in {stack.project}", flush=True)
    passed = False
    try:
        stack.compose("up", "--detach", "--wait", "--wait-timeout", "75", timeout=480)
        frontend, gateway = stack.address("frontend"), stack.address("gateway")
        result = run_suite(SmokeCase, stack=stack, frontend=frontend, gateway=gateway)
        if result.wasSuccessful():
            stack.compose("stop", "--timeout", "2", "backend")
            passed = run_suite(OutageCase, gateway=gateway).wasSuccessful()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Vue smoke test failed: {error}", file=sys.stderr)
    finally:
        if not passed:
            try:
                stack.compose("logs", "--no-color", "--tail", "100")
            except (OSError, subprocess.SubprocessError) as error:
                print(f"Cannot collect logs: {error}", file=sys.stderr)
        try:
            stack.compose("down", "--timeout", "2")
        except (OSError, subprocess.SubprocessError) as error:
            print(f"Cannot remove test project {stack.project}: {error}", file=sys.stderr)
            passed = False
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
