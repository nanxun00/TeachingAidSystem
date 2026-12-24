#!/usr/bin/env python3
"""Run the Runner and original deploy.sh through loopback OpenSSH without privilege.

No system sudo policy, Docker daemon, registry, GitHub remote or production secrets.
The fixture remaps just cd_dir in a disposable copy of the current Runner.
"""

import argparse
import ctypes
import errno
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
import platform
import pwd
import re
import select
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(".github/scripts/deploy-python.sh")
VERSION = Path(".github/scripts/check-version.sh")
ASSETS = [Path("deploy/python-service") / name for name in ("deploy.sh", "compose.yaml")]
META = ["SHA256SUMS", "SHA256SUMS.sig", "compose.yaml", "deploy.sh", "allowed-versions"]
THRESHOLD = 65_280_000
LOOPBACK = "127.0.0.1"


def load_fixture():
    spec = importlib.util.spec_from_file_location("sftp_fixture", Path(__file__).with_name("test-deploy-python-sftp.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def log_event(base, event, **fields):
    with (base / "events").open("a") as stream:
        print(json.dumps(dict(event=event, time=time.monotonic(), **fields)), file=stream)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def image_id(tag):
    return "sha256:" + hashlib.sha256(tag.encode()).hexdigest()


def version_record(tag):
    return f"PYTHON_IMAGE_TAG={tag}\nPYTHON_IMAGE_ID={image_id(tag)}\n"


def service_double(base, command, args):
    """Only Docker and curl are simulated. No calls to a daemon or HTTP service."""
    mode, sha, _, _, _ = json.loads((base / "case").read_text())
    current = (base / "current").read_text()
    if command == "curl":
        check(args[-1] == "http://127.0.0.1:18000/health", "unexpected health URL")
        log_event(base, "healthy", tag=current)
        print("200")
        return
    check(args[:2] == ["--host", "unix:///var/run/docker.sock"], "unexpected docker flags")
    args = args[2:]
    if args == ["info"] or args[:2] == ["container", "ls"]:
        return
    if args[:2] == ["image", "inspect"]:
        print(image_id(args[-1].split(":")[-1]))
    elif args[:2] == ["image", "load"]:
        check(sha256(Path(args[-1])) == (base / "digest").read_text(), "wrong loaded archive")
        log_event(base, "verified")
    elif args[0] == "compose":
        tag = os.environ["PYTHON_IMAGE_TAG"]
        if "config" in args:
            print(json.dumps({"services": {"python": {
                "image": f"ghcr.io/nanxun00/teaching-aid-python:{tag}",
                "container_name": "teaching-aid-python", "pull_policy": "never",
                "init": True, "restart": "unless-stopped",
                "ports": [{"host_ip": "127.0.0.1", "published": "18000", "target": 8000}],
            }}}))
        else:
            check("up" in args and "--no-deps" in args, "unexpected compose call")
            log_event(base, "apply", tag=tag)
            (base / "current").write_text(tag)
    elif args[0] == "inspect":
        if mode in ("health-fail", "health-cleanup-fail") and current == sha:
            log_event(base, "health-failed")
            print(image_id(current), "running unhealthy")
        else:
            print(image_id(current), "running healthy")
    else:
        raise RuntimeError("unrecognized fixture service command")


def restricted_entry(base, stage, sha, archive, mode):
    """Dispatch one approved sudo command without OS elevation or a Docker socket."""
    log_event(base, "entry", uid=os.getuid())
    if mode == "late-tamper":
        with (stage / archive).open("r+b") as stream:
            byte = stream.read(1)
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
    cd = base / "cd"
    with (cd / "deploy.lock").open("r") as lock:
        if mode == "busy-lock":
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = subprocess.run(
            ["/bin/bash", str(cd / "deploy.sh"), sha, stage.name],
            env={"PATH": str(base / "bin"), "HOME": str(base)}, cwd=cd,
            text=True, capture_output=True, timeout=90,
        )
    output = result.stdout + result.stderr
    if result.returncode:
        if "signature or checksum verification" in output:
            log_event(base, "rejected")
        if "Rollback verified for" in output:
            log_event(base, "rollback")
        if "deploy.lock: Permission denied" in output:
            log_event(base, "lock-denied")
        if "Another Python deployment holds" in output:
            log_event(base, "busy")
        if "not an ancestor" in output:
            log_event(base, "diverged")
        return result.returncode
    check((cd / "image.env").read_text() == version_record(sha), "version was not recorded")
    log_event(base, "published")
    if mode == "lost-response":
        (base / "drop-response").touch()
        time.sleep(1)
    return 0


def receive(base):
    """ForceCommand for a single disposable identity, bound to this test task."""
    mode, sha, upload, size, subsystem = json.loads((base / "case").read_text())
    cd = base / "cd"
    stage = cd / "incoming" / upload
    archive = f"image-{sha}.tar.gz"
    part = stage / (archive + ".part")
    command = os.environ["SSH_ORIGINAL_COMMAND"]
    if command == subsystem:
        event = "sftp"
        if part.exists() and part.stat().st_size == size:
            event = "metadata"
        log_event(base, event + "-start")
        with (base / "sftp.log").open("ab") as trace:
            status = subprocess.call([subsystem, "-e", "-l", "DEBUG3"], stderr=trace)
        log_event(base, event + "-end", status=status)
        return status

    if command == f"sudo -n '{cd}/deploy.sh' '{sha}' '{upload}'":
        return restricted_entry(base, stage, sha, archive, mode)
    if command == f"mkdir -m 700 -- '{stage}'":
        log_event(base, "claim")
    elif command == f"rm -rf -- '{stage}'":
        log_event(base, "cleanup")
        if mode in ("cleanup-fail", "health-cleanup-fail"):
            return 55
    elif command in [f"bash -s -- '{stage}' '{archive}' '{size}' '{op}'" for op in ("probe", "reset")]:
        length = part.stat().st_size if part.exists() else 0
        start = time.monotonic()
        result = subprocess.run(["bash", "-c", command], stdout=subprocess.PIPE, timeout=45)
        log_event(base, "probe", length=length, seconds=time.monotonic() - start)
        sys.stdout.buffer.write(result.stdout)
        return result.returncode
    elif command == f"cd -- '{stage}' && sha256sum -- {' '.join(META)}":
        check(all((stage / name).is_file() for name in META), "incomplete metadata")
        log_event(base, "five-files")
        if mode == "missing-metadata":
            (stage / "allowed-versions").unlink()
        if mode == "metadata-tamper":
            (stage / "compose.yaml").write_bytes(b"corrupt")
        if mode == "archive-tamper":
            with part.open("r+b") as stream:
                byte = stream.read(1)
                stream.seek(0)
                stream.write(bytes([byte[0] ^ 1]))
        if mode == "collision":
            (stage / archive).write_bytes(b"existing")
    elif command == f"python3 -IBS - '{stage}' '{archive}' '{size}' '{(base / 'digest').read_text()}'":
        log_event(base, "promote")
        status = subprocess.call(["bash", "-c", command], env=dict(os.environ, PATH=f"{base}/bin:/usr/bin:/bin"))
        if mode == "collision":
            check((stage / archive).read_bytes() == b"existing" and part.exists(), "archive overwritten")
            log_event(base, "collision-preserved")
        if status == 0:
            check(not part.exists() and (stage / archive).is_file(), "archive promotion failed")
            log_event(base, "promoted")
        return status
    else:
        log_event(base, "denied")
        return 64
    start = time.monotonic()
    status = subprocess.call(["bash", "-c", command])
    if command.startswith("cd -- "):
        log_event(base, "metadata-check", seconds=time.monotonic() - start, status=status)
    return status


class Relay:
    """TCP-only proxy. It can cut one upload or discard a deployment response."""

    def __init__(self, listener, port, base):
        self.listener = listener
        self.listener.settimeout(0.1)
        self.port = port
        self.base = base
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.error = None

    def serve(self):
        try:
            while not self.stop.is_set():
                try:
                    client, _ = self.listener.accept()
                except TimeoutError:
                    continue
                with client, socket.create_connection((LOOPBACK, self.port), timeout=5) as server:
                    peers = {client: server, server: client}
                    while not self.stop.is_set():
                        cutoff = self.base / "reset-upload"
                        lost = self.base / "drop-response"
                        if lost.exists() or (cutoff.exists() and Path(cutoff.read_text()).exists() and Path(cutoff.read_text()).stat().st_size >= THRESHOLD):
                            flag = lost if lost.exists() else cutoff
                            log_event(self.base, flag.name)
                            flag.unlink()
                            for peer in peers:
                                peer.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                            break
                        ready, _, _ = select.select(peers, [], [], 0.01)
                        if not ready:
                            continue
                        peer = ready[0]
                        try:
                            data = peer.recv(32768)
                            if not data:
                                break
                            peers[peer].sendall(data)
                        except (BrokenPipeError, ConnectionResetError):
                            break
        except Exception as exc:
            self.error = exc

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=6)
        check(not self.thread.is_alive(), "relay did not stop")
        if self.error:
            raise self.error


def rename_probe(directory):
    source, dest = directory / "test.part", directory / "test.final"
    source.write_bytes(b"candidate")
    dest.write_bytes(b"old")
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    check(rename(-100, bytes(source), -100, bytes(dest), 1) == -1 and ctypes.get_errno() == errno.EEXIST,
          "RENAME_NOREPLACE did not reject collision")
    check(dest.read_bytes() == b"old" and source.read_bytes() == b"candidate", "collision changed content")
    dest.unlink()
    check(rename(-100, bytes(source), -100, bytes(dest), 1) == 0 and dest.read_bytes() == b"candidate",
          "RENAME_NOREPLACE failed")
    print("PASS renameat2 success + EEXIST, fs =", subprocess.check_output(
        ["findmnt", "-no", "FSTYPE", "-T", str(directory)], text=True).strip())


def prepare_repo(base):
    repo = base / "repo"
    repo.mkdir()
    for path in (SCRIPT, VERSION, *ASSETS):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, repo / path)
    runner = (repo / SCRIPT).read_text()
    line = "cd_dir=/opt/teaching-aid/python-service/cd\n"
    check(runner.count(line) == 1, "review the fixture staging root")
    (repo / SCRIPT).write_text(runner.replace(line, f"cd_dir={base}/cd\n"))

    git_env = {"PATH": "/usr/bin:/bin", "HOME": str(base), "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file"}

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, env=git_env, text=True).strip()

    git("init", "-q", "--initial-branch=main")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "fixture")
    git("remote", "add", "origin", str(repo))
    git("commit", "-q", "--allow-empty", "-m", "previous")
    old = git("rev-parse", "HEAD")
    git("add", "--", str(SCRIPT), str(VERSION), *(str(path) for path in ASSETS))
    git("commit", "-q", "-m", "candidate")
    return repo, old, git("rev-parse", "HEAD")


