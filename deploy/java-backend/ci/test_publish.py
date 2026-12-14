"""Offline publication policy tests. No Docker login, network or repository writes."""
import hashlib
import io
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
