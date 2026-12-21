"""Opt-in acceptance with real Docker Compose, index probes and temporary signatures."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
from threading import Thread
from urllib.parse import urlsplit
from uuid import uuid4
import unittest
from unittest.mock import patch

from test_cd import BASE, Package, engine, protocol, runner, SHA, OLD, CONFIG


def docker(*args, data=None, check=True):
    return subprocess.run(["docker", *args], input=data, text=True, check=check,
                          capture_output=True, timeout=180).stdout.strip()


class FastTestDocker(engine.Docker):
    def healthy(self, version, seconds=15):
        return super().healthy(version, seconds)


class DinD(FastTestDocker):
    """Run only the target side inside a disposable offline Docker 29.1.3 daemon."""
    def connect(self, node):
        info, = json.loads(docker("container", "inspect", node))
        if (info["Config"]["Image"] != "docker:29.1.3-dind"
                or info["HostConfig"]["NetworkMode"] != "none"
                or any(m["Type"] == "bind" for m in info["Mounts"])):
            raise ValueError("need isolated DinD")
        self.node = info["Id"]
        docker("exec", self.node, "mkdir", "-p", str(self.cd))
        self.copy(self.cd / "compose.yaml")
        print("Target:", self.run("info", "--format", "{{.ServerVersion}} {{.Driver}}"),
              self.run("compose", "version"), flush=True)

    def copy(self, path):
        with path.open("rb") as source:
            subprocess.run(["docker", "exec", "-i", self.node, "tee", str(path)], stdin=source,
                           stdout=subprocess.DEVNULL, timeout=90, check=True)

    def run(self, *args, reference="", timeout=20):
        return subprocess.check_output(
            ["docker", "exec", "-e", "VUE_IMAGE_REF=" + reference, self.node, "docker", *args],
            text=True, timeout=timeout).strip()

    def load(self, archive, version):
        docker("exec", self.node, "mkdir", "-p", str(archive.parent))
        self.copy(archive)
        identity = super().load(archive, version)
        if self.run("info", "--format", "{{.Driver}}") == "overlay2":
            if identity != version["config_digest"]:
                raise AssertionError("wrong classic image ID")
        return identity


class DockerAcceptance(unittest.TestCase):
    def setUp(self):
        self.package = Package()
        self.addCleanup(self.package.doCleanups)
        self.package.setUp()
        self.cd = self.package.cd
        self.project = "vuecd-" + uuid4().hex[:12]
        self.container = self.project + "-frontend"
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            self.port = reservation.getsockname()[1]
        template = (BASE / "compose.yaml").read_text()
        template = template.replace("name: teaching-aid-vue\n", f"name: {self.project}\n")
        template = template.replace("container_name: teaching-aid-vue-frontend", f"container_name: {self.container}")
        template = template.replace("127.0.0.1:18002:8080", f"127.0.0.1:{self.port}:8080")
        for name in ("compose.yaml", "release-compose.yaml"):
            (self.cd / name).write_text(template)
        internal = urlsplit(f"http://127.0.0.1:{self.port}")

        class GatewayProbe(BaseHTTPRequestHandler):
            def do_GET(self):
                try:
                    content = engine.get(internal, self.path)
                except (OSError, ValueError):
                    self.send_error(502)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(content)

            def log_message(self, *args):
                pass

        self.gateway = ThreadingHTTPServer(("127.0.0.1", 0), GatewayProbe)
        self.addCleanup(self.gateway.server_close)
        self.thread = Thread(target=self.gateway.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.gateway.shutdown)
        origin = urlsplit(f"http://127.0.0.1:{self.gateway.server_port}")
        node = os.environ.get("VUE_TEST_DIND")
        target = DinD if node else FastTestDocker
        self.deploy_docker = target(self.cd, self.project, self.container, self.port, origin)
        if node:
            self.deploy_docker.connect(node)
            original = engine.get

            def fetch(address, path):
                if address == internal:
                    return subprocess.check_output(["docker", "exec", self.deploy_docker.node,
                                                    "wget", "-qO-", internal.geturl() + path], timeout=6)
                return original(address, path)

            probe = patch.object(engine, "get", fetch)
            probe.start()
            self.addCleanup(probe.stop)
        self.addCleanup(self.cleanup)
        self.tags = []
        for reference, role in ((JAVA_FIXTURE, "java"), (PYTHON_FIXTURE, "python")):
            if not reference:
                continue
            name = f"{self.project}-{role}"
            docker("run", "-d", "--name", name, "--network", "none", "--entrypoint", "/bin/sh",
                   reference, "-ec", "exec sleep 180")
            self.addCleanup(docker, "rm", "-f", name)
        self.java_python_before = self.other_service_ids()

    def other_service_ids(self):
        ids = {}
        for reference, role in ((JAVA_FIXTURE, "java"), (PYTHON_FIXTURE, "python")):
            if reference:
                ids[role] = docker("inspect", "--format", "{{.Id}} {{.State.StartedAt}}", f"{self.project}-{role}")
        return ids

    def cleanup(self):
        self.deploy_docker.compose({"image_digest": "sha256:" + "0"*64}, "down")
        for image in self.tags:
            if docker("image", "ls", "-q", image):
                docker("image", "rm", image)
        self.assertFalse(docker("ps", "-aq", "--filter", f"label=com.docker.compose.project={self.project}"))
        self.assertFalse(docker("network", "ls", "-q", "--filter", f"label=com.docker.compose.project={self.project}"))

    def make_release(self, task, parents=(), broken=False):
        fixture = f"{BASE_IMAGE}"
        sha = uuid4().hex + uuid4().hex[:8]
        folder = self.cd.parent / task
        tag = f"{protocol.IMAGE}:{sha}"
        self.tags.append(tag)
        instructions = f"""FROM {fixture}
