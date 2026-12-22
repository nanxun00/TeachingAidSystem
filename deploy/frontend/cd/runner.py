"""Trusted GitHub runner. Export, signing and delivery use separate credentials."""
import base64
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from image import TYPES, verify_archive
from protocol import DIGEST, IMAGE, NAMESPACE, TARGET, approved, canonical, checksum, require, send, validate_ids

HERE = Path(__file__).resolve().parent


def verify_registry_tag(sha, expected, actor, password):
    package = IMAGE.split("/", 1)[1]
    auth = base64.b64encode(f"{actor}:{password}".encode()).decode()
    request = Request(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{package}:pull")
    request.add_unredirected_header("Authorization", f"Basic {auth}")
    with urlopen(request, timeout=30) as response:
        token = json.load(response)["token"]
    request = Request(f"https://ghcr.io/v2/{package}/manifests/{sha}",
                      headers={"Accept": ", ".join(TYPES)})
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=30) as response:
        raw = response.read((1 << 20) + 1)
        require(len(raw) <= 1 << 20
                and "sha256:" + hashlib.sha256(raw).hexdigest() == expected
                and response.headers.get("Docker-Content-Digest") == expected,
                "SHA tag no longer matches publication")


def prepare(folder, sha, task, expected, actor, password):
    validate_ids(sha, task)
    require(re.fullmatch(DIGEST, expected), "missing published digest")
    verify_registry_tag(sha, expected, actor, password)
    folder.mkdir(mode=0o700)
    ref, tag = f"{IMAGE}@{expected}", f"{IMAGE}:{sha}"
    with tempfile.TemporaryDirectory(prefix="vue-registry-") as config:
        env = {**os.environ, "DOCKER_CONFIG": config}
        subprocess.run(["docker", "login", "ghcr.io", "--username", actor, "--password-stdin"],
                       input=password, text=True, env=env, check=True, timeout=45)
        subprocess.run(["docker", "pull", "--platform", "linux/amd64", ref], env=env, check=True, timeout=240)
        subprocess.run(["docker", "tag", ref, tag], env=env, check=True, timeout=20)
        raw = folder / "image.tar"
        subprocess.run(["docker", "save", "--output", str(raw), tag], env=env, check=True, timeout=150)
    configuration, _, _ = verify_archive(raw, expected, sha)
    with raw.open("rb") as source, gzip.open(folder / "image.tar.gz", "xb", compresslevel=1) as output:
        shutil.copyfileobj(source, output)
    raw.unlink()
    with (folder / "allowed-versions").open("xb") as output:
        subprocess.run(["git", "rev-list", "--first-parent", sha], stdout=output, check=True, timeout=30)
    write_manifest(folder, sha, task, expected, configuration)


def write_manifest(folder, sha, task, digest, configuration, cd=HERE, template=None, issued_at=None):
    meta = dict(TARGET, commit_sha=sha, deployment_id=task, image_digest=digest, configuration=configuration,
                issued_at=issued_at or datetime.now(timezone.utc).isoformat(),
                approved=approved(cd, template or HERE.parent / "compose.yaml"),
                files={n: checksum(folder / n) for n in ("image.tar.gz", "allowed-versions")})
    (folder / "manifest.json").write_bytes(canonical(meta))


@contextmanager
def identity(secret):
    with tempfile.TemporaryDirectory(prefix="vue-identity-") as temp:
        key = Path(temp) / "id"
        key.touch(mode=0o600)
        key.write_text(secret.removeprefix("\ufeff").replace("\r", "").rstrip() + "\n")
        public = subprocess.check_output(["ssh-keygen", "-y", "-P", "", "-f", str(key)],
                                         stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10).split()
        require(public[0] == b"ssh-ed25519", "Ed25519 key required")
        yield key, hashlib.sha256(base64.b64decode(public[1])).hexdigest()


class SigningError(Exception):
    """Only fixed, non-sensitive messages may cross the CLI boundary."""


