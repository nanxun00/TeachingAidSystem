"""Privileged deployment transaction. Entrypoint is deploy.sh, never the uploaded code."""
import errno
import fcntl
import http.client
import json
import os
import pwd
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# Fixed root-owned installation. Only the standard library may be imported until
# installation() has verified the path, project modules, templates and state.
CD = Path("/opt/teaching-aid/java-backend/cd")
PROJECT = "teaching-aid-java"
CONTAINER = "teaching-aid-java-backend"
INSTALLED_CODE = ("deploy.sh", "engine.py", "protocol.py", "image.py", "receive",
                  "database.py", "database.sql", "database.baseline")
INSTALLED_FILES = INSTALLED_CODE + ("mysql-ca.pem", "allowed_signers", "target", "compose.yaml", "release-compose.yaml")
STATE_FILES = ("deploy.lock", "pending.json", "image.env", "backups/image.env", "bootstrap.sha",
               "database.cnf")
AUTHORIZATION = "authorization.json"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _no_acl(path):
    for name in ("system.posix_acl_access", "system.posix_acl_default"):
        try:
            os.getxattr(path, name, follow_symlinks=False)
        except OSError as error:
            if error.errno in (errno.ENODATA, errno.ENOTSUP, errno.EOPNOTSUPP):
                continue
            raise
        raise ValueError("extended ACL on trusted path")


def _trusted_dir(path, owner, mode=None):
    st = path.lstat()
    _require(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
             and st.st_uid == owner and not st.st_mode & 0o022, "untrusted installation")
    if mode is not None:
        _require(stat.S_IMODE(st.st_mode) == mode, "untrusted installation")
    _no_acl(path)


def _trusted_file(path, owner, private=False, mode=None):
    st = path.lstat()
    _require(stat.S_ISREG(st.st_mode) and not stat.S_ISLNK(st.st_mode)
             and st.st_uid == owner and st.st_nlink == 1, "untrusted installation")
    if mode is not None:
        _require(stat.S_IMODE(st.st_mode) == mode, "untrusted installation")
    else:
        _require(not st.st_mode & (0o077 if private else 0o022), "untrusted installation")
    _no_acl(path)
    return st


def _check_trust_store(path, owner=0):
    # Public CA certificates only. The unprivileged JVM needs read access.
    st = _trusted_file(path, owner, mode=0o644)
    _require(st.st_size > 0, "invalid MySQL trust store")


def _check_search_path(cd):
    for entry in sys.path:
        _require(bool(entry) and Path(entry).is_absolute(), "unsafe module search path")
        resolved = Path(entry).resolve()
        _require(resolved != cd and cd not in resolved.parents, "unsafe module search path")


def installation(cd=CD, owner=0, data_owner=10001, incoming_owner=None, top=None):
    """Verify the root-owned installation using only the standard library."""
    chain = [cd, *cd.parents]
    if top is not None:
        _require(top in chain, "invalid trust root")
        chain = chain[:chain.index(top) + 1]
    for path in reversed(chain):
        _trusted_dir(path, owner)
    for name in INSTALLED_FILES:
        _trusted_file(cd / name, owner)
    for name in ("releases", "backups", "logs", "consumed"):
        _trusted_dir(cd / name, owner, mode=0o700)
    if incoming_owner is None:
        try:
            incoming_owner = pwd.getpwnam("hit").pw_uid
        except KeyError:
            raise ValueError("hit account missing") from None
    incoming = (cd / "incoming").lstat()
    _require(stat.S_ISDIR(incoming.st_mode) and not stat.S_ISLNK(incoming.st_mode)
             and incoming.st_uid == incoming_owner
             and stat.S_IMODE(incoming.st_mode) == 0o700, "untrusted installation")
    _no_acl(cd / "incoming")
    for name in STATE_FILES:
        path = cd / name
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        _trusted_file(path, owner, private=True)
    _trusted_file(cd.parent / "java.env", owner, private=True)
    _check_trust_store(cd.parent / "mysql-trust.p12", owner)
    for name in ("data", "logs"):
        path = cd.parent / name
        st = path.lstat()
        _require(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
                 and st.st_uid == data_owner, "invalid data or log mount")
    _require((cd / "target").read_text().splitlines() == [PROJECT, "backend"], "wrong target")
    check_entries(cd, owner)