LABEL org.opencontainers.image.source="{protocol.SOURCE}" \\
      org.opencontainers.image.revision="{sha}" \\
      io.teaching-aid.vue.configuration-sha256="{CONFIG}"
"""
        if broken:
            instructions += 'ENTRYPOINT ["/bin/sh", "-c", "exit 9"]\n'
        docker("build", "--provenance=false", "--tag", tag, "-", data=instructions)
        path = self.cd.parent / "reference.tar"
        docker("save", "--output", str(path), tag)
        with tarfile.open(path) as archive:
            digest = json.load(archive.extractfile("index.json"))["manifests"][0]["digest"]
        path.unlink()
        # Keep Docker save, gzip and embedded verification real. Substitute registry
        # access and Git history for the labeled, locally built test candidate.
        invoke = subprocess.run

        def synthetic_sources(command, **kwargs):
            if command[:2] == ["docker", "login"]:
                return subprocess.CompletedProcess(command, 0)
            if command[:2] == ["docker", "pull"]:
                self.assertEqual(command[-1], f"{protocol.IMAGE}@{digest}")
                return invoke(["docker", "image", "inspect", tag], capture_output=True, check=True)
            if command[:2] == ["git", "rev-list"]:
                self.assertEqual(command[-1], sha)
                kwargs["stdout"].write(("\n".join((sha, *parents)) + "\n").encode())
                return subprocess.CompletedProcess(command, 0)
            return invoke(command, **kwargs)

        write_manifest = runner.write_manifest

        def signed_target(target, version, job, digest_value, config):
            write_manifest(target, version, job, digest_value, config, cd=self.cd,
                           template=self.cd / "release-compose.yaml")

        with patch.object(runner, "verify_registry_tag"), patch.object(runner, "write_manifest", signed_target), \
                patch.object(runner.subprocess, "run", synthetic_sources):
            runner.prepare(folder, sha, task, digest, "synthetic", "synthetic")
        # Confirm each transaction must import its own image.
        docker("image", "rm", tag)
        runner.sign(folder, self.package.key.read_text())
        return sha, digest, folder

    def send(self, task, release):
        sha, digest, folder = release
        with io.BytesIO() as wire:
            protocol.send(folder, wire)
            wire.seek(0)
            protocol.receive(f"submit {sha} {task}", wire, self.cd,
                             lambda cd, s, t, packet: engine.deploy(cd, self.deploy_docker, s, t, packet))

    def test_initial_upgrade_rollback_replay_and_stale(self):
        first = self.make_release("gha-1-1")
        (self.cd / "bootstrap.sha").write_text(f"{first[0]} {first[1]}\n")
        self.send("gha-1-1", first)
        second = self.make_release("gha-2-1", [first[0]])
        self.send("gha-2-1", second)
        live = engine.record(self.cd / "image.env")
        self.assertEqual(live["image_digest"], second[1])
        if engine.image_ref(live) == live["image_id"]:
            # Redirect the mutable tag to the older image before triggering rollback.
            self.deploy_docker.run("image", "tag", f"{protocol.IMAGE}:{first[0]}",
                                   f"{protocol.IMAGE}:{second[0]}")
        broken = self.make_release("gha-3-1", [second[0], first[0]], broken=True)
        with self.assertRaises((ValueError, TimeoutError, subprocess.CalledProcessError)):
            self.send("gha-3-1", broken)
        self.assertEqual(engine.record(self.cd / "image.env"), live)
        self.assertEqual(json.loads((self.cd / "logs/gha-3-1.json").read_text())["result"], "rolled_back")
        self.deploy_docker.healthy(live)
        self.assertFalse((self.cd / "pending.json").exists())
        with self.assertRaisesRegex(ValueError, "replayed"):
            self.send("gha-1-1", first)
        stale = self.make_release("gha-4-1", [first[0]])
        with self.assertRaisesRegex(ValueError, "stale"):
            self.send("gha-4-1", stale)
        self.assertEqual(self.java_python_before, self.other_service_ids())
        self.assertFalse(list((self.cd / "incoming").iterdir()))

    def test_initial_failure_removes_service(self):
        broken = self.make_release("gha-5-1", broken=True)
        (self.cd / "bootstrap.sha").write_text(f"{broken[0]} {broken[1]}\n")
        with self.assertRaises((ValueError, TimeoutError, subprocess.CalledProcessError)):
            self.send("gha-5-1", broken)
        self.assertFalse(self.deploy_docker.live())
        self.assertFalse((self.cd / "image.env").exists())
        self.assertEqual(json.loads((self.cd / "logs/gha-5-1.json").read_text())["result"], "bootstrap_failed")


if __name__ == "__main__":
    BASE_IMAGE = sys.argv.pop(1)
    JAVA_FIXTURE = sys.argv.pop(1)
    PYTHON_FIXTURE = sys.argv.pop(1)
    unittest.main(verbosity=2)