def exercise(base, args, port, user):
    repo, old, sha = prepare_repo(base)
    cd = base / "cd"
    (cd / "incoming").mkdir(parents=True)
    (cd / "target").write_text("test-project\npython\n")
    shutil.copyfile(base / "allowed_signers", cd / "allowed_signers")
    shutil.copyfile(repo / ASSETS[0], cd / "deploy.sh")
    shutil.copyfile(repo / ASSETS[1], cd / "release-compose.yaml")
    shutil.copyfile(repo / ASSETS[1], cd / "compose.yaml")
    (base / "runner").mkdir()
    # Use a closed PATH: no fallback to installed host docker, curl or sudo.
    tools = base / "bin"
    tools.mkdir()
    for name in "bash cat cmp cp dirname flock grep gzip mktemp mv rm sha256sum ssh-keygen timeout".split():
        (tools / name).symlink_to(Path("/usr/bin") / name)
    (tools / "python3").symlink_to(sys.executable)
    for command in ("docker", "curl"):
        binary = tools / command
        binary.write_text(f'#!/bin/sh\nexec {sys.executable} -IBS {Path(__file__).resolve()} --double {base} {command} "$@"\n')
        binary.chmod(0o700)
    env = dict(PATH="/usr/bin:/bin", HOME=str(base), GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
               RUNNER_TEMP=str(base / "runner"), IMAGE_SHA=sha, GITHUB_RUN_ID="101",
               DEPLOY_HOST=LOOPBACK, DEPLOY_USER=user, DEPLOY_PORT=str(port),
               DEPLOY_KNOWN_HOSTS=(base / "known_hosts").read_text(), PYTHON_UPLOAD_BUDGET_SECONDS="1200")
    big = base / "large.gz"
    with gzip.open(big, "wb", compresslevel=1) as stream, open("/dev/urandom", "rb") as random:
        for _ in range(262):
            stream.write(random.read(1024 * 1024))
    big_hash = sha256(big)
    for attempt, mode in enumerate((
        "normal", "resume", "missing-metadata", "metadata-tamper", "archive-tamper", "collision", "wrong-signer",
        "late-tamper", "lock-denied", "busy-lock", "diverged", "health-fail", "health-cleanup-fail", "cleanup-fail", "lost-response", "stale",
    ), 1):
        upload = f"gha-101-{attempt}"
        stage = base / "cd/incoming" / upload
        previous = "f" * 40 if mode == "diverged" else old
        (base / "current").write_text(previous)
        (cd / "image.env").write_text(version_record(previous))
        if not (cd / "deploy.lock").exists():
            (cd / "deploy.lock").touch()
        (cd / "deploy.lock").chmod(0o400 if mode == "lock-denied" else 0o600)
        (base / "events").write_text("")
        (base / "sftp.log").write_text("")
        archive = base / "runner" / f"image-{sha}.tar.gz"
        if mode in ("normal", "resume"):
            shutil.copyfile(big, archive)
            expected = big_hash
        else:
            with gzip.open(archive, "wb") as stream:
                stream.write(b"small test file")
            expected = sha256(archive)
        size = archive.stat().st_size
        (base / "digest").write_text(expected)
        (base / "case").write_text(json.dumps([mode, sha, upload, size, str(args.sftp_server.resolve())]))
        if mode == "normal":
            for identity, status in (("unauthorized", 255), ("client", 64)):
                denied = subprocess.run(
                    ["ssh", "-F", "/dev/null", "-i", str(base / identity), "-p", str(port),
                     "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
                     "-o", "GlobalKnownHostsFile=/dev/null", "-o", f"UserKnownHostsFile={base / 'known_hosts'}",
                     f"{user}@127.0.0.1", f"sudo -n '{base / 'cd/deploy.sh'}' '{sha}' '{upload}' extra"],
                    env=env, timeout=10, capture_output=True,
                )
                check(denied.returncode == status, "invalid identity or unexpected arguments accepted")
                if identity == "unauthorized":
                    check(b"Permission denied" in denied.stderr, "unregistered identity was not refused")
            check([json.loads(line)["event"] for line in (base / "events").read_text().splitlines()] == ["denied"],
                  "unauthorized command reached deployment")
            print("PASS unknown SSH identity and extra sudo argument denied", flush=True)
            (base / "events").write_text("")
        if mode == "resume":
            (base / "reset-upload").write_text(str(stage / (archive.name + ".part")))
        if mode == "stale":
            (repo / ASSETS[0]).write_text("# synthetic superseding change\n")
            subprocess.run(["git", "commit", "-qam", "superseding release"], check=True, cwd=repo, env=env)
        key = "wrong" if mode == "wrong-signer" else "client"
        start = time.monotonic()
        # Only the generated fixture identity is supplied to the disposable Runner.
        result = subprocess.run(
            ["bash", "-c", 'export DEPLOY_SSH_PRIVATE_KEY="$(<"$1")"; exec bash "$2"', "fixture",
             str(base / key), str(SCRIPT)], cwd=repo,
            env=dict(env, GITHUB_RUN_ATTEMPT=str(attempt)), text=True, capture_output=True, timeout=180,
        )
        elapsed = time.monotonic() - start
        events = [json.loads(line) for line in (base / "events").read_text().splitlines()]
        names = [event["event"] for event in events]
        output = result.stdout + result.stderr
        calls = names.count("entry")
        published = names.count("published")
        print(f"{mode} exit={result.returncode} entry={calls} published={published} elapsed={elapsed:.3f}s",
              flush=True)
        check(calls <= 1 and published <= 1, "deployment request repeated")
        check(not published or "verified" in names, "published without verification")
        check((published == 1) == (mode in ("normal", "resume", "cleanup-fail", "lost-response")),
              "unexpected publication")
        check(not calls or ("promoted" in names and "five-files" in names), "deployment before upload")
        check(not calls or next(e["uid"] for e in events if e["event"] == "entry") == os.getuid(),
              "fixture should run unprivileged")
        check("denied" not in names, "unexpected SSH request")
        if mode in ("normal", "resume"):
            check(result.returncode == 0 and calls == published == 1, output[-1200:])
            check(names.index("claim") < names.index("five-files") < names.index("promoted")
                  < names.index("entry") < names.index("verified") < names.index("published"), names)
            trace = (base / "sftp.log").read_text()
            for filename in META:
                check(filename in trace, f"no SFTP trace for {filename}")
            timings = [e for e in events if e["event"] == "probe" and e["length"] == size]
            active = sum(e["time"] for e in events if e["event"] == "sftp-end") - sum(
                e["time"] for e in events if e["event"] == "sftp-start")
            check(active > 0, "no measured SFTP transfer")
            duration = next(e["time"] for e in events if e["event"] == "metadata-start") - next(
                e["time"] for e in events if e["event"] == "sftp-start")
            meta = next(e["seconds"] for e in events if e["event"] == "metadata-check")
            print(f"  metadata_check_s={meta:.4f} archive={size} active_s={active:.3f} active_MiB_s={size/active/2**20:.2f} effective_MiB_s={size / duration / 2**20:.2f} "
                  f"archive_probe_s={timings[-1]['seconds']:.3f} sha256={expected}", flush=True)
            if mode == "resume":
                check("reset-upload" in names, "no TCP reset")
                match = re.search(r"attempt 2/4, offset=(\d+)", output)
                check(match and int(match[1]) >= THRESHOLD, "no verified resume offset")
                offset = int(match[1])
                writes = re.findall(r'write "[^"]+\.part" \(handle \d+\) off (\d+) len (\d+)', trace)
                check(writes and int(writes[0][0]) == 0, "first write was not at offset zero")
                # The third session is scp metadata. The second is reput after TCP reset.
                sessions = trace.split("session opened for local user")
                check(len(sessions) == 4, "unexpected number of SFTP sessions")
                resumed = re.findall(r'write "[^"]+\.part" \(handle \d+\) off (\d+) len (\d+)', sessions[2])
                check(resumed and int(resumed[0][0]) == offset, "wrong first resumed write")
                check(sum(int(n) for _, n in resumed) == size - offset, "unexpected retransmission")
                check(sum(int(length) for _, length in writes) == size, "archive rewritten")
                print(f"  TCP reset; resumed_bytes={size - offset} verified_resume_offset={offset}", flush=True)
        elif mode == "stale":
            check(result.returncode == 0 and not calls and "superseded" in output, "stale candidate deployed")
        elif mode in ("missing-metadata", "metadata-tamper", "archive-tamper", "collision"):
            check(result.returncode != 0 and not calls, "unverified transfer was admitted")
            check(("collision-preserved" in names) == (mode == "collision"), names)
        elif mode in ("wrong-signer", "late-tamper"):
            check(result.returncode == 1 and calls == 1 and "rejected" in names, "verification bypassed")
        elif mode in ("health-fail", "health-cleanup-fail"):
            check(result.returncode == 1 and calls == 1 and "health-failed" in names, "wrong failure result")
            check("rollback" in names and [e["tag"] for e in events if e["event"] == "apply"] == [sha, old]
                  and any(e["event"] == "healthy" and e["tag"] == old for e in events),
                  "previous version was not restored and checked")
        elif mode == "lock-denied":
            check(calls == 1 and result.returncode == 1 and "lock-denied" in names
                  and "verified" not in names and "busy" not in names, "lock permission error misclassified")
        elif mode in ("busy-lock", "diverged"):
            check(calls == 1 and result.returncode == 1 and "verified" not in names
                  and ("busy" if mode == "busy-lock" else "diverged") in names, "lock or ancestry bypass")
        elif mode == "lost-response":
            check(result.returncode == 255 and calls == published == 1 and stage.is_dir()
                  and "cleanup" not in names and f"UNKNOWN run=101 attempt={attempt} sha={sha}" in output,
                  "ambiguous delivery was replayed or cleared")
        else:
            check(result.returncode == 0 and calls == published == 1, "cleanup masked success")
        check(("Could not remove the remote staging directory" in output) ==
              (mode in ("cleanup-fail", "health-cleanup-fail")), "unexpected cleanup outcome")
        final = sha if published else previous
        check((base / "current").read_text() == final and (cd / "image.env").read_text() == version_record(final),
              "formal version or rollback ID changed")
        check(names.count("verified") <= 1 and names.count("apply") == (
            2 if "health-failed" in names else published), "unexpected service update")
        check(stage.exists() == (mode in ("lost-response", "health-cleanup-fail", "cleanup-fail")),
              "incorrect staging retention")
        check(not any((base / "runner").iterdir()), "local Runner residue")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sshd", type=Path, default=Path("/usr/sbin/sshd"))
    parser.add_argument("--sftp-server", type=Path, default=Path("/usr/lib/openssh/sftp-server"))
    parser.add_argument("--sshd-session", type=Path)
    parser.add_argument("--sshd-auth", type=Path)
    parser.add_argument("--scratch", type=Path, default=Path("/var/tmp"))
    args = parser.parse_args()
    check(os.getuid() != 0, "run as a non-root local test account")
    openssh = load_fixture()
    print(platform.release(), platform.python_version(), platform.libc_ver(), flush=True)
    check(args.sftp_server.is_file() and args.sshd.is_file(), "missing OpenSSH fixture binaries")
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix=".python-cd-e2e-", dir=args.scratch.resolve()) as path:
        base = Path(path)
        check(re.fullmatch(r"[a-zA-Z0-9_./-]+", path), "fixture path requires a simple directory")
        rename_probe(base)
        for name in ("host", "client", "wrong", "unauthorized"):
            openssh.run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(base / name))
        (base / "authorized_keys").write_text(
            "".join("restrict " + (base / f"{name}.pub").read_text() for name in ("client", "wrong"))
        )
        (base / "allowed_signers").write_text(
            'python-deploy namespaces="teaching-aid-python-deploy" ' + (base / "client.pub").read_text()
        )
        with openssh.listen() as reserved:
            port = reserved.getsockname()[1]
        user = pwd.getpwuid(os.getuid()).pw_name
        wrapper = base / "receive"
        wrapper.write_text(f'#!/bin/sh\nexec {sys.executable} -IBS {Path(__file__).resolve()} --receive {base}\n')
        wrapper.chmod(0o700)
        config = base / "sshd_config"
        config.write_text(
            f"Port {port}\nListenAddress {LOOPBACK}\nHostKey {base / 'host'}\n"
            f"PidFile {base / 'pid'}\nAuthorizedKeysFile {base / 'authorized_keys'}\n"
            f"AllowUsers {user}\nStrictModes no\nUsePAM no\nPasswordAuthentication no\n"
            "KbdInteractiveAuthentication no\nAuthenticationMethods publickey\n"
            f"Subsystem sftp {args.sftp_server.resolve()}\nForceCommand {wrapper}\n"
            + (f"SshdSessionPath {args.sshd_session.resolve()}\n" if args.sshd_session else "")
            + (f"SshdAuthPath {args.sshd_auth.resolve()}\n" if args.sshd_auth else "")
        )
        with openssh.listen() as relay:
            relay_port = relay.getsockname()[1]
            (base / "known_hosts").write_text(f"[{LOOPBACK}]:{relay_port} " + (base / "host.pub").read_text())
            with (base / "sshd.log").open("wb") as log:
                server = subprocess.Popen([str(args.sshd.resolve()), "-D", "-e", "-f", str(config)], stderr=log)
                try:
                    openssh.wait_for_sshd(server, port)
                    with Relay(relay, port, base):
                        exercise(base, args, relay_port, user)
                finally:
                    server.terminate()
                    server.wait(timeout=10)
    print(f"PASS all isolated cases, suite elapsed={time.monotonic() - started:.3f}s")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--double":
        service_double(Path(sys.argv[2]), sys.argv[3], sys.argv[4:])
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--receive":
        sys.exit(receive(Path(sys.argv[2])))
    main()
