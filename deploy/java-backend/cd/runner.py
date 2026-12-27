"""Trusted runner only. Separate processes for export, signing and SSH."""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

from image import TYPES, digest, pack
from protocol import (DIGEST, IMAGE, NAMESPACE, REPOSITORY, REPOSITORY_ID, TARGET, approved,
                      canonical, checksum, require, send, task_identity, timing, validate_ids)

HERE = Path(__file__).resolve().parent
PACKAGE = IMAGE.split("/", 1)[1]


class RegistryRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(newurl.startswith("https://"), "insecure registry redirect")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected:
            redirected.remove_header("Authorization")
        return redirected


def prepare(folder, sha, task, expected, actor, password, repository_id=REPOSITORY_ID):
    validate_ids(sha, task)
    require(re.fullmatch(DIGEST, expected), "missing published digest")
    auth = base64.b64encode(f"{actor}:{password}".encode()).decode()
    client = build_opener(RegistryRedirect)
    request = Request(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{PACKAGE}:pull",
                      headers={"Authorization": f"Basic {auth}"})
    with client.open(request, timeout=30) as response:
        token = json.load(response)["token"]

    def get(path):
        req = Request(f"https://ghcr.io/v2/{PACKAGE}/{path}",
                      headers={"Accept": ", ".join(TYPES) if path.startswith("manifests/") else "*/*"})
        req.add_unredirected_header("Authorization", f"Bearer {token}")
        return client.open(req, timeout=90)

    folder.mkdir(mode=0o700)
    with get("manifests/" + sha) as response:
        raw = response.read((1 << 20) + 1)
        require(digest(raw) == expected == response.headers.get("Docker-Content-Digest"),
                "SHA tag no longer matches publication")
    created = pack(folder / "image.pack", raw, expected, sha, lambda d: get("blobs/" + d))
    with (folder / "allowed-versions").open("xb") as out:
        subprocess.run(["git", "rev-list", sha], stdout=out, check=True)
    write_manifest(folder, sha, task, expected, created, repository_id)


def write_manifest(folder, sha, task, expected, created, repository_id=REPOSITORY_ID):
    from protocol import signature_window
    meta = dict(TARGET, repository_id=repository_id, **task_identity(task), commit_sha=sha,
                deployment_id=task, image_digest=expected, build_time=created, **signature_window(),
                approved=approved(HERE, HERE.parent / "compose.yaml"),
                files={n: checksum(folder / n) for n in ("image.pack", "allowed-versions")})
    (folder / "manifest.json").write_bytes(canonical(meta))


@contextmanager
def identity(secret):
    with tempfile.TemporaryDirectory() as tmp:
        key = Path(tmp) / "id"
        key.touch(mode=0o600)
        key.write_text(secret.removeprefix("\ufeff").replace("\r", "").rstrip() + "\n")
        pub = subprocess.check_output(["ssh-keygen", "-y", "-P", "", "-f", str(key)],
                                      stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL).split()
        require(pub[0] == b"ssh-ed25519", "Ed25519 identity required")
        yield key, hashlib.sha256(base64.b64decode(pub[1])).hexdigest()


class SigningError(Exception):
    """Only fixed, non-sensitive messages may cross the CLI boundary."""


def sign(folder, secret):
    if not secret.strip():
        raise SigningError("JAVA_DEPLOY_SIGNING_PRIVATE_KEY missing or empty")
    with identity(secret) as (key, fingerprint):
        with (folder / "manifest.sig").open("xb") as sig:
            subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
                           input=(folder / "manifest.json").read_bytes(), stdout=sig,
                           stderr=subprocess.DEVNULL, check=True)
        (folder / "signing.fp").write_text(fingerprint)