def check_entries(cd, owner=0):
    allowed = set(INSTALLED_FILES) | {"releases", "backups", "logs", "consumed", "incoming",
                                      "deploy.lock", "pending.json", "image.env", "bootstrap.sha",
                                      "database.cnf", AUTHORIZATION}
    for entry in cd.iterdir():
        name = entry.name
        if name in allowed:
            continue
        if re.fullmatch(r"\.deploy\.[A-Za-z0-9_]+", name):
            st = entry.lstat()
            _require(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
                     and st.st_uid == owner and stat.S_IMODE(st.st_mode) == 0o700,
                     "untrusted installation")
            continue
        # A hard interruption before os.replace can leave a private staging file.
        # Keep it inert so installation checks cannot prevent journal recovery.
        if re.fullmatch(r"\.(?:authorization|atomic)\.[A-Za-z0-9_]+", name):
            _trusted_file(entry, owner, mode=0o600)
            continue
        raise ValueError("unexpected installation entry")


if __name__ == "__main__":
    try:
        os.umask(0o077)
        sys.dont_write_bytecode = True
        _check_search_path(CD)
        installation(CD)
        sys.path.insert(0, str(CD))
    except Exception as error:
        sys.exit("Java deployment failed: " + type(error).__name__)

import database
from image import oci_archive
from protocol import (DIGEST, IMAGE, SHA, canonical, interrupted, require,
                      unpack, validate_ids, validate_window, verify)


def loaded_from(cd):
    for name in ("protocol", "image", "database"):
        module = sys.modules.get(name)
        require(module is not None and getattr(module, "__file__", None)
                and Path(module.__file__) == cd / (name + ".py"), "untrusted module source")


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic(path, data):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".atomic.", delete=False) as handle:
            tmp = handle.name
            handle.write(canonical(data))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None:
            try:
                Path(tmp).unlink(missing_ok=True)
            except OSError:
                pass
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def durable_unlink(path, missing_ok=False):
    try:
        path.unlink()
    except FileNotFoundError:
        if not missing_ok:
            raise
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


def consumption(cd, task):
    """Return the durable consumption marker for task, or None when unconsumed."""
    folder = cd / "consumed"
    st = folder.lstat()
    require(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o700
            and st.st_uid == os.geteuid(), "unsafe consumption directory")
    path = folder / task
    try:
        entry = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(entry.st_mode) and stat.S_IMODE(entry.st_mode) == 0o600
            and entry.st_uid == st.st_uid and entry.st_nlink == 1, "unsafe consumption record")
    try:
        _no_acl(path)
    except ValueError:
        raise ValueError("unsafe consumption record") from None
    return path


def require_authorized(cd):
    """Default-closed root-managed switch. Missing, disabled or unsafe means refuse."""
    path = cd / AUTHORIZATION
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise ValueError("deployment authorization missing") from None
    require(stat.S_ISREG(st.st_mode) and not stat.S_ISLNK(st.st_mode)
            and st.st_uid == os.geteuid() and st.st_nlink == 1
            and stat.S_IMODE(st.st_mode) == 0o600, "unsafe deployment authorization")
    try:
        _no_acl(path)
    except ValueError:
        raise ValueError("unsafe deployment authorization") from None
    raw = path.read_bytes()
    try:
        data = json.loads(raw)
    except ValueError:
        raise ValueError("invalid deployment authorization") from None
    require(isinstance(data, dict) and set(data) == {"enabled"}
            and isinstance(data["enabled"], bool) and raw == canonical(data),
            "invalid deployment authorization")
    require(data["enabled"] is True, "deployment authorization disabled")


def consume(cd, meta, sha, task):
    """Persist the single-use marker before any Docker operation. Called under deploy.lock."""
    require(consumption(cd, task) is None, "replayed deployment ID")
    atomic(cd / "consumed" / task, dict(
        deployment_id=task, commit_sha=sha, image_digest=meta["image_digest"],
        repository_id=meta["repository_id"], workflow_run_id=meta["workflow_run_id"],
        workflow_run_attempt=meta["workflow_run_attempt"], target_id=meta["target_id"],
        consumed_at=now()))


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


