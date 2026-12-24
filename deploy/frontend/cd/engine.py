"""Privileged deployment transaction. Entrypoint is deploy.sh, never the uploaded code."""
from contextlib import contextmanager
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
import traceback
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from html.parser import HTMLParser

if __name__ == "__main__":
    sys.path.insert(0, "/opt/teaching-aid/frontend/cd")

from image import decompress, verify_archive
from protocol import (CD, CODE, DIGEST, IMAGE, SHA, canonical, interrupted, require,
                      unpack, validate_ids, verify)

PROJECT = "teaching-aid-vue"
CONTAINER = "teaching-aid-vue-frontend"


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
                                                    "release-compose.yaml", "releases", "backups", "logs",
                                                    "site.json"))]:
        st = path.lstat()
        require(not path.is_symlink() and st.st_uid == 0 and not st.st_mode & 0o022,
                "untrusted installation")
    require((cd / "target").read_text().splitlines() == [PROJECT, "frontend"], "wrong target")


def site_origin(cd):
    doc = json.loads((cd / "site.json").read_bytes())
    require(set(doc) == {"probe_origin"}, "invalid site configuration")
    origin = urlsplit(doc["probe_origin"])
    require(origin.hostname and origin.username is None and origin.password is None
            and not origin.query and not origin.fragment and origin.path in ("", "/")
            and (origin.scheme == "https" or
                 (origin.scheme == "http" and origin.hostname == "127.0.0.1" and origin.port == 5005)),
            "probe must use HTTPS or the local gateway listener")
    return origin


