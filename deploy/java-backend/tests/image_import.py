"""Opt-in Docker 29.1.3 test. Supply the ID of a disposable network-isolated DinD container."""
import gzip
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tarfile
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "cd"))
import engine
import image
import protocol as p


class DinD(engine.Docker):
    def run(self, *args, reference="", timeout=20):
        return subprocess.check_output(
            ["docker", "exec", "-e", "JAVA_IMAGE_REF=" + reference, self.node, "docker", *args],
            text=True, timeout=timeout).strip()

    def copy(self, path):
        subprocess.run(["docker", "cp", str(path), self.node + ":" + str(path)], check=True)


class ImageImport(unittest.TestCase):
    def setUp(self):
        node = os.environ["JAVA_TEST_DIND"]
        info = json.loads(subprocess.check_output(["docker", "container", "inspect", node]))[0]
        self.assertEqual(info["Config"]["Image"], "docker:29.1.3-dind")
        self.assertEqual(info["HostConfig"]["NetworkMode"], "none")
        self.assertFalse(any(m["Type"] == "bind" for m in info["Mounts"]))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cd = root / "cd"
        cd.mkdir()
        name = "import-" + secrets.token_hex(6)
        self.docker = DinD(cd, name, name + "-backend")
        self.docker.node = info["Id"]
        (cd / "compose.yaml").write_text(
            "services:\n  backend:\n    image: ${JAVA_IMAGE_REF:?}\n    network_mode: none\n    stop_grace_period: 1s\n"
            f"    container_name: {name}-backend\n    pull_policy: never\n")
        subprocess.run(["cc", "-static", "-s", "-x", "c", "-", "-o", root / "check"],
                       input=b"#include <unistd.h>\nint main(){sleep(120);}", check=True)
        self.docker.copy(root)

    def release(self, manifest_type):
        folder = self.docker.cd.parent
        sha = secrets.token_hex(20)
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w") as tar:
            tar.add(folder / "check", arcname="check")
        layer = gzip.compress(out.getvalue())
        created = "2026-01-01T00:00:00Z"
        labels = {"org.opencontainers.image." + k: v for k, v in
                  dict(source=p.SOURCE, revision=sha, version=sha, title="teaching-aid-java").items()}
        cfg = p.canonical(dict(created=created, os="linux", architecture="amd64",
                               rootfs=dict(type="layers", diff_ids=[image.digest(out.getvalue())]),
                               config=dict(User="10001:10001", Entrypoint=["/check"], Labels=labels)))
        blobs = {image.digest(blob): blob for blob in (cfg, layer)}
        media = image.OCI if manifest_type == image.TYPES[0] else "application/vnd.docker."
        types = (("config.v1+json", "layer.v1.tar+gzip") if media == image.OCI else
                 ("container.image.v1+json", "image.rootfs.diff.tar.gzip"))
        config, entry = [dict(digest=k, size=len(v), mediaType=media + suffix)
                         for (k, v), suffix in zip(blobs.items(), types)]
        raw = p.canonical(dict(schemaVersion=2, mediaType=manifest_type,
                               config=config, layers=[entry]))
        version = dict(commit_sha=sha, image_digest=image.digest(raw), build_time=created)
        work = folder / sha
        work.mkdir()
        image.pack(work / "image.pack", raw, version["image_digest"], sha, lambda d: io.BytesIO(blobs[d]))
        archive = folder / (sha + ".tar")
        config_id, layers = image.oci_archive(work, version, archive)
        self.assertEqual(config_id, image.digest(cfg))
        version.update(config_digest=config_id, diff_ids=layers)
        self.docker.copy(archive)
        version["image_id"] = self.docker.load(archive, version)
        classic = self.docker.run("info", "--format", "{{.Driver}}") == "overlay2"
        self.assertEqual(version["image_id"], config_id if classic else version["image_digest"])
        if classic:
            with self.assertRaises(subprocess.CalledProcessError):
                self.docker.run("image", "inspect", p.IMAGE + "@" + version["image_digest"])
        with self.assertRaisesRegex(ValueError, "layers differ"):
            self.docker.load(archive, dict(version, diff_ids=[image.digest(b"wrong")]))
        return version

    def test_import_start_and_return_to_previous_id(self):
        first = self.release(image.TYPES[0])
        second = self.release(image.TYPES[1])
        self.addCleanup(self.docker.compose, first, "down")
        # Repoint the old tag on classic Docker. Both up and rollback must ignore it.
        if engine.image_ref(first) == first["image_id"]:
            self.docker.run("image", "tag", second["image_id"], p.IMAGE + ":" + first["commit_sha"])
        for version in (first, second, first):
            self.docker.up(version)
            data = self.docker.live()
            self.assertEqual(data["Image"], version["image_id"])
            self.assertEqual(data["Config"]["Image"], engine.image_ref(version))
            self.assertEqual(data["State"]["Status"], "running")


if __name__ == "__main__":
    unittest.main()
