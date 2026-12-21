"""Test GitHub event boundaries, archive provenance and immutable GHCR SHA tags."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import publish

SHA = "a" * 40
CONFIGURATION = "b" * 64
LOCAL = f"teaching-aid-vue-ci:{SHA}"
DIGEST = "sha256:" + "d" * 64
CONFIG = "sha256:" + "c" * 64
PARENT_ENV = {
    "GITHUB_REPOSITORY": publish.REPOSITORY,
    "GITHUB_EVENT_NAME": "push",
    "GITHUB_REF": "refs/heads/main",
    "GITHUB_SHA": SHA,
}


class PublishTest(unittest.TestCase):
    def test_release_context(self):
        self.assertEqual(publish.release_sha(PARENT_ENV), SHA)
        for change in ({"GITHUB_EVENT_NAME": "pull_request"}, {"GITHUB_EVENT_NAME": "workflow_dispatch"},
                       {"GITHUB_REF": "refs/heads/topic"}, {"GITHUB_REPOSITORY": "fork/TeachingAidSystem"},
                       {"GITHUB_SHA": "wrong"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                publish.release_sha({**PARENT_ENV, **change})

    def test_archive_metadata(self):
        labels = {
            "org.opencontainers.image.source": f"https://github.com/{publish.REPOSITORY}",
            "org.opencontainers.image.revision": SHA,
            "io.teaching-aid.vue.configuration-sha256": CONFIGURATION,
        }
        raw = json.dumps({"os": "linux", "architecture": "amd64", "config": {"Labels": labels}}).encode()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "vue.tar"
            with tarfile.open(path, "w") as archive:
                manifest = json.dumps([{"RepoTags": [LOCAL], "Config": "config.json"}]).encode()
                for name, data in (("config.json", raw), ("manifest.json", manifest)):
                    entry = tarfile.TarInfo(name)
                    entry.size = len(data)
                    archive.addfile(entry, BytesIO(data))
            self.assertEqual(publish.archive_config(path, LOCAL, SHA, CONFIGURATION),
                             "sha256:" + sha256(raw).hexdigest())
            for tag, sha, configuration in ((LOCAL, "e" * 40, CONFIGURATION),
                                            ("wrong", SHA, CONFIGURATION),
                                            (LOCAL, SHA, "f" * 64)):
                with self.assertRaises(ValueError):
                    publish.archive_config(path, tag, sha, configuration)

    @patch("publish.subprocess.run")
    @patch("publish.registry_manifest", side_effect=[None, (DIGEST, CONFIG)])
    def test_publish_new_tag_and_check_readback(self, manifest, docker):
        env = {"DOCKER_CONFIG": "/fake"}
        self.assertEqual(publish.publish(LOCAL, SHA, CONFIG, "fake", env), DIGEST)
        self.assertEqual(manifest.call_count, 2)
        docker.assert_any_call(["docker", "push", "--platform", publish.PLATFORM, f"{publish.IMAGE}:{SHA}"],
                               env=env, check=True)
        self.assertEqual(docker.call_count, 2)

    @patch("publish.subprocess.run")
    @patch("publish.registry_manifest")
    def test_existing_tag_reused_or_conflict_rejected(self, manifest, docker):
        manifest.return_value = DIGEST, CONFIG
        self.assertEqual(publish.publish(LOCAL, SHA, CONFIG, "fake", {}), DIGEST)
        with self.assertRaises(ValueError):
            publish.publish(LOCAL, SHA, DIGEST, "fake", {})
        docker.assert_not_called()

    @patch("publish.subprocess.run")
    @patch("publish.registry_manifest")
    def test_retry_pins_first_digest_even_when_rebuild_differs(self, manifest, docker):
        manifest.return_value = DIGEST, CONFIG
        self.assertEqual(publish.publish(LOCAL, SHA, DIGEST, "fake", {}, DIGEST), DIGEST)
        for remote in (None, (CONFIG, CONFIG)):
            manifest.return_value = remote
            with self.assertRaises(ValueError):
                publish.publish(LOCAL, SHA, CONFIG, "fake", {}, DIGEST)
        docker.assert_not_called()

    @patch.dict("os.environ", GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="3")
    @patch("publish.urlopen")
    def test_first_success_same_run_sha_and_configuration(self, request):
        job = dict(name="Publish the tested Vue image", id=11, run_id=42, head_sha=SHA,
                   run_attempt=1, conclusion="success")
        jobs = [dict(job, id=12, run_attempt=2), job]
        record = (f"2026-12-21T00:00:00Z {publish.IMAGE}@{DIGEST} git={SHA} "
                  f"platform=linux/amd64 configuration={CONFIGURATION}\r\n").encode()
        for logs in (record, b"", record * 2, record.replace(CONFIGURATION.encode(), b"0" * 64)):
            request.side_effect = [BytesIO(json.dumps(dict(jobs=jobs, total_count=2)).encode()), BytesIO(logs)]
            if logs == record:
                self.assertEqual(publish.previous_digest(SHA, "fake", CONFIGURATION), DIGEST)
                self.assertTrue(request.call_args.args[0].full_url.endswith("/jobs/11/logs"))
                self.assertNotIn("Authorization", request.call_args.args[0].headers)
            else:
                with self.assertRaises(RuntimeError):
                    publish.previous_digest(SHA, "fake", CONFIGURATION)
        for change in (dict(head_sha="b"*40), dict(run_id=43), dict(conclusion="failure"),
                       dict(run_attempt=3), dict(name="other")):
            request.side_effect = [BytesIO(json.dumps(dict(jobs=[dict(job, **change)], total_count=1)).encode())]
            self.assertIsNone(publish.previous_digest(SHA, "fake", CONFIGURATION))

    @patch("publish.urlopen")
    def test_only_known_registry_404_allows_creation(self, request):
        for status, code in ((404, "MANIFEST_UNKNOWN"), (404, "NAME_UNKNOWN"),
                             (404, "OTHER"), (403, "DENIED")):
            request.side_effect = HTTPError("https://ghcr.io", status, "fixture", {},
                                            BytesIO(json.dumps({"errors": [{"code": code}]}).encode()))
            if code in {"MANIFEST_UNKNOWN", "NAME_UNKNOWN"}:
                self.assertIsNone(publish.registry_manifest(SHA, "fake"))
            else:
                with self.assertRaises(HTTPError):
                    publish.registry_manifest(SHA, "fake")

    @patch("publish.urlopen")
    def test_registry_digest_must_match_manifest(self, request):
        raw = json.dumps({"config": {"digest": CONFIG}}).encode()
        response = MagicMock(headers={"Docker-Content-Digest": "sha256:" + sha256(raw).hexdigest()})
        response.read.return_value = raw
        request.return_value.__enter__.return_value = response
        self.assertEqual(publish.registry_manifest(SHA, "fake"), (response.headers["Docker-Content-Digest"], CONFIG))
        response.headers["Docker-Content-Digest"] = DIGEST
        with self.assertRaises(ValueError):
            publish.registry_manifest(SHA, "fake")


if __name__ == "__main__":
    unittest.main()
