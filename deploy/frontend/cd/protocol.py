"""Pinned Vue deployment wire format. Shared by the runner and both trust boundaries."""
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

IMAGE = "ghcr.io/nanxun00/teaching-aid-vue"
SOURCE = "https://github.com/nanxun00/TeachingAidSystem"
NAMESPACE = "teaching-aid-vue-deploy"
IDENTITY = "vue-deploy"
SHA = r"[0-9a-f]{40}"
DIGEST = r"sha256:[0-9a-f]{64}"
TASK = r"gha-[1-9][0-9]{0,19}-[1-9][0-9]{0,9}"
CD = Path("/opt/teaching-aid/frontend/cd")
HEADER = b"TAV1 4\n"
LIMITS = {"manifest.json": 16384, "manifest.sig": 4096, "allowed-versions": 8 << 20,
          "image.tar.gz": 128 << 20}
CODE = ("deploy.sh", "engine.py", "protocol.py", "image.py", "receive", "gateway.locations.conf")
TARGET = dict(protocol_version=1, project="TeachingAidSystem", service="frontend",
              environment="production", image=IMAGE, architecture="linux/amd64")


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


def send(folder, out):
    out.write(HEADER)
    for name, limit in LIMITS.items():
        path = folder / name
        size = path.stat().st_size
        require(0 < size <= limit and not path.is_symlink(), "invalid input")
        out.write(f"{name} {size} {checksum(path)}\n".encode())
        with path.open("rb") as src:
            shutil.copyfileobj(src, out, 1 << 20)


def unpack(src, folder=None, spool=None):
    """Only server-defined names. The SSH account can pass bytes, never a pathname, to root."""
    def read_line():
        line = src.readline(160)
        if spool:
            spool.write(line)
        return line

    require(read_line() == HEADER, "invalid protocol or count")
    for name, limit in LIMITS.items():
        match = re.fullmatch(re.escape(name.encode()) + rb" ([1-9][0-9]{0,9}) ([a-f0-9]{64})\n", read_line())
        require(match and int(match[1]) <= limit, "bad filename, order or size")
        left = int(match[1])
        digest = hashlib.sha256()
        dest = (folder / name).open("xb") if folder else None
        try:
            while left:
                block = src.read(min(left, 1 << 20))
                require(block, "truncated payload")
                left -= len(block)
                digest.update(block)
                if spool:
                    spool.write(block)
                if dest:
                    dest.write(block)
            require(digest.hexdigest().encode() == match[2], "corrupt frame")
        finally:
            if dest:
                dest.close()
    require(not src.read(1), "extra payload")


def verify(folder, cd, sha, task):
    validate_ids(sha, task)
    raw = (folder / "manifest.json").read_bytes()
    subprocess.run(["/usr/bin/ssh-keygen", "-Y", "verify", "-f", str(cd / "allowed_signers"),
                    "-I", IDENTITY, "-n", NAMESPACE, "-s", str(folder / "manifest.sig")],
                   input=raw, check=True, timeout=10, stdout=subprocess.DEVNULL)
    data = json.loads(raw)
    require(raw == canonical(data), "ambiguous manifest")
    require(re.fullmatch(DIGEST, data["image_digest"]), "invalid digest")
    issued = datetime.fromisoformat(data["issued_at"])
    require(issued.tzinfo is not None, "missing issue timezone")
    age = datetime.now(timezone.utc) - issued
    require(-timedelta(minutes=2) <= age <= timedelta(minutes=45), "expired or future delivery")
    require(re.fullmatch(r"[a-f0-9]{64}", data["configuration"]), "invalid public configuration hash")
    expected = dict(TARGET, commit_sha=sha, deployment_id=task, issued_at=data["issued_at"], configuration=data["configuration"],
                    image_digest=data["image_digest"], approved=approved(cd),
                    files={n: checksum(folder / n) for n in ("image.tar.gz", "allowed-versions")})
    require(raw == canonical(expected), "manifest, destination, approved code or payload mismatch")
    require(checksum(cd / "compose.yaml") == expected["approved"]["release-compose.yaml"],
            "active compose differs from approved template")
    versions = (folder / "allowed-versions").read_text("ascii").splitlines()
    require(versions and versions[0] == sha and len(versions) == len(set(versions)) and all(re.fullmatch(SHA, x) for x in versions),
            "invalid ancestry")
    return data, versions


def invoke(cd, sha, task, packet):
    subprocess.run(["/usr/bin/sudo", "-n", str(cd / "deploy.sh"), sha, task],
                   stdin=packet, check=True, timeout=1200)


def receive(command, src, cd=CD, dispatch=invoke):
    match = re.fullmatch(f"submit ({SHA}) ({TASK})", command)
    require(match, "invalid SSH request")
    sha, task = match.groups()
    incoming = cd / "incoming"
    # Lock the directory itself before reserving disk, including before sudo.
    fd = os.open(incoming, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid()
                and not st.st_mode & 0o077, "unsafe staging area")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Anonymous spool: the privileged process receives only a file descriptor.
        with tempfile.TemporaryFile(dir=incoming) as packet:
            unpack(src, spool=packet)
            packet.seek(0)
            dispatch(cd, sha, task, packet)
    finally:
        os.close(fd)


def interrupted(*_):
    raise InterruptedError("deployment interrupted")
