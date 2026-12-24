"""Publish a verified single-platform image from a trusted main push only."""
import base64
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPOSITORY = "nanxun00/TeachingAidSystem"
PACKAGE = "nanxun00/teaching-aid-java"
IMAGE = f"ghcr.io/{PACKAGE}"
PLATFORM = "linux/amd64"
ACCEPT = ", ".join((
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
))


def registry_token(actor, password):
    auth = base64.b64encode(f"{actor}:{password}".encode()).decode()
    request = Request(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{PACKAGE}:pull,push",
                      headers={"Authorization": f"Basic {auth}"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)["token"]


def manifest(tag, token):
    request = Request(f"https://ghcr.io/v2/{PACKAGE}/manifests/{tag}",
                      headers={"Authorization": f"Bearer {token}", "Accept": ACCEPT})
    try:
        with urlopen(request, timeout=30) as response:
            data = response.read()
            digest = "sha256:" + hashlib.sha256(data).hexdigest()
            if response.headers.get("Docker-Content-Digest") != digest:
                raise RuntimeError("GHCR manifest digest mismatch")
            document = json.loads(data)
            if "config" not in document:
                raise RuntimeError("Existing tag is not a single-platform image. Refusing to replace it.")
            return digest, document["config"]["digest"]
    except HTTPError as error:
        with error:
            # Never interpret authorization failures, proxy errors or timeouts as a missing tag.
            if error.code == 404:
                errors = json.load(error).get("errors", [])
                if errors and all(item["code"] in ("MANIFEST_UNKNOWN", "NAME_UNKNOWN") for item in errors):
                    return None
            raise


def push(local, tag):
    target = f"{IMAGE}:{tag}"
    subprocess.run(["docker", "tag", local, target], check=True)
    subprocess.run(["docker", "push", "--platform", PLATFORM, target], check=True)


def previous_digest(sha, password):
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
        candidates.extend(job for job in data["jobs"] if job["name"] == "publish"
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
               rf" git={sha} platform={PLATFORM}\r?$")
    records = re.findall(pattern, logs, re.MULTILINE)
    if len(records) != 1:
        raise RuntimeError("Missing or ambiguous previous publication record")
    return records[0]


def publish(local, sha, config, token, previous=None):
    remote = manifest(sha, token)
    if previous is not None:
        if not remote or remote[0] != previous:
            raise RuntimeError("SHA manifest differs from previous publication")
    elif remote is None:
        push(local, sha)
        remote = manifest(sha, token)
    if previous is None and (not remote or remote[1] != config):
        raise RuntimeError("Missing or conflicting SHA tag. Refusing to replace an existing version.")
    digest = remote[0]
    record = f"{IMAGE}@{digest} git={sha} platform={PLATFORM}"
    print(record, flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"### Java image\n\n- `{IMAGE}:{sha}`\n- `{IMAGE}@{digest}`\n- `{PLATFORM}`", file=summary)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"digest={digest}\nsha={sha}\nplatform={PLATFORM}", file=output)

    # A newer Java change may have arrived during the push.
    verdict = subprocess.check_output(["bash", ".github/scripts/check-version.sh", "java", sha],
                                      text=True).strip()
    if verdict == "current=false":
        return
    if verdict != "current=true":
        raise RuntimeError("Invalid version guard result")
    if previous is not None:
        # The rebuilt archive may differ. Never push it under either tag.
        print("Reused verified publication from this run. No tags changed.")
        return
    push(local, "latest")
    if manifest("latest", token) != remote:
        raise RuntimeError("latest does not match the verified SHA manifest")


def archive_config(path, local):
    # Docker Engine may report the platform manifest ID instead of the config ID.
    with tarfile.open(path, "r:") as archive:
        entry, = json.load(archive.extractfile("manifest.json"))
        if local not in entry["RepoTags"]:
            raise RuntimeError("Unexpected archive tag")
        return "sha256:" + hashlib.sha256(archive.extractfile(entry["Config"]).read()).hexdigest()


def main():
    sha = os.environ["GITHUB_SHA"]
    if (os.environ["GITHUB_REPOSITORY"] != REPOSITORY or os.environ["GITHUB_EVENT_NAME"] != "push"
            or os.environ["GITHUB_REF"] != "refs/heads/main" or not re.fullmatch("[0-9a-f]{40}", sha)):
        raise SystemExit("Publication requires a main push in the source repository")
    password = os.environ.pop("GHCR_TOKEN")
    actor = os.environ["GITHUB_ACTOR"]
    local = f"teaching-aid-java-ci:{sha}"
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", local]))[0]
    labels = image["Config"]["Labels"]
    if (f"{image['Os']}/{image['Architecture']}" != PLATFORM
            or labels["org.opencontainers.image.revision"] != sha
            or labels["org.opencontainers.image.source"] != f"https://github.com/{REPOSITORY}"):
        raise SystemExit("Unexpected source, revision or platform")
    config = archive_config(os.path.join(os.environ["RUNNER_TEMP"], "tested/java-image.tar"), local)
    with tempfile.TemporaryDirectory() as directory:
        os.environ["DOCKER_CONFIG"] = directory
        subprocess.run(["docker", "login", "ghcr.io", "-u", actor, "--password-stdin"],
                       input=password, text=True, check=True)
        publish(local, sha, config, registry_token(actor, password), previous_digest(sha, password))


if __name__ == "__main__":
    main()
