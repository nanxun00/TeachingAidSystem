"""Privileged deployment transaction. Entrypoint is deploy.sh, never the uploaded code."""
import fcntl
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, "/opt/teaching-aid/java-backend/cd")

import database
from image import oci_archive
from protocol import (CD, CODE, DIGEST, IMAGE, SHA, canonical, interrupted, require,
                      unpack, validate_ids, verify)

PROJECT = "teaching-aid-java"
CONTAINER = "teaching-aid-java-backend"


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(canonical(data))
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def record(path):
    if not path.exists():
        return None
    data = json.loads(path.read_bytes())
    validate_ids(data["commit_sha"], data["deployment_id"])
    require(re.fullmatch(DIGEST, data["image_digest"]) and re.fullmatch(DIGEST, data["image_id"])
            and data["result"] == "healthy", "invalid version record")
    return data


def trusted(cd):
    for path in [*cd.parents, cd, *(cd / n for n in (*CODE, "target", "allowed_signers", "compose.yaml",
                                                    "release-compose.yaml", "releases", "backups", "logs")),
                 cd.parent / "java.env"]:
        st = path.lstat()
        require(not path.is_symlink() and st.st_uid == 0 and not st.st_mode & 0o022,
                "untrusted installation")
    require((cd / "target").read_text().splitlines() == [PROJECT, "backend"], "wrong target")
    require((cd.parent / "java.env").stat().st_mode & 0o077 == 0, "unsafe application environment")
    for name in ("data", "logs"):
        path = cd.parent / name
        require(not path.is_symlink() and path.is_dir() and path.stat().st_uid == 10001,
                "invalid data or log mount")


def probe(name, timeout):
    conn = http.client.HTTPConnection("127.0.0.1", 18001, timeout=timeout)
    try:
        conn.request("GET", "/actuator/health/" + name)
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(1024)) == {"status": "UP"}
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


class Docker:
    def __init__(self, cd, project=PROJECT, container=CONTAINER):
        self.cd, self.project, self.container = cd, project, container

    def run(self, *args, digest="", timeout=20):
        result = subprocess.run(["/usr/bin/docker", "--host", "unix:///var/run/docker.sock", *args],
                                cwd=self.cd, env=dict(PATH="/usr/bin:/bin", HOME=str(Path.home()),
                                                     JAVA_IMAGE_DIGEST=digest),
                                capture_output=True, timeout=timeout, text=True, check=True)
        return result.stdout.strip()

    def templates(self):
        return ["-f", str(self.cd / "compose.yaml")]

    def compose(self, version, *args):
        return self.run("compose", "--project-directory", str(self.cd.parent), "--project-name",
                        self.project, "--env-file", "/dev/null", *self.templates(),
                        *args, digest=version["image_digest"], timeout=150)

    def config(self, version):
        cfg = json.loads(self.compose(version, "config", "--format", "json"))
        service = cfg["services"]["backend"]
        port, = service["ports"]
        env = service["environment"]
        require(set(cfg["services"]) == {"backend"} and cfg["name"] == self.project
                and service["image"] == IMAGE + "@" + version["image_digest"]
                and service["container_name"] == self.container and service["pull_policy"] == "never"
                and service["user"] == "10001:10001" and not service.get("privileged")
                and not service.get("build") and not service.get("network_mode")
                and port["host_ip"] == "127.0.0.1" and str(port["published"]) == "18001"
                and port["target"] == 8080 and env["SERVER_PORT"] == "8080"
                and env["SPRING_LIQUIBASE_ENABLED"] == env["SNAIL_JOB_ENABLED"] == "false"
                and env["AI_PYTHON_URL"] == "http://teaching-aid-python:8000",
                "unexpected production configuration")
        return env

    def admit(self, version):
        database.check(self.cd, self.config(version))

    def image_id(self, version):
        return self.run("image", "inspect", "--format", "{{.Id}}", IMAGE + "@" + version["image_digest"])

    def load(self, archive, version):
        self.run("image", "load", "--input", str(archive), timeout=240)
        identity = self.image_id(version)
        require(re.fullmatch(DIGEST, identity), "digest unavailable after import")
        return identity

    def live(self):
        ids = self.run("ps", "-aq", "--no-trunc", "--filter", f"name=^/{self.container}$")
        if not ids:
            return None
        # Avoid printing the application environment.
        data = json.loads(self.run("container", "inspect", ids))[0]
        labels = data["Config"]["Labels"]
        prefix = "com.docker.compose."
        require(labels[prefix + "project"] == self.project and labels[prefix + "service"] == "backend"
                and labels[prefix + "project.working_dir"] == str(self.cd.parent), "foreign container")
        return data

    def up(self, version):
        self.live()
        require(self.image_id(version) == version["image_id"], "local image changed")
        self.compose(version, "up", "-d", "--no-deps", "--no-build", "--pull", "never",
                     "--force-recreate", "backend")

    def healthy(self, version, seconds=180):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            data = self.live()
            require(data and data["Image"] == version["image_id"]
                    and data["Config"]["Image"] == IMAGE + "@" + version["image_digest"]
                    and data["State"]["Status"] == "running" and data["RestartCount"] == 0,
                    "wrong image or container state")
            status = data["State"]["Health"]["Status"]
            require(status in ("starting", "healthy"), "container unhealthy")
            if status == "healthy" and probe("liveness", 5) and probe("readiness", 45):
                return
            time.sleep(2)
        raise TimeoutError("Java probes timed out")


