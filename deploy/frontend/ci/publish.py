"""Publish the image tested in this run under a full Git SHA tag."""

import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPOSITORY = "nanxun00/TeachingAidSystem"
PACKAGE = "nanxun00/teaching-aid-vue"
IMAGE = f"ghcr.io/{PACKAGE}"
PLATFORM = "linux/amd64"
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
ACCEPT = ", ".join((
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
))


def release_sha(env):
    sha = env.get("GITHUB_SHA", "")
    if (env.get("GITHUB_REPOSITORY") != REPOSITORY
            or env.get("GITHUB_EVENT_NAME") != "push"
            or env.get("GITHUB_REF") != "refs/heads/main"
            or not re.fullmatch(r"[0-9a-f]{40}", sha)):
        raise ValueError("Vue image publication requires a push to main in the source repository")
    return sha


def archive_config(archive_path, local_tag, sha, configuration):
    if not re.fullmatch(r"[0-9a-f]{64}", configuration):
        raise ValueError("Invalid tested configuration hash")
    with tarfile.open(archive_path) as archive:
        entry, = json.load(archive.extractfile("manifest.json"))
        if entry.get("RepoTags") != [local_tag]:
            raise ValueError("Unexpected image archive tag")
        with archive.extractfile(entry["Config"]) as stream:
            raw = stream.read()
    document = json.loads(raw)
    labels = document["config"]["Labels"]
    if (f"{document['os']}/{document['architecture']}" != PLATFORM
            or labels["org.opencontainers.image.source"] != f"https://github.com/{REPOSITORY}"
            or labels["org.opencontainers.image.revision"] != sha
            or labels["io.teaching-aid.vue.configuration-sha256"] != configuration):
        raise ValueError("Unexpected source, revision, platform or build configuration")
    return f"sha256:{sha256(raw).hexdigest()}"


def registry_token(actor, password):
    auth = base64.b64encode(f"{actor}:{password}".encode()).decode()
    request = Request(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{PACKAGE}:pull,push",
                      headers={"Authorization": f"Basic {auth}"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)["token"]


def registry_manifest(tag, token):
    request = Request(f"https://ghcr.io/v2/{PACKAGE}/manifests/{tag}",
                      headers={"Authorization": f"Bearer {token}", "Accept": ACCEPT})
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read()
            digest = f"sha256:{sha256(raw).hexdigest()}"
            if response.headers.get("Docker-Content-Digest") != digest:
                raise ValueError("GHCR manifest digest mismatch")
            config = json.loads(raw).get("config", {}).get("digest", "")
            if not DIGEST.fullmatch(config):
                raise ValueError("Expected the manifest of a single-platform Vue image")
            return digest, config
    except HTTPError as error:
        with error:
            if error.code == 404:
                errors = json.load(error).get("errors", [])
                if errors and all(item.get("code") in {"MANIFEST_UNKNOWN", "NAME_UNKNOWN"} for item in errors):
                    return None
            raise


def publish(local_tag, sha, config, token, docker_env):
    remote = registry_manifest(sha, token)
    if remote is None:
        target = f"{IMAGE}:{sha}"
        subprocess.run(["docker", "tag", local_tag, target], env=docker_env, check=True)
        subprocess.run(["docker", "push", "--platform", PLATFORM, target], env=docker_env, check=True)
        remote = registry_manifest(sha, token)
    if not remote or remote[1] != config:
        raise ValueError("The SHA tag is missing or references a different image configuration")
    return remote[0]


def main():
    sha = release_sha(os.environ)
    local_tag = f"teaching-aid-vue-ci:{sha}"
    configuration = os.environ["VUE_TESTED_CONFIGURATION"]
    config = archive_config(Path(os.environ["RUNNER_TEMP"]) / "vue-tested/vue-image.tar",
                            local_tag, sha, configuration)
    password = os.environ.pop("GHCR_TOKEN")
    actor = os.environ["GITHUB_ACTOR"]
    with TemporaryDirectory(prefix="vue-docker-config-") as config_dir:
        env = {**os.environ, "DOCKER_CONFIG": config_dir}
        subprocess.run(["docker", "login", "ghcr.io", "--username", actor, "--password-stdin"],
                       env=env, input=password, text=True, check=True)
        digest = publish(local_tag, sha, config, registry_token(actor, password), env)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"sha={sha}\ndigest={digest}\nimage={IMAGE}@{digest}", file=output)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"### Vue image\n\n- `{IMAGE}:{sha}`\n- `{IMAGE}@{digest}`\n"
              f"- Platform `{PLATFORM}`\n- Public configuration SHA-256 `{configuration}`\n"
              f"- Workflow run `{os.environ['GITHUB_RUN_ID']}`", file=summary)


if __name__ == "__main__":
    main()
