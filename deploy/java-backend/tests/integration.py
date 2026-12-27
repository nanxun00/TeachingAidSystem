"""Opt-in local Docker acceptance. No SSH server, sudo, production paths or real secrets."""
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "cd"))
import engine
import image
import protocol
import runner


def docker(*args, **kwargs):
    return subprocess.check_output(["docker", "--host", "unix:///var/run/docker.sock", *args],
                                   **kwargs).decode().strip()


class IsolatedDocker(engine.Docker):
    # The disposable empty-view smoke fixture has no migration history.
    # The real database gate is exercised separately by ci/test-migrations.sh.
    def admit(self, version):
        self.config(version)

    def templates(self):
        return [*super().templates(), "-f", str(self.cd / "test.yaml")]


class ComposeAcceptance(unittest.TestCase):
    def setUp(self):
        os.umask(0o077)
        self.name = "jcd-" + secrets.token_hex(6)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.cd = self.base / "cd"
        self.cd.mkdir()
        for name in ("incoming", "logs", "backups", "releases", "consumed"):
            (self.cd / name).mkdir()
        (self.cd / "authorization.json").write_bytes(protocol.canonical({"enabled": True}))
        (self.cd / "authorization.json").chmod(0o600)
        for name in protocol.CODE:
            shutil.copy(BASE / "cd" / name, self.cd / name)
        for name in ("compose.yaml", "release-compose.yaml"):
            shutil.copy(BASE / "compose.yaml", self.cd / name)
        self.key = self.base / "testkey"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key], check=True)
        (self.cd / "allowed_signers").write_text(
            f'{protocol.IDENTITY} namespaces="{protocol.NAMESPACE}" ' + self.key.with_suffix(".pub").read_text())
        self.engine = IsolatedDocker(self.cd, self.name, self.name + "-backend")
        self.tags = []
        self.addCleanup(self.remove_tags)
        self.addCleanup(self.remove_services)
        self.redis_network = self.name + "-redis"
        docker("network", "create", "--internal", self.name)
        docker("network", "create", "--internal", self.redis_network)
        (self.cd / "test.yaml").write_text(f"""services:
  backend:
    container_name: {self.name}-backend
    volumes:
      - files:/app/data/file
      - logs:/app/logs
networks:
  ai:
    name: {self.name}
  redis:
    name: {self.redis_network}
volumes:
  files:
  logs:
""")
        values = dict(line.split("=", 1) for line in (BASE / "java.env.example").read_text().splitlines()
                      if line and not line.startswith("#"))
        values.update(DB_HOST="mysql", DB_NAME="fixture", DB_USER="fixture", REDIS_HOST="teaching-aid-redis",
                      JAVA_DEPLOY_MODE="http-demo", APPLICATION_URL="http://ui.invalid:5005",
                      AI_PYTHON_URL="http://teaching-aid-python:8000")
        values = {k: v or secrets.token_hex(32) for k, v in values.items()}
        (self.base / "java.env").write_text("".join(f"{k}={v}\n" for k, v in values.items()))
        self.addCleanup(self.engine.compose, {"image_digest": "sha256:" + "0"*64}, "down", "-v")

        def service(alias, *args, network=self.name, **env):
            docker("run", "--pull=never", "-d", "--name", self.name + "-" + alias,
                   "--label", "jcd-test=" + self.name, "--network", network, "--network-alias", alias,
                   *(v for key in env for v in ("-e", key)), *args, env={**os.environ, **env})
        tls = self.base / "tls"
        subprocess.run(["bash", BASE / "ci/mysql-tls.sh", BASE_IMAGE, tls], check=True)
        shutil.copy(tls / "trusted.p12", self.base / "mysql-trust.p12")
        (self.base / "mysql-trust.p12").chmod(0o644)
        # The isolated fixture belongs to the test runner, not production root.
        self.enterContext(patch.object(engine, "_check_trust_store",
                                       partial(engine._check_trust_store, owner=os.geteuid())))
        service("mysql", "--tmpfs", "/var/lib/mysql",
                "-v", f"{tls}/trusted.pem:/tls/ca.pem:ro",
                "-v", f"{tls}/server.pem:/tls/server.pem:ro",
                "-v", f"{tls}/server.key:/tls/server.key:ro",
                "mysql:8.0.46", "--ssl-ca=/tls/ca.pem", "--ssl-cert=/tls/server.pem",
                "--ssl-key=/tls/server.key", "--require-secure-transport=ON", MYSQL_DATABASE="fixture",
                MYSQL_USER="fixture", MYSQL_PASSWORD=values["DB_PWD"], MYSQL_ROOT_PASSWORD=secrets.token_hex(32))
        service("teaching-aid-redis", "redis:7-alpine", "sh", "-ec", 'exec redis-server --requirepass "$PASS" --save ""',
                network=self.redis_network, PASS=values["REDIS_PWD"])
        service("teaching-aid-python", "python:3.12-slim", "sh", "-ec",
                "cd /tmp; echo fixture >health; exec python -m http.server 8000")
        for i in range(60):
            if docker("exec", self.name + "-mysql", "sh", "-c",
                      'MYSQL_PWD=$MYSQL_PASSWORD mysql -h127.0.0.1 -ufixture fixture -e "SELECT 1" '
                      '2>/dev/null || true'):
                break
            time.sleep(1)
        docker("exec", "-i", self.name + "-mysql", "sh", "-c",
               'MYSQL_PWD=$MYSQL_PASSWORD mysql -ufixture fixture', input=(BASE / "ci/empty-views.sql").read_bytes())
        for alias in ("mysql", "teaching-aid-redis"):
            self.assertFalse(docker("port", self.name + "-" + alias))

    def remove_tags(self):
        for name in self.tags:
            docker("image", "rm", name)

    def remove_services(self):
        ids = docker("ps", "-aq", "--filter", "label=jcd-test=" + self.name).split()
        if ids:
            docker("rm", "-fv", *ids)
        docker("network", "rm", self.name, self.redis_network)
        for kind in ("network", "volume", "container"):
            self.assertFalse(docker(kind, "ls", "-q", "--filter", "label=com.docker.compose.project=" + self.name))

    def release(self, case, previous=None):
        sha = secrets.token_hex(20)
        serial = ("healthy", "invalid-start", "unhealthy", "tampered").index(case) + 1
        task = f"gha-{serial}-1"
        tmp = self.base / task
        tmp.mkdir()
        tag = self.name + ":" + sha
        build = f"""FROM {self.name}:base
LABEL org.opencontainers.image.source={protocol.SOURCE} org.opencontainers.image.revision={sha} org.opencontainers.image.version={sha} org.opencontainers.image.title=teaching-aid-java
"""
        if case == "unhealthy":
            # A running container with no HTTP listener must fail the real, unchanged healthcheck.
            build += 'ENTRYPOINT ["/bin/bash","-c","exec sleep 360"]\n'
        elif case == "invalid-start":
            build += 'ENTRYPOINT ["/bin/bash","/app/entrypoint.sh","invalid-test-argument"]\n'
        docker("build", "--provenance=false", "-t", tag, "-", input=build.encode(), stderr=subprocess.DEVNULL)
        self.tags.append(tag)
        docker("save", "-o", str(tmp / "save.tar"), tag)
        with tarfile.open(tmp / "save.tar") as archive:
            digest = json.load(archive.extractfile("index.json"))["manifests"][0]["digest"]
            def fetch(d):
                return archive.extractfile("blobs/sha256/" + d[7:])
            created = image.pack(tmp / "image.pack", fetch(digest).read(), digest, sha, fetch)
        if case == "healthy":
            (self.cd / "bootstrap.sha").write_text(sha + " " + digest)
        (tmp / "allowed-versions").write_text(sha + "\n" + (previous or ""))
        runner.write_manifest(tmp, sha, task, digest, created)
        runner.sign(tmp, self.key.read_text())
        if case == "tampered":
            # Keep the original signature, change the signed payload after packing.
            with (tmp / "allowed-versions").open("a") as versions:
                versions.write(secrets.token_hex(20) + "\n")
        with tempfile.TemporaryFile() as wire:
            protocol.send(tmp, wire)
            wire.seek(0)
            try:
                protocol.receive("submit " + sha + " " + task, wire, self.cd,
                                 lambda cd, s, t, packet: engine.deploy(cd, self.engine, s, t, packet))
            finally:
                target = protocol.IMAGE + ":" + sha
                if docker("images", "-q", target):
                    self.tags.append(target)
        return sha

    def test_real_compose_deploy_and_rollback(self):
        # Validate the unmodified production template without creating its resources.
        engine.Docker(self.cd).config({"image_digest": "sha256:" + "0"*64})
        ai = self.name + "-teaching-aid-python"
        redis = self.name + "-teaching-aid-redis"
        started = docker("inspect", "-f", "{{.Id}} {{.State.StartedAt}}", ai, redis)
        self.assertIn("NOAUTH", docker("exec", redis, "redis-cli", "ping"))
        self.assertEqual(docker("exec", redis, "sh", "-ec", 'REDISCLI_AUTH=$PASS redis-cli ping'), "PONG")

        def check_networks():
            def networks(container):
                return set(json.loads(docker("inspect", "-f", "{{json .NetworkSettings.Networks}}", container)))
            self.assertEqual(networks(self.engine.container),
                             {self.name + "_default", self.name, self.redis_network})
            self.assertEqual(networks(redis), {self.redis_network})
            self.assertEqual(networks(ai), {self.name})
            self.assertTrue(docker("exec", self.engine.container, "getent", "hosts", "teaching-aid-redis"))

        docker("image", "tag", BASE_IMAGE, self.name + ":base")
        self.tags.append(self.name + ":base")
        sha = self.release("healthy")
        check_networks()
        before = engine.record(self.cd / "image.env")
        self.assertEqual(before["commit_sha"], sha)
        self.assertTrue((self.cd / "consumed" / "gha-1-1").is_file())
        # A completed task stays consumed and must never be imported or started twice.
        replay = io.BytesIO()
        protocol.send(self.base / "gha-1-1", replay)
        replay.seek(0)
        with self.assertRaisesRegex(ValueError, "replayed"):
            protocol.receive("submit " + sha + " gha-1-1", replay, self.cd,
                             lambda cd, s, t, packet: engine.deploy(cd, self.engine, s, t, packet))
        self.assertEqual(engine.record(self.cd / "image.env"), before)
        self.assertEqual(docker("port", self.engine.container, "8080/tcp"), "127.0.0.1:18001")
        self.assertEqual(docker("exec", self.engine.container, "id", "-u"), "10001")
        self.assertEqual(docker("exec", self.engine.container, "curl", "-fsS", "--max-time", "5",
                                "http://teaching-aid-python:8000/health"), "fixture")
        self.assertEqual(docker("exec", self.engine.container, "curl", "-fsS", "--max-time", "5",
                                "http://127.0.0.1:8080/actuator/health/readiness"), '{"status":"UP"}')
        print("PASS 127.0.0.1:18001->8080, uid 10001 and isolated Python DNS:8000", flush=True)
        live_id = docker("inspect", "-f", "{{.Id}}", self.engine.container)
        with self.assertRaisesRegex(ValueError, "payload mismatch"):
            self.release("tampered", sha)
        self.assertEqual(docker("inspect", "-f", "{{.Id}}", self.engine.container), live_id)
        self.assertEqual(engine.record(self.cd / "image.env"), before)
        print("PASS tampered payload rejected before switching containers", flush=True)
        for serial, case in enumerate(("invalid-start", "unhealthy"), 2):
            with self.subTest(case=case):
                with self.assertRaises((ValueError, subprocess.CalledProcessError, TimeoutError)) as error:
                    self.release(case, sha)
                if case == "unhealthy":
                    self.assertIn("container unhealthy", str(error.exception))
                task = f"gha-{serial}-1"
                self.assertEqual(json.loads((self.cd / ("logs/" + task + ".json")).read_text())["result"], "rolled_back")
                self.assertEqual(engine.record(self.cd / "image.env"), before)
                self.assertTrue((self.cd / "consumed" / task).is_file())
                self.assertFalse((self.cd / "pending.json").exists())
                self.engine.healthy(before)
                print(f"PASS {case}: rolled back to {before['image_digest']}", flush=True)
        check_networks()
        self.assertEqual(docker("inspect", "-f", "{{.Id}} {{.State.StartedAt}}", ai, redis), started)
        self.assertEqual(docker("exec", self.engine.container, "curl", "-fsS", "--max-time", "5",
                                "http://teaching-aid-python:8000/health"), "fixture")
        print("PASS authenticated Redis on dedicated network, Redis and Python unchanged across rollback", flush=True)
        self.assertFalse((self.cd / "pending.json").exists())
        print("PASS failed candidate restored prior digest, liveness and readiness", flush=True)


if __name__ == "__main__":
    BASE_IMAGE = sys.argv.pop(1)
    unittest.main()
