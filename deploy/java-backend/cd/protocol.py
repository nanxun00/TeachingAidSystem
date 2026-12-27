"""Pinned Java deployment wire format. Shared by the runner and both trust boundaries."""
import errno
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

IMAGE = "ghcr.io/nanxun00/teaching-aid-java"
REPOSITORY = "nanxun00/TeachingAidSystem"
SOURCE = "https://github.com/" + REPOSITORY
NAMESPACE = "teaching-aid-java-deploy"
IDENTITY = "java-deploy"
SHA = r"[0-9a-f]{40}"
DIGEST = r"sha256:[0-9a-f]{64}"
TASK = r"gha-[1-9][0-9]{0,19}-[1-9][0-9]{0,9}"
CD = Path("/opt/teaching-aid/java-backend/cd")
HEADER = b"TAJ1 4\n"
LIMITS = {"manifest.json": 16384, "manifest.sig": 4096, "allowed-versions": 8 << 20,
          "image.pack": 1024 << 20}
CODE = ("deploy.sh", "engine.py", "protocol.py", "image.py", "receive", "database.py", "database.sql", "database.baseline")
# Server-trusted identity. These constants come from the root-owned, signed-code
# installation, never from the uploaded manifest or the SSH request.
REPOSITORY_ID = "1460018098"
TARGET_ID = "java-production"
TARGET = dict(protocol_version=2, project="TeachingAidSystem", service="java-backend",
              environment="production", target_id=TARGET_ID, image=IMAGE, architecture="linux/amd64")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def checksum(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def approved(cd, template=None):
    return {name: checksum(cd / name) for name in CODE} | {
        "release-compose.yaml": checksum(template or cd / "release-compose.yaml")}


def validate_ids(sha, task):
    require(re.fullmatch(SHA, sha) and re.fullmatch(TASK, task), "invalid release identifiers")


def task_identity(task):
    match = re.fullmatch(r"gha-([1-9][0-9]{0,19})-([1-9][0-9]{0,9})", task)
    require(match, "invalid deployment task")
    return {"workflow_run_id": match[1], "workflow_run_attempt": match[2]}


def validate_identity(data, task):
    for field in ("repository_id", "workflow_run_id", "workflow_run_attempt", "target_id"):
        require(isinstance(data.get(field), str) and data[field], f"missing identity field {field}")
    require(re.fullmatch(r"[1-9][0-9]{0,19}", data["repository_id"]), "invalid repository_id")
    require(re.fullmatch(r"[1-9][0-9]{0,19}", data["workflow_run_id"]), "invalid workflow_run_id")
    require(re.fullmatch(r"[1-9][0-9]{0,9}", data["workflow_run_attempt"]), "invalid workflow_run_attempt")
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", data["target_id"]), "invalid target_id")
    require(data["repository_id"] == REPOSITORY_ID, "repository identity mismatch")
    require(data["target_id"] == TARGET_ID, "target identity mismatch")
    expected = task_identity(task)
    require(data["workflow_run_id"] == expected["workflow_run_id"], "workflow run identity mismatch")
    require(data["workflow_run_attempt"] == expected["workflow_run_attempt"], "workflow attempt mismatch")
    require(data.get("deployment_id") == task, "deployment identity mismatch")


def send(folder, out):
    out.write(HEADER)
    for name, limit in LIMITS.items():
        path = folder / name
        size = path.stat().st_size
        require(0 < size <= limit and not path.is_symlink(), "invalid input")
        out.write(f"{name} {size} {checksum(path)}\n".encode())
        with path.open("rb") as src:
            shutil.copyfileobj(src, out, 1 << 20)


def timing(event, start, size=None):
    detail = "" if size is None else f" bytes={size}"
    print(f"java-cd {event}{detail} elapsed_ms={(time.monotonic() - start) * 1000:.1f}",
          file=sys.stderr, flush=True)


def unpack(src, folder=None, spool=None):
    """Only server-defined names. The SSH account can pass bytes, never a pathname, to root."""
    def read_line():
        line = src.readline(160)
        if spool:
            spool.write(line)
        return line

    start = time.monotonic()
    require(read_line() == HEADER, "invalid protocol or count")
    for name, limit in LIMITS.items():
        frame = time.monotonic()
        match = re.fullmatch(re.escape(name.encode()) + rb" ([1-9][0-9]{0,9}) ([a-f0-9]{64})\n", read_line())
        require(match and int(match[1]) <= limit, "bad filename, order or size")
        left = int(match[1])
        hash_seconds = 0.0
        progress = frame
        digest = hashlib.sha256()
        dest = (folder / name).open("xb") if folder else None
        try:
            while left:
                block = src.read(min(left, 1 << 20))
                require(block, "truncated payload")
                left -= len(block)
                before_hash = time.monotonic()
                digest.update(block)
                hash_seconds += time.monotonic() - before_hash
                if spool:
                    spool.write(block)
                    if time.monotonic() - progress >= 30:
                        timing(f"receiving-{name}", frame, int(match[1]) - left)
                        progress = time.monotonic()
                if dest:
                    dest.write(block)
            valid = digest.hexdigest().encode() == match[2]
            if spool:
                status = "ok" if valid else "failed"
                print(f"java-cd received {name} bytes={int(match[1])} sha256={status} "
                      f"hash_ms={hash_seconds * 1000:.1f} frame_ms={(time.monotonic() - frame) * 1000:.1f}",
                      file=sys.stderr, flush=True)
            require(valid, "corrupt frame")
        finally:
            if dest:
                dest.close()
    if spool:
        timing("upload-complete", start, spool.tell())
    eof = time.monotonic()
    require(not src.read(1), "extra payload")
    if spool:
        timing("eof", eof)


SIGNATURE_TTL = timedelta(minutes=60)
CLOCK_SKEW = timedelta(seconds=60)


def signature_window():
    issued = datetime.now(timezone.utc)
    return {
        "issued_at": issued.isoformat(),
        "expires_at": (issued + SIGNATURE_TTL).isoformat()
    }


def validate_window(data, current=None):
    current = current or datetime.now(timezone.utc)

    require(isinstance(data.get("issued_at"), str) and isinstance(data.get("expires_at"), str),
            "missing signature timestamps")
    try:
        issued = datetime.fromisoformat(data["issued_at"])
        expires = datetime.fromisoformat(data["expires_at"])
    except ValueError:
        raise ValueError("invalid signature timestamp") from None

    require(
        issued.utcoffset() == timedelta(0)
        and expires.utcoffset() == timedelta(0),
        "signature timestamps must use UTC"
    )
    require(
        timedelta(0) < expires - issued <= SIGNATURE_TTL,
        "invalid signature lifetime"
    )
    require(
        issued <= current + CLOCK_SKEW,
        "signature issued in the future"
    )
    require(
        current < expires,
        "deployment signature expired"
    )


def verify(folder, cd, sha, task):
    validate_ids(sha, task)
    raw = (folder / "manifest.json").read_bytes()
    subprocess.run(["/usr/bin/ssh-keygen", "-Y", "verify", "-f", str(cd / "allowed_signers"),
                    "-I", IDENTITY, "-n", NAMESPACE, "-s", str(folder / "manifest.sig")],
                   input=raw, check=True, timeout=10, stdout=subprocess.DEVNULL)
    data = json.loads(raw)
    require(raw == canonical(data), "ambiguous manifest")
    require(re.fullmatch(DIGEST, data["image_digest"]), "invalid digest")
    require(datetime.fromisoformat(data["build_time"]).tzinfo, "missing build timezone")
    validate_window(data)
    validate_identity(data, task)
    expected = dict(TARGET, repository_id=REPOSITORY_ID, **task_identity(task), commit_sha=sha,
                    deployment_id=task, build_time=data["build_time"],
                    issued_at=data["issued_at"], expires_at=data["expires_at"],
                    image_digest=data["image_digest"], approved=approved(cd),
                    files={n: checksum(folder / n) for n in ("image.pack", "allowed-versions")})
    require(data.get("approved") == expected["approved"], "approved code or template mismatch")
    require(data.get("files") == expected["files"], "signed payload mismatch")
    require(raw == canonical(expected), "manifest or destination mismatch")
    require(checksum(cd / "compose.yaml") == expected["approved"]["release-compose.yaml"],
            "active compose differs from approved template")
    versions = (folder / "allowed-versions").read_text("ascii").splitlines()
    require(versions and versions[0] == sha and all(re.fullmatch(SHA, x) for x in versions),
            "invalid ancestry")
    return data, versions


def invoke(cd, sha, task, packet):
    subprocess.run(["/usr/bin/sudo", "-k", "-n", str(cd / "deploy.sh"), sha, task],
                   stdin=packet, check=True, timeout=1200)


def receive(command, src, cd=CD, dispatch=invoke):
    match = re.fullmatch(f"submit ({SHA}) ({TASK})", command)
    require(match, "invalid SSH request")
    sha, task = match.groups()
    incoming = cd / "incoming"
    st = incoming.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid()
            and stat.S_IMODE(st.st_mode) == 0o700, "unsafe staging area")
    for name in ("system.posix_acl_access", "system.posix_acl_default"):
        try:
            os.getxattr(incoming, name, follow_symlinks=False)
        except OSError as error:
            if error.errno in (errno.ENODATA, errno.ENOTSUP, errno.EOPNOTSUPP):
                continue
            raise
        raise ValueError("extended ACL on staging area")
    stage = incoming / task
    stage.mkdir(mode=0o700)
    try:
        # Anonymous spool: no privileged traversal of a writable upload tree.
        with tempfile.TemporaryFile(dir=stage) as packet:
            start = time.monotonic()
            timing("receive-start", start)
            unpack(src, spool=packet)
            timing("receive-complete", start, packet.tell())
            packet.seek(0)
            before_dispatch = time.monotonic()
            try:
                dispatch(cd, sha, task, packet)
            finally:
                timing("dispatch-end", before_dispatch)
    finally:
        stage.rmdir()


def interrupted(*_):
    raise InterruptedError("deployment interrupted")