def recover(cd, docker):
    journal = cd / "pending.json"
    txn = json.loads(journal.read_bytes())
    previous = txn["previous"]
    result = cd / "logs" / (txn["deployment_id"] + ".json")
    current = record(cd / "image.env")
    if current and current["deployment_id"] == txn["deployment_id"]:
        # Commit was durable before an interruption during final bookkeeping.
        docker.healthy(current)
        atomic(cd / "backups/image.env", current)
        atomic(result, dict(current, previous=previous))
    else:
        try:
            if previous:
                docker.config(previous)
                docker.up(previous)
                docker.healthy(previous)
                atomic(cd / "image.env", previous)
            elif docker.live():
                docker.compose(txn, "rm", "--stop", "--force", "backend")
        except BaseException:
            atomic(result, dict(txn, result="rollback_failed", finished=now()))
            raise
        atomic(result, dict(txn, result="rolled_back" if previous else "bootstrap_failed", finished=now()))
    journal.unlink()


def deploy(cd, docker, sha, task, stream):
    validate_ids(sha, task)
    with (cd / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(dir=cd, prefix=".deploy.") as tmp:
            work = Path(tmp)
            signal.alarm(300)
            try:
                unpack(stream, work)
            finally:
                signal.alarm(0)
            meta, ancestors = verify(work, cd, sha, task)
            release = cd / "releases" / task
            journal = cd / "pending.json"
            state, backup = cd / "image.env", cd / "backups/image.env"
            if journal.exists():
                recover(cd, docker)
                raise RuntimeError("interrupted deployment reconciled; review and retry")
            require(not release.exists(), "replayed deployment ID")
            previous = record(state)
            if previous is None and backup.exists():
                previous = record(backup)
                docker.healthy(previous)
                atomic(state, previous)
            if previous:
                require(previous["commit_sha"] in ancestors[1:] and sha != previous["commit_sha"],
                        "duplicate, stale or divergent release")
                docker.healthy(previous)
                require(docker.image_id(previous) == previous["image_id"], "rollback image unavailable")
            else:
                permit = cd / "bootstrap.sha"
                require(not docker.live() and not permit.is_symlink()
                        and permit.read_text().strip() == sha + " " + meta["image_digest"],
                        "first deployment requires explicit pinned authorization")
            docker.admit(meta)
            archive = work / "image.tar"
            oci_archive(work, meta, archive)
            image_id = docker.load(archive, meta)
            release.mkdir(mode=0o700)
            for file in ("manifest.json", "manifest.sig", "allowed-versions", "image.pack"):
                os.rename(work / file, release / file)
            txn = dict(commit_sha=sha, image_digest=meta["image_digest"], deployment_id=task,
                       image_id=image_id, started=now(), result="pending", previous=previous)
            result = cd / "logs" / (task + ".json")
            if previous:
                atomic(backup, previous)
            else:
                permit.unlink()
            atomic(result, txn)
            atomic(journal, txn)
            try:
                docker.up(txn)
                docker.healthy(txn)
                current = dict(txn, finished=now(), result="healthy")
                del current["previous"]
                atomic(state, current)
                atomic(backup, current)
                atomic(result, dict(current, previous=previous))
                journal.unlink()
            except BaseException:
                handlers = {sig: signal.signal(sig, signal.SIG_IGN)
                            for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM)}
                try:
                    if journal.exists():
                        recover(cd, docker)
                finally:
                    for sig, handler in handlers.items():
                        signal.signal(sig, handler)
                raise
            print(f"VERIFIED {task} {sha} {meta['image_digest']}", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    for signum in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM, signal.SIGALRM):
        signal.signal(signum, interrupted)
    try:
        require(os.geteuid() == 0 and len(sys.argv) == 3, "invalid execution context")
        trusted(CD)
        deploy(CD, Docker(CD), sys.argv[1], sys.argv[2], sys.stdin.buffer)
    except Exception as error:
        detail = str(error) if isinstance(error, ValueError) and str(error).startswith("database admission ") else ""
        sys.exit("Java deployment failed: " + type(error).__name__ + (" " + detail if detail else ""))
