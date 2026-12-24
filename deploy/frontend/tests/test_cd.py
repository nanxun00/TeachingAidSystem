"""Offline verification of the Vue package and privileged transaction."""
import fcntl
import hashlib
import io
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "cd"))
import engine
import protocol
import runner

SHA = "a" * 40
OLD = "b" * 40
DIGEST = "sha256:" + "c" * 64
CONFIG = "d" * 64
TASK = "gha-21-1"


class Package(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cd = self.root / "cd"
        self.cd.mkdir()
        for name in protocol.CODE:
            shutil.copyfile(BASE / "cd" / name, self.cd / name)
        for name in ("compose.yaml", "release-compose.yaml"):
            shutil.copyfile(BASE / "compose.yaml", self.cd / name)
        for name in ("incoming", "releases", "backups", "logs"):
            (self.cd / name).mkdir(mode=0o700)
        self.key = self.root / "sign"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key], check=True)
        self.signers = self.cd / "allowed_signers"
        self.signers.write_text(f'{protocol.IDENTITY} namespaces="{protocol.NAMESPACE}" '
                                + self.key.with_suffix(".pub").read_text())
        self.folder = self.root / "packet"
        self.folder.mkdir()
        (self.folder / "image.tar.gz").write_bytes(b"test archive")
        self.set_manifest()

    def set_manifest(self, versions=None, issued_at=None, digest=DIGEST):
        (self.folder / "allowed-versions").write_text(versions or f"{SHA}\n{OLD}\n")
        (self.folder / "manifest.sig").unlink(missing_ok=True)
        runner.write_manifest(self.folder, SHA, TASK, digest, CONFIG, cd=self.cd,
                              template=self.cd / "release-compose.yaml", issued_at=issued_at)
        runner.sign(self.folder, self.key.read_text())
        self.wire = io.BytesIO()
        protocol.send(self.folder, self.wire)
        self.wire.seek(0)

    def verify(self):
        return protocol.verify(self.folder, self.cd, SHA, TASK)

    def test_roundtrip(self):
        new = self.root / "unpacked"
        new.mkdir()
        protocol.unpack(self.wire, new)
        data, ancestors = protocol.verify(new, self.cd, SHA, TASK)
        self.assertEqual((data["image_digest"], data["configuration"], ancestors), (DIGEST, CONFIG, [SHA, OLD]))

    def test_truncated_and_extra_data(self):
        for data in (self.wire.getvalue()[:-1], self.wire.getvalue() + b"extra"):
            with self.assertRaises(ValueError):
                protocol.unpack(io.BytesIO(data))

    def test_payload_tamper(self):
        (self.folder / "image.tar.gz").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.verify()

    def test_backend_signer_cannot_authorize_vue(self):
        self.signers.write_text('java-deploy namespaces="teaching-aid-java-deploy" '
                                + self.key.with_suffix(".pub").read_text())
        with self.assertRaises(subprocess.CalledProcessError):
            self.verify()


    @patch("runner.urlopen")
    def test_registry_manifest_requires_exact_digest(self, open_url):
        raw = b'{"schemaVersion":2}'
        expected = "sha256:" + hashlib.sha256(raw).hexdigest()
        response = Mock(headers={"Docker-Content-Digest": expected})
        response.read.return_value = raw
        token = io.BytesIO(b'{"token":"fixture"}')
        opened = Mock()
        opened.__enter__ = Mock(return_value=response)
        opened.__exit__ = Mock(return_value=False)
        open_url.side_effect = [token, opened]
        runner.verify_registry_tag(SHA, expected, "fixture-user", "fixture-pass")
        request = open_url.call_args_list[0].args[0]
        self.assertIn(":pull", request.full_url)
        self.assertNotIn("push", request.full_url)
        self.assertTrue(open_url.call_args_list[1].args[0].full_url.endswith(f"/manifests/{SHA}"))
        open_url.side_effect = [io.BytesIO(b'{"token":"fixture"}'), opened]
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            runner.verify_registry_tag(SHA, DIGEST, "fixture-user", "fixture-pass")

    def test_code_and_template_pinned(self):
        (self.cd / "compose.yaml").write_text("unreviewed")
        with self.assertRaises(ValueError):
            self.verify()

    def test_expired_and_future_delivery(self):
        for delta in (timedelta(hours=-1), timedelta(minutes=5)):
            self.set_manifest(issued_at=(datetime.now(timezone.utc) + delta).isoformat())
            with self.assertRaisesRegex(ValueError, "expired or future"):
                self.verify()

    def test_repeated_ancestor_rejected(self):
        self.set_manifest(versions=f"{SHA}\n{SHA}\n")
        with self.assertRaisesRegex(ValueError, "ancestry"):
            self.verify()

    def test_forced_command_rejects_other_commands(self):
        for command in ("id", "scp -t /opt", f"submit {SHA} {TASK}; id",
                        f"submit {SHA} {TASK} unwanted"):
            dispatch = Mock()
            with self.assertRaises(ValueError):
                protocol.receive(command, self.wire, self.cd, dispatch)
            dispatch.assert_not_called()

    def test_ssh_rejects_wrong_host_pin_and_reused_key(self):
        secret = self.key.read_text()
        with self.assertRaisesRegex(ValueError, "host key"):
            runner.deliver(self.folder, SHA, TASK, DIGEST, "example.invalid", "22",
                           "* ssh-ed25519 AAAA", secret)
        with self.assertRaisesRegex(ValueError, "distinct"):
            runner.deliver(self.folder, SHA, TASK, DIGEST, "example.invalid", "22",
                           "example.invalid ssh-ed25519 AAAA", secret)

    def test_receiver_serializes_spooling_before_sudo(self):
        fd = os.open(self.cd / "incoming", os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            dispatch = Mock()
            with self.assertRaises(BlockingIOError):
                protocol.receive(f"submit {SHA} {TASK}", self.wire, self.cd, dispatch)
            dispatch.assert_not_called()
            self.assertEqual(self.wire.tell(), 0)
            self.assertFalse(list((self.cd / "incoming").iterdir()))
        finally:
            os.close(fd)

    @patch("engine.get")
    def test_gateway_probe_requires_javascript_and_stylesheet(self, get):
        def content(origin, path):
            if path == "/healthz":
                return b"ok\n"
            if path in ("/", "/student/index"):
                return index
            return b"asset"

        origin = engine.urlsplit("http://127.0.0.1:5005")
        get.side_effect = content
        index = b'<div id="app"></div><script type="module" src="/static/js/index.js"></script>'
        self.assertFalse(engine.probe(18002, origin))
        index += b'<link rel="stylesheet" href="/static/css/index.css">'
        self.assertTrue(engine.probe(18002, origin))

    def test_lock_prevents_second_transaction(self):
        with (self.cd / "deploy.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                engine.deploy(self.cd, Mock(), SHA, TASK, self.wire)

    def test_stale_release_cannot_touch_live_container(self):
        (self.cd / "image.env").write_text(json.dumps(dict(
            commit_sha="e"*40, deployment_id="gha-99-1", image_digest=DIGEST,
            image_id=DIGEST, result="healthy")))
        docker = Mock()
        with self.assertRaisesRegex(ValueError, "stale"):
            engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        self.assertEqual(docker.mock_calls, [])

    def test_double_unpack_delivers_identical_files(self):
        dest = self.root / "root-packet"
        dest.mkdir()

        def dispatch(cd, sha, task, stream):
            self.assertEqual((cd, sha, task), (self.cd, SHA, TASK))
            protocol.unpack(stream, dest)

        protocol.receive(f"submit {SHA} {TASK}", self.wire, self.cd, dispatch)
        for name in protocol.LIMITS:
            self.assertEqual((dest / name).read_bytes(), (self.folder / name).read_bytes())

    def test_signed_manifest_with_invalid_digest_is_rejected(self):
        self.set_manifest(digest="sha256:invalid")
        with self.assertRaisesRegex(ValueError, "invalid digest"):
            self.verify()

    def test_incompatible_wire_header_stops_before_dispatch(self):
        dispatch = Mock()
        wire = io.BytesIO(self.wire.getvalue().replace(b"TAV1 4", b"TAV2 4", 1))
        with self.assertRaisesRegex(ValueError, "invalid protocol"):
            protocol.receive(f"submit {SHA} {TASK}", wire, self.cd, dispatch)
        dispatch.assert_not_called()

    def test_bootstrap_rejects_missing_mismatch_and_existing_container(self):
        permit = self.cd / "bootstrap.sha"
        for contents, live, error, report in (
            (None, None, FileNotFoundError, "file=bootstrap.sha"),
            (f"{SHA} sha256:{'e' * 64}\n", None, engine.BootstrapError, "bootstrap-sha-or-digest-mismatch"),
            (f"{SHA} {DIGEST}\n", {"existing": True}, engine.BootstrapError, "bootstrap-container-exists"),
        ):
            with self.subTest(report=report):
                if contents is not None:
                    permit.write_text(contents)
                self.wire.seek(0)
                docker = Mock()
                docker.live.return_value = live
                with self.assertRaises(error):
                    try:
                        engine.deploy(self.cd, docker, SHA, TASK, self.wire)
                    except error as exc:
                        diagnostic = engine.deployment_diagnostic(exc, Path(engine.__file__).parent)
                        self.assertIn("at bootstrap-authorization", diagnostic)
                        self.assertIn("function=check_bootstrap", diagnostic)
                        if contents is not None:
                            self.assertIn(report, diagnostic)
                            self.assertEqual(permit.read_text(), contents)
                        else:
                            self.assertIn("errno=2", diagnostic)
                            self.assertIn(report, engine.deployment_diagnostic(exc, self.cd))
                        raise
                docker.config.assert_not_called()
                docker.load.assert_not_called()
                docker.up.assert_not_called()

    @patch("engine.decompress")
    @patch("engine.verify_archive", return_value=(CONFIG, DIGEST, [DIGEST]))
    def test_first_install_commits_and_rejects_replayed_task(self, verify, decompress):
        permit = self.cd / "bootstrap.sha"
        permit.write_text(f"{SHA} {DIGEST}\n")
        docker = Mock()
        docker.live.return_value = None
        docker.load.return_value = DIGEST
        engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        self.assertEqual(engine.record(self.cd / "image.env")["commit_sha"], SHA)
        self.assertFalse(permit.exists())
        self.assertFalse((self.cd / "pending.json").exists())
        self.wire.seek(0)
        with self.assertRaisesRegex(ValueError, "replayed"):
            engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        docker.up.assert_called_once()

    @patch("engine.decompress")
    @patch("engine.verify_archive", return_value=(CONFIG, DIGEST, [DIGEST]))
    def test_prestart_failures_keep_first_install_permit(self, verify, decompress):
        permit = self.cd / "bootstrap.sha"
        for operation in ("config", "load"):
            with self.subTest(operation=operation):
                permit.write_text(f"{SHA} {DIGEST}\n")
                self.wire.seek(0)
                docker = Mock()
                docker.live.return_value = None
                getattr(docker, operation).side_effect = subprocess.CalledProcessError(9, ["fixture"])
                with self.assertRaises(subprocess.CalledProcessError):
                    engine.deploy(self.cd, docker, SHA, TASK, self.wire)
                self.assertTrue(permit.exists())
                docker.up.assert_not_called()
                self.assertFalse((self.cd / "pending.json").exists())

    @patch("engine.decompress")
    @patch("engine.verify_archive", return_value=(CONFIG, DIGEST, [DIGEST]))
    def test_start_failure_restores_previous_version(self, verify, decompress):
        previous = dict(commit_sha=OLD, deployment_id="gha-11-1", image_digest=DIGEST,
                        image_id=DIGEST, result="healthy")
        engine.atomic(self.cd / "image.env", previous)
        docker = Mock()
        docker.image_id.return_value = DIGEST
        docker.load.return_value = DIGEST
        docker.up.side_effect = [subprocess.CalledProcessError(9, ["fixture"]), None]
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        self.assertEqual(raised.exception.deployment_stage, "start")
        self.assertEqual(docker.up.call_args.args, (previous,))
        self.assertEqual(engine.record(self.cd / "image.env"), previous)
        self.assertFalse((self.cd / "pending.json").exists())

    def test_pending_transaction_reconciled_before_new_deployment(self):
        previous = dict(commit_sha=OLD, deployment_id="gha-11-1", image_digest=DIGEST,
                        image_id=DIGEST, result="healthy")
        journal = self.cd / "pending.json"
        journal.write_text(json.dumps(dict(previous=previous, deployment_id="gha-13-1")))
        docker = Mock()
        with self.assertRaisesRegex(RuntimeError, "interrupted deployment reconciled"):
            engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        docker.up.assert_called_once_with(previous)
        docker.load.assert_not_called()
        self.assertFalse(journal.exists())

    def test_diagnostic_does_not_leak_exception_contents(self):
        error = subprocess.CalledProcessError(
            17, ["fixture", "secret-argument"], output="secret-output", stderr="secret-stderr"
        )
        error.deployment_stage = "compose-config"
        report = engine.deployment_diagnostic(error, self.cd)
        self.assertIn("CalledProcessError at compose-config", report)
        self.assertIn("exit=17", report)
        self.assertNotIn("secret", report)
        error = FileNotFoundError(2, "secret-message", "/untrusted/secret-filename")
        self.assertNotIn("secret", engine.deployment_diagnostic(error, self.cd))

    @patch("engine.decompress")
    @patch("engine.verify_archive", return_value=(CONFIG, DIGEST, [DIGEST]))
    def test_first_install_failure_cleans_candidate(self, verify, decompress):
        (self.cd / "bootstrap.sha").write_text(f"{SHA} {DIGEST}\n")
        docker = Mock()
        docker.live.side_effect = [None, {"test": "container"}]
        docker.load.return_value = DIGEST
        docker.healthy.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        self.assertFalse((self.cd / "pending.json").exists())
        self.assertFalse((self.cd / "image.env").exists())
        self.assertEqual(json.loads((self.cd / "logs" / f"{TASK}.json").read_text())["result"], "bootstrap_failed")
        self.assertEqual(docker.compose.call_args.args[1:], ("rm", "--stop", "--force", "frontend"))

    @patch("engine.decompress")
    @patch("engine.verify_archive", return_value=(CONFIG, DIGEST, [DIGEST]))
    def test_failed_rollback_preserves_journal(self, verify, decompress):
        before = dict(commit_sha=OLD, deployment_id="gha-11-1", image_digest=DIGEST,
                      image_id=DIGEST, result="healthy")
        engine.atomic(self.cd / "image.env", before)
        docker = Mock()
        docker.load.return_value = DIGEST
        docker.image_id.return_value = DIGEST
        docker.healthy.side_effect = [None, TimeoutError, TimeoutError]
        with self.assertRaises(TimeoutError):
            engine.deploy(self.cd, docker, SHA, TASK, self.wire)
        self.assertTrue((self.cd / "pending.json").exists())
        self.assertEqual(engine.record(self.cd / "image.env"), before)
        self.assertEqual(json.loads((self.cd / "logs" / f"{TASK}.json").read_text())["result"], "rollback_failed")


class ImportChecks(unittest.TestCase):
    def test_import_rejects_wrong_layers_id_or_missing_reference(self):
        docker = engine.Docker(None, origin="unused")
        config = "sha256:" + CONFIG
        version = dict(image_digest=DIGEST, config_digest=config, diff_ids=[DIGEST])
        for driver, image, layers in (("overlay2", DIGEST, [DIGEST]), ("overlay2", config, []),
                                      ("overlayfs", DIGEST, [DIGEST]), ("overlayfs", DIGEST, [])):
            docker.run = Mock(side_effect=["", driver, json.dumps([image, layers, []])])
            with self.assertRaises(ValueError) as failure:
                docker.load("archive", version)
            self.assertEqual(failure.exception.deployment_stage, "image-inspect")

    @patch.dict(os.environ, GITHUB_SHA=SHA, RELEASE_SHA=SHA, RELEASE_DIGEST=DIGEST, RUNNER_TEMP="/tmp",
                GITHUB_RUN_ID="21", GITHUB_RUN_ATTEMPT="1", GITHUB_REF="refs/heads/main",
                GITHUB_REPOSITORY="nanxun00/TeachingAidSystem", GITHUB_EVENT_NAME="push")
    def test_safe_signing_errors(self):
        for secret, message in (("", "missing or empty"), ("not-a-real-key", "unreadable")):
            with patch.dict(os.environ, VUE_DEPLOY_SIGNING_PRIVATE_KEY=secret):
                with self.assertRaisesRegex(runner.SigningError, message) as failure:
                    runner.main("sign")
                self.assertNotIn("not-a-real-key", str(failure.exception))
