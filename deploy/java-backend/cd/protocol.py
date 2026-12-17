"""Pinned Java deployment wire format. Shared by the runner and both trust boundaries."""
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

IMAGE = "ghcr.io/nanxun00/teaching-aid-java"
SOURCE = "https://github.com/nanxun00/TeachingAidSystem"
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
TARGET = dict(protocol_version=1, project="TeachingAidSystem", service="java-backend",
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
    require(datetime.fromisoformat(data["build_time"]).tzinfo, "missing build timezone")
    expected = dict(TARGET, commit_sha=sha, deployment_id=task, build_time=data["build_time"],
                    image_digest=data["image_digest"], approved=approved(cd),
                    files={n: checksum(folder / n) for n in ("image.pack", "allowed-versions")})
    require(raw == canonical(expected), "manifest, destination, approved code or payload mismatch")
    require(checksum(cd / "compose.yaml") == expected["approved"]["release-compose.yaml"],
            "active compose differs from approved template")
    versions = (folder / "allowed-versions").read_text("ascii").splitlines()
    require(versions and versions[0] == sha and all(re.fullmatch(SHA, x) for x in versions),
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
    require(stat.S_ISDIR(incoming.lstat().st_mode) and incoming.stat().st_uid == os.getuid()
            and not incoming.stat().st_mode & 0o077, "unsafe staging area")
    stage = incoming / task
    stage.mkdir(mode=0o700)
    try:
        # Anonymous spool: no privileged traversal of a writable upload tree.
        with tempfile.TemporaryFile(dir=stage) as packet:
            unpack(src, spool=packet)
            packet.seek(0)
            dispatch(cd, sha, task, packet)
    finally:
        stage.rmdir()


def interrupted(*_):
    raise InterruptedError("deployment interrupted")
