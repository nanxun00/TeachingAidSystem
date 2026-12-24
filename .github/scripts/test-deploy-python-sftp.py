#!/usr/bin/env python3
"""Exercise real OpenSSH SFTP resume over loopback with disposable keys."""

import argparse
import getpass
import hashlib
import re
import select
import shlex
import socket
import struct
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def run(*args, **kwargs):
    return subprocess.run(args, timeout=120, check=True, **kwargs)


def listen():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.settimeout(10)
    return listener


def wait_for_sshd(server, port):
    for _ in range(100):
        if server.poll() is not None:
            raise RuntimeError("fixture sshd exited during startup")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("fixture sshd did not start")


def interrupt_upload(listener, upstream_port, part, threshold):
    downstream, _ = listener.accept()
    with downstream, socket.create_connection(("127.0.0.1", upstream_port), timeout=5) as upstream:
        peers = {downstream: upstream, upstream: downstream}
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if part.exists() and part.stat().st_size >= threshold:
                # Abort both TCP directions without an SSH or SFTP close handshake.
                for peer in peers:
                    peer.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                return
            ready, _, _ = select.select(peers, [], [], 0.005)
            for source in ready:
                data = source.recv(64 * 1024)
                if not data:
                    raise RuntimeError("initial connection closed before the planned reset")
                peers[source].sendall(data)
    raise RuntimeError("fixture transfer did not reach the reset threshold")


def digest(path, limit=None):
    with path.open("rb") as source:
        if limit is None:
            return hashlib.file_digest(source, "sha256").hexdigest()
        result = hashlib.sha256()
        while limit:
            block = source.read(min(limit, 1024 * 1024))
            if not block:
                raise RuntimeError("short local prefix")
            result.update(block)
            limit -= len(block)
        return result.hexdigest()


def main():
    if not __debug__:
        raise RuntimeError("run this test without Python optimization so all assertions are enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sshd", type=Path, default=Path("/usr/sbin/sshd"))
    parser.add_argument("--sftp-server", type=Path, default=Path("/usr/lib/openssh/sftp-server"))
    parser.add_argument("--sshd-session", type=Path)
    parser.add_argument("--sshd-auth", type=Path)
    args = parser.parse_args()

    threshold = 65_280_000
    with tempfile.TemporaryDirectory(prefix="python-cd-sftp-") as directory, listen() as relay:
        fixture = Path(directory)
        for identity in ("host", "client", "wrong-host"):
            run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(fixture / identity))
        (fixture / "authorized_keys").write_text("restrict " + (fixture / "client.pub").read_text())

        with listen() as reserved:
            port = reserved.getsockname()[1]
        relay_port = relay.getsockname()[1]
        sftp_log = fixture / "sftp.log"
        sftp_wrapper = fixture / "subsystem"
        sftp_wrapper.write_text(
            f"#!/bin/sh\nexec {shlex.quote(str(args.sftp_server.resolve()))} -e -l DEBUG3 2>> {sftp_log}\n"
        )
        sftp_wrapper.chmod(0o700)
        config = fixture / "sshd_config"
        user = getpass.getuser()
        config.write_text(
            f"Port {port}\nListenAddress 127.0.0.1\nHostKey {fixture / 'host'}\n"
            f"PidFile {fixture / 'pid'}\nAuthorizedKeysFile {fixture / 'authorized_keys'}\n"
            f"AllowUsers {user}\nStrictModes no\nUsePAM no\nPasswordAuthentication no\n"
            "KbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n"
            f"Subsystem sftp {sftp_wrapper}\nForceCommand {sftp_wrapper}\n"
            + (f"SshdSessionPath {args.sshd_session.resolve()}\n" if args.sshd_session else "")
            + (f"SshdAuthPath {args.sshd_auth.resolve()}\n" if args.sshd_auth else "")
        )
        for filename, identity in (("known_hosts", "host"), ("wrong_known_hosts", "wrong-host")):
            key = (fixture / f"{identity}.pub").read_text()
            (fixture / filename).write_text(
                f"[127.0.0.1]:{port} {key}[127.0.0.1]:{relay_port} {key}"
            )

        source = fixture / "image.tar.gz"
        # Incompressible data keeps the test representative of a compressed image.
        with source.open("wb") as stream:
            with open("/dev/urandom", "rb") as random:
                for _ in range(262):
                    stream.write(random.read(1024 * 1024))
        expected = digest(source)

        def transfer(destination, ssh_port, *, rate=None, wrong_host=False):
            known_hosts = fixture / ("wrong_known_hosts" if wrong_host else "known_hosts")
            options = [
                "-F", "/dev/null", "-b", "-", "-i", str(fixture / "client"), "-P", str(ssh_port),
                "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ConnectTimeout=5",
                "-o", "StrictHostKeyChecking=yes", "-o", "GlobalKnownHostsFile=/dev/null",
                "-o", f"UserKnownHostsFile={known_hosts}",
            ]
            if rate:
                options.extend(("-l", str(rate)))
            return subprocess.run(
                ["sftp", *options, f"{user}@127.0.0.1"],
                input=f'reput "{source}" "{destination}"\n', text=True,
                capture_output=True, timeout=110,
            )

        log = fixture / "sshd.log"
        with log.open("wb") as errors:
            server = subprocess.Popen(
                [str(args.sshd.resolve()), "-D", "-e", "-f", str(config)], stderr=errors
            )
            try:
                wait_for_sshd(server, port)
                normal = fixture / "normal.part"
                normal.touch()
                rejected = transfer(normal, port, wrong_host=True)
                assert rejected.returncode and "Host key verification failed" in rejected.stderr
                assert normal.stat().st_size == 0
                first = transfer(normal, port)
                assert first.returncode == 0, first.stderr
                assert digest(normal) == expected
                normal.unlink()

                part = fixture / "interrupted.part"
                part.touch()
                with ThreadPoolExecutor(max_workers=1) as worker:
                    reset = worker.submit(interrupt_upload, relay, port, part, threshold)
                    interrupted = transfer(part, relay_port, rate=32768)
                    reset.result()
                assert interrupted.returncode != 0, "reset did not interrupt SFTP"
                # sshd may deliver briefly buffered writes after the TCP reset.
                previous_size = -1
                for _ in range(100):
                    offset = part.stat().st_size
                    if offset == previous_size:
                        break
                    previous_size = offset
                    time.sleep(0.05)
                assert threshold <= offset <= threshold + 2 * 1024 * 1024, offset
                assert digest(part) == digest(source, offset)

                log_position = sftp_log.stat().st_size
                resumed = transfer(part, port)
                assert resumed.returncode == 0, resumed.stderr
                # Count only writes from the second SFTP session.
                with sftp_log.open("rb") as stream:
                    stream.seek(log_position)
                    trace = stream.read().decode()
                writes = re.findall(r"write \"[^\"]+\" \(handle \d+\) off (\d+) len (\d+)", trace)
                assert writes, trace[-1800:]
                first_offset = int(writes[0][0])
                transferred = sum(int(length) for _, length in writes)
                assert first_offset == offset, (first_offset, offset)
                assert transferred == source.stat().st_size - offset
                assert digest(part) == expected
                print("PASS normal upload and wrong host key rejection")
                print(f"PASS TCP reset; retained={offset} first_resume_write={first_offset} "
                      f"resumed_bytes={transferred} total={source.stat().st_size} sha256={expected}")
            except (AssertionError, RuntimeError):
                print(log.read_text()[-4000:])
                raise
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    main()