def validate_origin(env):
    mode = env.get("JAVA_DEPLOY_MODE", "https")
    host = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:[.][a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*"
    url = env.get("APPLICATION_URL", "")
    if mode == "http-demo":
        require(re.fullmatch(rf"http://{host}:5005", url), "invalid HTTP demo origin")
    else:
        match = re.fullmatch(rf"https://{host}(?::([1-9][0-9]{{0,4}}))?", url)
        require(mode == "https" and match and int(match[1] or 443) <= 65535, "invalid HTTPS origin")


@contextmanager
def stage(name):
    try:
        yield
    except Exception as error:
        # Keep the innermost failing operation, never subprocess output or arguments.
        if not hasattr(error, "deployment_stage"):
            error.deployment_stage = name
        raise


def image_ref(version):
    digest = version["image_digest"]
    require(re.fullmatch(DIGEST, digest), "invalid manifest digest")
    # Only the trusted transaction record can select the verified classic image ID.
    if "config_digest" in version and version.get("image_id") == version["config_digest"]:
        require(re.fullmatch(DIGEST, version["image_id"]), "invalid config digest")
        return version["image_id"]
    return IMAGE + "@" + digest


class Docker:
    def __init__(self, cd, project=PROJECT, container=CONTAINER):
        self.cd, self.project, self.container = cd, project, container

    def run(self, *args, reference="", timeout=20):
        result = subprocess.run(["/usr/bin/docker", "--host", "unix:///var/run/docker.sock", *args],
                                cwd=self.cd, env=dict(PATH="/usr/bin:/bin", HOME=str(Path.home()),
                                                     JAVA_IMAGE_REF=reference),
                                capture_output=True, timeout=timeout, text=True, check=True)
        return result.stdout.strip()

    def templates(self):
        return ["-f", str(self.cd / "compose.yaml")]

    def compose(self, version, *args):
        return self.run("compose", "--project-directory", str(self.cd.parent), "--project-name",
                        self.project, "--env-file", "/dev/null", *self.templates(),
                        *args, reference=image_ref(version), timeout=150)

    def config(self, version):
        with stage("compose-config"):
            return self._config(version)

    def _config(self, version):
        cfg = json.loads(self.compose(version, "config", "--format", "json"))
        service = cfg["services"]["backend"]
        trust = self.cd.parent / "mysql-trust.p12"
        _check_trust_store(trust)
        mounts = [v for v in service.get("volumes", []) if v.get("target") == "/app/mysql-trust.p12"]
        require(len(mounts) == 1 and mounts[0].get("type") == "bind"
                and mounts[0].get("source") == str(trust)
                and mounts[0].get("read_only") is True
                and isinstance(mounts[0].get("bind"), dict)
                and mounts[0]["bind"].get("create_host_path", False) is False,
                "invalid MySQL trust store mount")
        port, = service["ports"]
        env = service["environment"]
        validate_origin(env)
        require(set(cfg["services"]) == {"backend"} and cfg["name"] == self.project
                and service["image"] == image_ref(version)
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
        env = self.config(version)
        with stage("database-admission"):
            database.check(self.cd, env)

    def image_id(self, version):
        with stage("image-inspect"):
            return self.run("image", "inspect", "--format", "{{.Id}}", image_ref(version))

    def load(self, archive, version):
        with stage("image-load"):
            self.run("image", "load", "--input", str(archive), timeout=240)
        with stage("image-inspect"):
            classic = self.run("info", "--format", "{{.Driver}}") == "overlay2"
            config = version["config_digest"]
            ref = config if classic else image_ref(version)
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
        require(labels[prefix + "project"] == self.project and labels[prefix + "service"] == "backend"
                and labels[prefix + "project.working_dir"] == str(self.cd.parent), "foreign container")
        return data

    def up(self, version):
        self.config(version)
        self.live()
        require(self.image_id(version) == version["image_id"], "local image changed")
        self.compose(version, "up", "-d", "--no-deps", "--no-build", "--pull", "never",
                     "--force-recreate", "backend")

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
            if status == "healthy" and probe("liveness", 5) and probe("readiness", 45):
                return
            time.sleep(2)
        raise TimeoutError("Java probes timed out")


def recover(cd, docker):
    journal = cd / "pending.json"
    txn = json.loads(journal.read_bytes())
    validate_ids(txn["commit_sha"], txn["deployment_id"])
    previous = txn["previous"]
    result = cd / "logs" / (txn["deployment_id"] + ".json")
    current = record(cd / "image.env")

    if current and current["deployment_id"] == txn["deployment_id"]:
        try:
            docker.healthy(current)
        except Exception:
            # The committed candidate is no longer healthy.
            # Continue with rollback to the previous version.
            pass
        else:
            if previous is None:
                durable_unlink(cd / "bootstrap.sha", missing_ok=True)
            atomic(cd / "backups/image.env", current)
            atomic(result, dict(current, previous=previous))
            durable_unlink(journal)
            return

    try:
        if previous:
            docker.config(previous)
            with stage("rollback-start"):
                docker.up(previous)
            with stage("rollback-health"):
                docker.healthy(previous)
            atomic(cd / "image.env", previous)
            atomic(cd / "backups/image.env", previous)
        else:
            if docker.live():
                docker.compose(txn, "rm", "--stop", "--force", "backend")
            durable_unlink(cd / "image.env", missing_ok=True)
            durable_unlink(cd / "backups/image.env", missing_ok=True)
            durable_unlink(cd / "bootstrap.sha", missing_ok=True)
    except BaseException:
        atomic(result, dict(txn, result="rollback_failed", finished=now()))
        raise

    atomic(result, dict(
        txn,
        result="rolled_back" if previous else "bootstrap_failed",
        finished=now()
    ))
    durable_unlink(journal)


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
            require(not release.exists() and consumption(cd, task) is None,
                    "replayed deployment ID")
            # Server-side authorization is independent of GitHub and is checked
            # before the task is consumed or any Docker state is touched.
            require_authorized(cd)
            previous = record(state)
            restore = False
            if previous is None and backup.exists():
                previous = record(backup)
                restore = True
            if previous:
                require(previous["commit_sha"] in ancestors[1:] and sha != previous["commit_sha"],
                        "duplicate, stale or divergent release")
            else:
                permit = cd / "bootstrap.sha"
                require(not permit.is_symlink()
                        and permit.read_text().strip() == sha + " " + meta["image_digest"],
                        "first deployment requires explicit pinned authorization")
            # The task is durably consumed before any Docker state is touched, so an
            # interrupted or failed attempt can never be executed twice.
            consume(cd, meta, sha, task)
            if restore:
                docker.healthy(previous)
                atomic(state, previous)
            if previous:
                docker.healthy(previous)
                require(docker.image_id(previous) == previous["image_id"], "rollback image unavailable")
            else:
                with stage("container-inspect"):
                    require(not docker.live(), "unexpected container before first deployment")
            docker.admit(meta)
            archive = work / "image.tar"
            with stage("oci-archive"):
                config_digest, diff_ids = oci_archive(work, meta, archive)
            validate_window(meta)
            require_authorized(cd)
            image_id = docker.load(archive, dict(meta, config_digest=config_digest, diff_ids=diff_ids))
            validate_window(meta)
            require_authorized(cd)
            release.mkdir(mode=0o700)
            for file in ("manifest.json", "manifest.sig", "allowed-versions", "image.pack"):
                os.rename(work / file, release / file)
            txn = dict(commit_sha=sha, image_digest=meta["image_digest"], deployment_id=task,
                       image_id=image_id, config_digest=config_digest, started=now(), result="pending", previous=previous)
            result = cd / "logs" / (task + ".json")
            if previous:
                atomic(backup, previous)
            # The journal is durable before any irreversible container change and
            # before the one-shot bootstrap authorization is consumed.
            atomic(journal, txn)
            if previous:
                atomic(result, txn)
            else:
                durable_unlink(permit)
                atomic(result, txn)
            try:
                validate_window(meta)
                require_authorized(cd)
                with stage("container-start"):
                    docker.up(txn)
                with stage("health-check"):
                    docker.healthy(txn)
                # Last authorization checkpoint before the durable commit.
                require_authorized(cd)
                current = dict(txn, finished=now(), result="healthy")
                del current["previous"]
                atomic(state, current)
                atomic(backup, current)
                atomic(result, dict(current, previous=previous))
                durable_unlink(journal)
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


def failure_message(error):
    phase = getattr(error, "deployment_stage", "transaction")
    message = f"Java deployment failed: {type(error).__name__} [{phase}]"
    if phase == "database-admission" and isinstance(error, ValueError) and str(error).startswith("database admission "):
        return message + " " + str(error)
    if phase != "transaction":
        return message
    # Only reviewed code locations cross SSH. Skip require() to identify its caller.
    trace = error.__traceback__
    locations = []
    while trace:
        frame = trace.tb_frame
        code = frame.f_code
        if frame.f_globals is globals() or frame.f_globals is vars(sys.modules["protocol"]):
            if code.co_name not in ("require", "<module>"):
                locations.append(f"{Path(code.co_filename).name}:{code.co_name}:{trace.tb_lineno}")
        trace = trace.tb_next
    return " ".join([message, *locations])


if __name__ == "__main__":
    os.umask(0o077)
    for signum in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM, signal.SIGALRM):
        signal.signal(signum, interrupted)
    try:
        require(os.geteuid() == 0 and len(sys.argv) == 3, "invalid execution context")
        loaded_from(CD)
        deploy(CD, Docker(CD), sys.argv[1], sys.argv[2], sys.stdin.buffer)
    except Exception as error:
        sys.exit(failure_message(error))
