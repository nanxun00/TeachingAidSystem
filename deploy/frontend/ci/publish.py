"""Publish the image tested in this run under a full Git SHA tag."""

import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import time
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


def previous_digest(sha, password, configuration):
    """Recover the first successful publication from this same main push only."""
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    if attempt == 1:
        return None
    run = int(os.environ["GITHUB_RUN_ID"])

    def read(path):
        request = Request(f"https://api.github.com/repos/{REPOSITORY}/actions/{path}")
        # Job logs redirect to temporary storage. Never forward the GitHub token.
        request.add_unredirected_header("Authorization", f"Bearer {password}")
        with urlopen(request, timeout=30) as response:
            return response.read()

    page = 1
    candidates = []
    while True:
        data = json.loads(read(f"runs/{run}/jobs?filter=all&per_page=100&page={page}"))
        candidates.extend(job for job in data["jobs"] if job["name"] == "Publish the tested Vue image"
                          and job["run_id"] == run and job["head_sha"] == sha
                          and job["run_attempt"] < attempt and job["conclusion"] == "success")
        if page * 100 >= data["total_count"]:
            break
        page += 1
    if not candidates:
        return None
    first = min(candidates, key=lambda job: job["run_attempt"])
    logs = read(f"jobs/{int(first['id'])}/logs").decode("utf-8-sig")
    pattern = (rf"^[0-9T:.\-]+Z {re.escape(IMAGE)}@(sha256:[0-9a-f]{{64}})"
               rf" git={sha} platform={PLATFORM} configuration={configuration}\r?$")
    records = re.findall(pattern, logs, re.MULTILINE)
    if len(records) != 1:
        raise RuntimeError("Missing or ambiguous previous publication record")
    return records[0]


def pushed_digest(output, sha):
    """Extract the single SHA tag's manifest digest from the successful push receipt."""
    records = re.findall(
        rf"^{re.escape(sha)}: digest: (sha256:[0-9a-f]{{64}}) size: [1-9][0-9]*[ \t]*\r?$",
        output,
        re.MULTILINE,
    )
    if len(records) != 1:
        raise ValueError("Missing or ambiguous Docker push manifest digest for the SHA tag")
    return records[0]


def verify_pushed_tag(sha, token, expected_digest, expected_config):
    """Wait for the newly pushed tag to become visible, accepting only the exact receipt."""
    delays = (0, 1, 2, 4, 8, 16)
    for attempt, delay in enumerate(delays, start=1):
        if delay:
            time.sleep(delay)
        remote = registry_manifest(sha, token)
        if remote is None:
            print(f"SHA tag not yet visible after push (check {attempt}/{len(delays)})", flush=True)
            continue
        digest, config = remote
        if config != expected_config:
            raise ValueError(f"SHA tag configuration mismatch: expected {expected_config}, got {config}")
        if digest != expected_digest:
            raise ValueError(f"SHA tag manifest mismatch: expected {expected_digest}, got {digest}")
        return digest
    raise ValueError(f"SHA tag is still missing after {len(delays)} post-push checks (expected {expected_digest})")


def publish(local_tag, sha, config, token, docker_env, previous=None):
    remote = registry_manifest(sha, token)
    if previous is not None:
        if not remote or remote[0] != previous:
            raise ValueError("SHA manifest differs from previous publication")
        return previous
    if remote is not None:
        if remote[1] != config:
            raise ValueError(f"Existing SHA tag configuration mismatch: expected {config}, got {remote[1]}")
        return remote[0]

    target = f"{IMAGE}:{sha}"
    subprocess.run(["docker", "tag", local_tag, target], env=docker_env, check=True)
    result = subprocess.run(["docker", "push", "--platform", PLATFORM, target],
                            env=docker_env, stdout=subprocess.PIPE, text=True, check=False)
    print(result.stdout, end="", flush=True)
    result.check_returncode()
    digest = pushed_digest(result.stdout, sha)
    return verify_pushed_tag(sha, token, digest, config)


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
        digest = publish(local_tag, sha, config, registry_token(actor, password), env,
                         previous_digest(sha, password, configuration))
    print(f"{IMAGE}@{digest} git={sha} platform={PLATFORM} configuration={configuration}", flush=True)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"sha={sha}\ndigest={digest}\nimage={IMAGE}@{digest}", file=output)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"### Vue image\n\n- `{IMAGE}:{sha}`\n- `{IMAGE}@{digest}`\n"
              f"- Platform `{PLATFORM}`\n- Public configuration SHA-256 `{configuration}`\n"
              f"- Workflow run `{os.environ['GITHUB_RUN_ID']}`", file=summary)


if __name__ == "__main__":
    main()