def deliver(folder, sha, task, expected, host, port, user, known, secret):
    validate_ids(sha, task)
    require(re.fullmatch(r"[a-zA-Z0-9:][a-zA-Z0-9.:-]*", host) and user == "hit"
            and re.fullmatch("[1-9][0-9]{0,4}", port) and int(port) <= 65535, "invalid SSH endpoint")
    with identity(secret) as (key, fingerprint):
        require(fingerprint != (folder / "signing.fp").read_text(), "SSH and signing keys coincide")
        hosts = key.parent / "known_hosts"
        hosts.write_text(known.strip() + "\n")
        args = ["ssh", "-T", "-F", "/dev/null", "-i", str(key), "-p", port, "-l", user,
                "-o", f"UserKnownHostsFile={hosts}", "-o", "GlobalKnownHostsFile=/dev/null",
                "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                "-o", "ClearAllForwardings=yes", "-o", "ForwardAgent=no", "-o", "ConnectTimeout=15",
                "-o", "ServerAliveInterval=15", host, f"submit {sha} {task}"]
        with tempfile.TemporaryFile() as packet:
            start = time.monotonic()
            send(folder, packet)
            timing("packet-ready", start, packet.tell())
            packet.seek(0)
            ssh_start = time.monotonic()
            timing("ssh-start", ssh_start)
            try:
                result = subprocess.run(args, stdin=packet, stdout=subprocess.PIPE, timeout=1850, check=True)
            finally:
                timing("ssh-end", ssh_start)
        require(result.stdout == f"VERIFIED {task} {sha} {expected}\n".encode(), "no verified receipt")
        print(result.stdout.decode().strip())


def main(mode):
    os.umask(0o077)
    os.environ.pop("SSH_AUTH_SOCK", None)
    env = os.environ
    sha = env["GITHUB_SHA"]
    task = f"gha-{env['GITHUB_RUN_ID']}-{env['GITHUB_RUN_ATTEMPT']}"
    validate_ids(sha, task)
    require(env["JAVA_CD_ENABLED"] == "true"
            and env["GITHUB_REPOSITORY"] == REPOSITORY
            and env["GITHUB_REPOSITORY_ID"] == REPOSITORY_ID
            and env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/.github/workflows/java-image.yml@refs/heads/main"
            and env["GITHUB_WORKFLOW_SHA"] == sha
            and env["RELEASE_SHA"] == sha and re.fullmatch(DIGEST, env["RELEASE_DIGEST"]),
            "untrusted release")
    folder = Path(env["RUNNER_TEMP"]) / task
    if mode == "prepare":
        prepare(folder, sha, task, env["RELEASE_DIGEST"], env["GITHUB_ACTOR"], env.pop("GHCR_TOKEN"),
                env["GITHUB_REPOSITORY_ID"])
    elif mode == "sign":
        try:
            sign(folder, env.pop("JAVA_DEPLOY_SIGNING_PRIVATE_KEY", ""))
        except subprocess.CalledProcessError as error:
            if error.cmd[1] == "-y":
                raise SigningError("signing key unreadable: check OpenSSH format and passphrase") from None
            raise SigningError("ssh-keygen manifest signing failed") from None
        except ValueError:
            raise SigningError("invalid Ed25519 signing key") from None
        except FileNotFoundError:
            raise SigningError("ssh-keygen or manifest file missing") from None
    elif mode == "deliver":
        deliver(folder, sha, task, env["RELEASE_DIGEST"], env["JAVA_DEPLOY_HOST"], env["JAVA_DEPLOY_PORT"],
                env["JAVA_DEPLOY_USER"], env.pop("JAVA_DEPLOY_KNOWN_HOSTS"), env.pop("JAVA_DEPLOY_SSH_PRIVATE_KEY"))
    else:
        raise ValueError("invalid mode")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except SigningError as error:
        sys.exit("Java release failed: " + str(error))
    except Exception as error:
        phase = {"prepare": "registry-export", "sign": "manifest-sign", "deliver": "ssh-delivery"}.get(
            sys.argv[1] if len(sys.argv) > 1 else "", "runner")
        sys.exit(f"Java release failed [{phase}]: " + type(error).__name__)