def sign(folder, secret):
    if not secret.strip():
        raise SigningError("VUE_DEPLOY_SIGNING_PRIVATE_KEY missing or empty")
    with identity(secret) as (key, fingerprint):
        with (folder / "manifest.sig").open("xb") as output:
            subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
                           input=(folder / "manifest.json").read_bytes(), stdout=output,
                           stderr=subprocess.DEVNULL, check=True, timeout=15)
        (folder / "signing.fp").write_text(fingerprint)


def deliver(folder, sha, task, expected, host, port, known, secret):
    validate_ids(sha, task)
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}", host)
            and re.fullmatch("[1-9][0-9]{0,4}", port) and int(port) <= 65535, "invalid SSH endpoint")
    name = host if port == "22" else f"[{host}]:{port}"
    fields = known.strip().split()
    require(len(known.strip().splitlines()) == 1 and len(fields) == 3 and fields[:2] == [name, "ssh-ed25519"]
            and re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", fields[2]), "invalid pinned SSH host key")
    with identity(secret) as (key, fingerprint):
        require(fingerprint != (folder / "signing.fp").read_text(), "login and signing keys must be distinct")
        hosts = key.parent / "known_hosts"
        hosts.touch(mode=0o600)
        hosts.write_text(" ".join(fields) + "\n")
        args = ["ssh", "-T", "-F", "/dev/null", "-i", str(key), "-p", port, "-l", "vue-cd",
                "-o", f"UserKnownHostsFile={hosts}", "-o", "GlobalKnownHostsFile=/dev/null",
                "-o", "StrictHostKeyChecking=yes", "-o", "HostKeyAlgorithms=ssh-ed25519",
                "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ClearAllForwardings=yes",
                "-o", "ForwardAgent=no", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=15",
                "-o", "ServerAliveCountMax=3", host, f"submit {sha} {task}"]
        with tempfile.TemporaryFile() as packet:
            send(folder, packet)
            packet.seek(0)
            result = subprocess.run(args, stdin=packet, stdout=subprocess.PIPE, timeout=1850, check=True)
        require(result.stdout == f"VERIFIED {task} {sha} {expected}\n".encode(), "no verified receipt")
        print(result.stdout.decode().strip())


def main(mode):
    os.umask(0o077)
    os.environ.pop("SSH_AUTH_SOCK", None)
    env = os.environ
    sha = env["GITHUB_SHA"]
    task = f"gha-{env['GITHUB_RUN_ID']}-{env['GITHUB_RUN_ATTEMPT']}"
    validate_ids(sha, task)
    expected = env["RELEASE_DIGEST"]
    require(env["GITHUB_REPOSITORY"] == "nanxun00/TeachingAidSystem"
            and env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_REF"] == "refs/heads/main"
            and env["RELEASE_SHA"] == sha and re.fullmatch(DIGEST, expected), "untrusted release")
    folder = Path(env["RUNNER_TEMP"]) / ("vue-" + task)
    if mode == "prepare":
        prepare(folder, sha, task, expected, env["GITHUB_ACTOR"], env.pop("GHCR_TOKEN"))
    elif mode == "sign":
        try:
            sign(folder, env.pop("VUE_DEPLOY_SIGNING_PRIVATE_KEY", ""))
        except subprocess.CalledProcessError as error:
            if error.cmd[1] == "-y":
                raise SigningError("signing key unreadable: check OpenSSH format and passphrase") from None
            raise SigningError("ssh-keygen manifest signing failed") from None
        except ValueError:
            raise SigningError("invalid Ed25519 signing key") from None
        except FileNotFoundError:
            raise SigningError("ssh-keygen or manifest file missing") from None
    elif mode == "deliver":
        deliver(folder, sha, task, expected, env["VUE_DEPLOY_HOST"], env["VUE_DEPLOY_PORT"],
                env.pop("VUE_DEPLOY_KNOWN_HOSTS"), env.pop("VUE_DEPLOY_SSH_PRIVATE_KEY"))
    else:
        raise ValueError("invalid mode")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except SigningError as error:
        sys.exit("Vue signing failed: " + str(error))
    except Exception as error:
        sys.exit("Vue delivery failed: " + type(error).__name__)
