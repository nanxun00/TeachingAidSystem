"""Offline publication policy tests. No Docker login, network or repository writes."""
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import publish

SHA = "a" * 40
REMOTE = ("sha256:" + "b" * 64, "sha256:" + "c" * 64)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.summary = Path(tmp.name) / "summary"
        self.enterContext(patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(self.summary),
                                     GITHUB_OUTPUT=str(Path(tmp.name) / "outputs")))
        self.push = self.enterContext(patch.object(publish, "push"))
        self.guard = self.enterContext(patch.object(publish.subprocess, "check_output",
                                                    return_value="current=true"))

    def run_policy(self, *responses):
        with patch.object(publish, "manifest", side_effect=responses):
            publish.publish("local", SHA, REMOTE[1], "fixture")

    def test_new_tag(self):
        self.run_policy(None, REMOTE, REMOTE)
        self.assertEqual([call.args[1] for call in self.push.call_args_list], [SHA, "latest"])
        for item in (SHA, REMOTE[0], "linux/amd64"):
            self.assertIn(item, self.summary.read_text())

    def test_retry_never_replaces_sha(self):
        self.run_policy(REMOTE, REMOTE)
        self.push.assert_called_once_with("local", "latest")

    def test_conflicting_sha_blocks_publication(self):
        with self.assertRaises(RuntimeError):
            self.run_policy(("other", "other"))
        self.push.assert_not_called()

    def test_reuse_only_original_manifest_without_writes(self):
        with patch.object(publish, "manifest", return_value=REMOTE):
            publish.publish("local", SHA, "different rebuild", "fixture", REMOTE[0])
        output = Path(os.environ["GITHUB_OUTPUT"]).read_text()
        self.assertIn(f"digest={REMOTE[0]}\nsha={SHA}\n", output)
        for changed in (None, ("changed", REMOTE[1])):
            with patch.object(publish, "manifest", return_value=changed), self.assertRaises(RuntimeError):
                publish.publish("local", SHA, REMOTE[1], "fixture", REMOTE[0])
        self.push.assert_not_called()

    @patch.dict(os.environ, GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="2")
    def test_same_run_publication_evidence(self):
        job = dict(name="publish", run_id=123, run_attempt=1, conclusion="success", head_sha=SHA, id=456)
        line = f"2026-12-19T12:54:12.8209506Z {publish.IMAGE}@{REMOTE[0]} git={SHA} platform=linux/amd64\n"

        def jobs(**changes):
            return io.BytesIO(json.dumps(dict(total_count=1, jobs=[dict(job, **changes)])).encode())

        for changes in (dict(run_id=1), dict(run_attempt=2), dict(conclusion="failure"),
                        dict(name="smoke"), dict(head_sha="other")):
            with patch.object(publish, "urlopen", return_value=jobs(**changes)):
                self.assertIsNone(publish.previous_digest(SHA, "fixture"))
        for logs in ("", line * 2, line.replace(SHA, "wrong"), line.replace("amd64", "arm64")):
            with patch.object(publish, "urlopen", side_effect=[jobs(), io.BytesIO(logs.encode())]):
                with self.assertRaises(RuntimeError):
                    publish.previous_digest(SHA, "fixture")
        with patch.object(publish, "urlopen", side_effect=[jobs(), io.BytesIO(line.encode())]) as fetch:
            self.assertEqual(publish.previous_digest(SHA, "fixture"), REMOTE[0])
            request = fetch.call_args.args[0]
            self.assertTrue(request.full_url.endswith("/actions/jobs/456/logs"))
            self.assertNotIn("Authorization", request.headers)

    def test_superseded_during_push(self):
        self.guard.return_value = "current=false"
        self.run_policy(None, REMOTE)
        self.push.assert_called_once_with("local", SHA)

    def test_latest_digest_mismatch(self):
        with self.assertRaises(RuntimeError):
            self.run_policy(REMOTE, ("different", REMOTE[1]))

    def test_manifest_verification(self):
        for data, valid in ((b'{"config":{"digest":"test-config"}}', True),
                            (b'{"manifests":[]}', False)):
            digest = "sha256:" + hashlib.sha256(data).hexdigest()
            for header in (digest, "wrong"):
                response = io.BytesIO(data)
                response.headers = {"Docker-Content-Digest": header}
                with patch.object(publish, "urlopen", return_value=response):
                    if valid and digest == header:
                        self.assertEqual(publish.manifest(SHA, "fixture"), (digest, "test-config"))
                    else:
                        with self.assertRaises(RuntimeError):
                            publish.manifest(SHA, "fixture")

    def test_registry_errors_fail_closed(self):
        for status, code in ((403, "DENIED"), (404, "UNAUTHORIZED"), (500, "UNKNOWN"),
                             (404, "MANIFEST_UNKNOWN"), (404, "NAME_UNKNOWN")):
            error = HTTPError("https://ghcr.io", status, "fixture", {},
                              io.BytesIO(('{"errors":[{"code":"%s"}]}' % code).encode()))
            with patch.object(publish, "urlopen", side_effect=error):
                if code in ("MANIFEST_UNKNOWN", "NAME_UNKNOWN"):
                    self.assertIsNone(publish.manifest(SHA, "fixture"))
                else:
                    with self.assertRaises(HTTPError):
                        publish.manifest(SHA, "fixture")

    def test_untrusted_event(self):
        for event, repo, ref in (("pull_request", publish.REPOSITORY, "refs/heads/main"),
                                 ("workflow_dispatch", publish.REPOSITORY, "refs/heads/main"),
                                 ("push", "fork/repo", "refs/heads/main"),
                                 ("push", publish.REPOSITORY, "refs/heads/topic")):
            with patch.dict(os.environ, GITHUB_SHA=SHA, GITHUB_EVENT_NAME=event,
                            GITHUB_REPOSITORY=repo, GITHUB_REF=ref), self.assertRaises(SystemExit):
                publish.main()


if __name__ == "__main__":
    unittest.main()