class Assets(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.paths = set()
        self.feed(html.decode())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("type") == "module":
            self.paths.add(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.paths.add(attrs["href"])


def get(origin, path):
    connection = http.client.HTTPSConnection if origin.scheme == "https" else http.client.HTTPConnection
    conn = connection(origin.hostname, origin.port, timeout=5)
    try:
        conn.request("GET", path, headers={"Cache-Control": "no-cache", "Accept-Encoding": "identity"})
        response = conn.getresponse()
        body = response.read((8 << 20) + 1)
        require(response.status == 200 and 0 < len(body) <= 8 << 20, f"unexpected probe response for {path}")
        return body
    finally:
        conn.close()


def probe(port, entry):
    direct = urlsplit(f"http://127.0.0.1:{port}")
    if any(get(address, "/healthz") != b"ok\n" for address in (direct, entry)):
        return False
    index = get(direct, "/")
    if b'id="app"' not in index or any(get(entry, path) != index for path in ("/", "/student/index")):
        return False
    paths = Assets(index).paths
    if ({p.rsplit(".", 1)[-1] for p in paths} != {"js", "css"}
            or not all(re.fullmatch(r"/static/(js|css)/[a-zA-Z0-9_.-]+\.(js|css)", p) for p in paths)):
        return False
    return all(get(entry, path) == get(direct, path) for path in paths)


@contextmanager
def stage(name):
    try:
        yield
    except Exception as error:
        # Keep the innermost failing operation, never subprocess output or arguments.
        if not hasattr(error, "deployment_stage"):
            error.deployment_stage = name
        raise


class BootstrapError(ValueError):
    """Only fixed authorization reasons are reported by the launcher."""


def check_bootstrap(cd, docker, sha, digest):
    permit = cd / "bootstrap.sha"
    if docker.live():
        raise BootstrapError("bootstrap-container-exists")
    if permit.is_symlink():
        raise BootstrapError("bootstrap-symlink")
    # Preserve the exact SHA and manifest Digest authorization.
    if permit.read_text().strip() != sha + " " + digest:
        raise BootstrapError("bootstrap-sha-or-digest-mismatch")


def deployment_diagnostic(error, cd):
    """Report trusted source locations and fixed metadata, never exception text."""
    fields = [f"Vue deployment failed: {type(error).__name__}",
              f"at {getattr(error, 'deployment_stage', 'transaction')}"]
    location = None
    for frame, line in traceback.walk_tb(error.__traceback__):
        path = Path(frame.f_code.co_filename)
        if path.parent == cd and path.name in {"engine.py", "protocol.py", "image.py"}:
            location = f"{path.name}:{line} function={frame.f_code.co_name}"
    if location is not None:
        fields.append(location)
    if isinstance(error, BootstrapError):
        fields.append(f"reason={error.args[0]}")
    if isinstance(error, subprocess.CalledProcessError):
        fields.append(f"exit={error.returncode}")
    if isinstance(error, OSError):
        if error.errno is not None:
            fields.append(f"errno={error.errno}")
        names = {*CODE, "bootstrap.sha", "target", "site.json", "allowed_signers",
                 "compose.yaml", "release-compose.yaml", "deploy.lock", "pending.json",
                 "releases", "backups", "logs", "incoming", "image.env",
                 "manifest.json", "manifest.sig", "allowed-versions", "image.tar.gz", "image.tar"}
        for value in (error.filename, error.filename2):
            if not isinstance(value, str):
                continue
            path = Path(value)
            if path in {Path("/usr/bin/docker"), Path("/usr/bin/ssh-keygen")}:
                fields.append(f"file={path}")
            elif path.is_relative_to(cd) and path.name in names:
                fields.append(f"file={path.name}")
    return " ".join(fields)


def image_ref(version):
    digest = version["image_digest"]
    require(re.fullmatch(DIGEST, digest), "invalid manifest digest")
    # Only the trusted transaction record can select the verified classic image ID.
    if "config_digest" in version and version.get("image_id") == version["config_digest"]:
        require(re.fullmatch(DIGEST, version["image_id"]), "invalid config digest")
        return version["image_id"]
    return IMAGE + "@" + digest


class Docker:
    def __init__(self, cd, project=PROJECT, container=CONTAINER, frontend_port=18002, origin=None):
        self.cd, self.project, self.container = cd, project, container
        self.frontend_port = frontend_port
        self.origin = origin or site_origin(cd)

    def run(self, *args, reference="", timeout=20):
        result = subprocess.run(["/usr/bin/docker", "--host", "unix:///var/run/docker.sock", *args],
                                cwd=self.cd, env=dict(PATH="/usr/bin:/bin", HOME=str(Path.home()),
                                                     VUE_IMAGE_REF=reference),
                                capture_output=True, timeout=timeout, text=True, check=True)
        return result.stdout.strip()

    def templates(self):
        return ["-f", str(self.cd / "compose.yaml")]

    def compose(self, version, *args):
        return self.run("compose", "--project-directory", str(self.cd.parent), "--project-name",
                        self.project, "--env-file", "/dev/null", *self.templates(),
                        *args, reference=image_ref(version), timeout=150)

    def config(self, version):
        cfg = json.loads(self.compose(version, "config", "--format", "json"))
        service = cfg["services"]["frontend"]
        port, = service["ports"]
        require(set(cfg["services"]) == {"frontend"} and cfg["name"] == self.project
                and service["image"] == image_ref(version)
                and service["container_name"] == self.container and service["pull_policy"] == "never"
                and service["user"] == "101:101" and service["read_only"]
                and set(service["cap_drop"]) == {"ALL"} and service["security_opt"] == ["no-new-privileges:true"]
                and not any(service.get(k) for k in ("privileged", "build", "network_mode", "volumes"))
                and port["host_ip"] == "127.0.0.1" and str(port["published"]) == str(self.frontend_port)
                and port["target"] == 8080, "unexpected production configuration")

    def image_id(self, version):
        return self.run("image", "inspect", "--format", "{{.Id}}", image_ref(version))

    def load(self, archive, version):
        with stage("image-load"):
            self.run("image", "load", "--input", str(archive), timeout=240)
        with stage("image-inspect"):
            classic = self.run("info", "--format", "{{.Driver}}") == "overlay2"
            config = version["config_digest"]
            ref = config if classic else IMAGE + "@" + version["image_digest"]
            identity, layers, digests = json.loads(self.run(
                "image", "inspect", "--format", "[{{json .Id}},{{json .RootFS.Layers}},{{json .RepoDigests}}]", ref))
            require(re.fullmatch(DIGEST, identity) and layers == version["diff_ids"],
                    "loaded image layers differ from signed config")
            if classic:
                require(identity == config, "loaded image differs from signed config")
            else:
                require(ref in (digests or []), "missing verified manifest reference")
            return identity

    def live(self):
        ids = self.run("ps", "-aq", "--no-trunc", "--filter", f"name=^/{self.container}$")
        if not ids:
            return None
        # Avoid printing the application environment.
        data = json.loads(self.run("container", "inspect", ids))[0]
        labels = data["Config"]["Labels"]
        prefix = "com.docker.compose."
        require(labels[prefix + "project"] == self.project and labels[prefix + "service"] == "frontend"
                and labels[prefix + "project.working_dir"] == str(self.cd.parent), "foreign container")
        return data

    def up(self, version):
        self.live()
        require(self.image_id(version) == version["image_id"], "local image changed")
        self.compose(version, "up", "-d", "--no-deps", "--no-build", "--pull", "never",
                     "--force-recreate", "frontend")

    def healthy(self, version, seconds=180):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            data = self.live()
            require(data and data["Image"] == version["image_id"]
                    and data["Config"]["Image"] == image_ref(version)
                    and data["State"]["Status"] == "running" and data["RestartCount"] == 0,
                    "wrong image or container state")
            status = data["State"]["Health"]["Status"]
            require(status in ("starting", "healthy"), "container unhealthy")
            if status == "healthy":
                try:
                    if probe(self.frontend_port, self.origin):
                        return
                except (OSError, ValueError, http.client.HTTPException):
                    pass
            time.sleep(2)
        raise TimeoutError("Vue probes timed out")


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
                with stage("rollback-start"):
                    docker.up(previous)
                with stage("rollback-health"):
                    docker.healthy(previous)
                atomic(cd / "image.env", previous)
            elif docker.live():
                docker.compose(txn, "rm", "--stop", "--force", "frontend")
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
                with stage("unpack"):
                    unpack(stream, work)
            finally:
                signal.alarm(0)
            with stage("signature-and-policy"):
                meta, ancestors = verify(work, cd, sha, task)
            release = cd / "releases" / task
            journal = cd / "pending.json"
            state, backup = cd / "image.env", cd / "backups/image.env"
            with stage("state-and-recovery"):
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
                    with stage("bootstrap-authorization"):
                        check_bootstrap(cd, docker, sha, meta["image_digest"])
            with stage("compose-config"):
                docker.config(meta)
            with stage("archive-verify"):
                archive = work / "image.tar"
                decompress(work / "image.tar.gz", archive)
                configuration, config_digest, layers = verify_archive(archive, meta["image_digest"], sha)
                require(configuration == meta["configuration"], "unexpected configuration hash in image")
            image_id = docker.load(archive, dict(meta, config_digest=config_digest, diff_ids=layers))
            with stage("release-files"):
                release.mkdir(mode=0o700)
                for file in ("manifest.json", "manifest.sig", "allowed-versions", "image.tar.gz"):
                    os.rename(work / file, release / file)
            txn = dict(commit_sha=sha, image_digest=meta["image_digest"], deployment_id=task,
                       image_id=image_id, config_digest=config_digest, configuration=configuration,
                       started=now(), result="pending", previous=previous)
            with stage("compose-config"):
                docker.config(txn)
            result = cd / "logs" / (task + ".json")
            with stage("transaction-journal"):
                if previous:
                    atomic(backup, previous)
                else:
                    with stage("consume-bootstrap"):
                        (cd / "bootstrap.sha").unlink()
                atomic(result, txn)
                atomic(journal, txn)
            try:
                with stage("start"):
                    docker.up(txn)
                with stage("health"):
                    docker.healthy(txn)
                current = dict(txn, finished=now(), result="healthy")
                del current["previous"]
                with stage("commit-state"):
                    atomic(state, current)
                    atomic(backup, current)
                    atomic(result, dict(current, previous=previous))
                    journal.unlink()
            except BaseException:
                handlers = {sig: signal.signal(sig, signal.SIG_IGN)
                            for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM)}
                try:
                    if journal.exists():
                        with stage("rollback"):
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
        with stage("installation"):
            trusted(CD)
            docker = Docker(CD)
        deploy(CD, docker, sys.argv[1], sys.argv[2], sys.stdin.buffer)
    except Exception as error:
        sys.exit(deployment_diagnostic(error, CD))
