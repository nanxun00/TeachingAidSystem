"""No production paths, SSH connections, Docker daemon or database required."""
from contextlib import redirect_stderr, redirect_stdout
import errno
import fcntl
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "cd"))
import engine
import image
import protocol as p
import runner
sys.path.insert(0, str(BASE))
import admin

SHA = "a" * 40
OLD = "b" * 40
TASK = "gha-123-1"
COMMAND = f"submit {SHA} {TASK}"
TIME = "2026-01-01T00:00:00Z"


class Package(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cd = Path(temp.name)
        for name in p.CODE:
            shutil.copy(BASE / "cd" / name, self.cd)
        for name in ("release-compose.yaml", "compose.yaml"):
            shutil.copy(BASE / "compose.yaml", self.cd / name)
        for name in ("releases", "backups", "logs", "incoming", "consumed", "payload"):
            (self.cd / name).mkdir(mode=0o700)
        self.folder = self.cd / "payload"
        self.key = self.cd / "ephemeral"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key], check=True)
        self.signers = self.cd / "allowed_signers"
        self.signers.write_text(f'{p.IDENTITY} namespaces="{p.NAMESPACE}" ' +
                                self.key.with_suffix(".pub").read_text())
        labels = {"org.opencontainers.image." + k: v for k, v in
                  dict(source=p.SOURCE, revision=SHA, version=SHA, title="teaching-aid-java").items()}
        config = p.canonical(dict(os="linux", architecture="amd64", created=TIME,
                                  rootfs=dict(type="layers", diff_ids=[image.digest(b"layer")]),
                                  config={"User": "10001:10001", "Labels": labels}))
        blobs = {image.digest(b): b for b in (config, b"layer")}
        self.blobs = blobs
        conf, layer = [dict(size=len(v), digest=k) for k, v in blobs.items()]
        self.raw = p.canonical(dict(schemaVersion=2, mediaType=image.TYPES[0], config=conf, layers=[layer]))
        self.digest = image.digest(self.raw)
        self.pack = self.folder / "image.pack"
        image.pack(self.pack, self.raw, self.digest, SHA, lambda d: io.BytesIO(blobs[d]))
        (self.folder / "allowed-versions").write_text(SHA + "\n" + OLD + "\n")
        runner.write_manifest(self.folder, SHA, TASK, self.digest, TIME)
        self.path = self.folder / "manifest.json"
        self.meta = json.loads(self.path.read_bytes())
        runner.sign(self.folder, self.key.read_text())
        self.wire = io.BytesIO()
        p.send(self.folder, self.wire)
        self.wire.seek(0)
        self.docker = Mock()
        self.docker.live.return_value = None
        self.docker.load.return_value = image.digest(b"candidate")
        self.docker.image_id.return_value = image.digest(b"previous")
        self.previous = dict(commit_sha=OLD, deployment_id="gha-100-1", result="healthy",
                             image_digest=image.digest(b"old"), image_id=self.docker.image_id.return_value)
        self.state = self.cd / "image.env"
        self.journal = self.cd / "pending.json"
        self.log = self.cd / "logs" / (TASK + ".json")
        self.authorization = self.cd / "authorization.json"
        self.authorize(True)
        engine.atomic(self.state, self.previous)

    def verify(self):
        return p.verify(self.folder, self.cd, SHA, TASK)

    def deploy(self):
        self.wire.seek(0)
        engine.deploy(self.cd, self.docker, SHA, TASK, self.wire)

    def record(self):
        return self.cd / "consumed" / TASK

    def authorize(self, enabled=True):
        self.authorization.write_bytes(p.canonical({"enabled": enabled}))
        self.authorization.chmod(0o600)

    def resign(self, meta):
        self.path.write_bytes(p.canonical(meta))
        (self.folder / "manifest.sig").unlink()
        runner.sign(self.folder, self.key.read_text())

    def wire_for(self, task, sha=SHA):
        folder = self.cd / ("payload-" + task)
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(mode=0o700)
        shutil.copy(self.folder / "image.pack", folder / "image.pack")
        (folder / "allowed-versions").write_text(SHA + "\n" + OLD + "\n")
        runner.write_manifest(folder, sha, task, self.digest, TIME)
        runner.sign(folder, self.key.read_text())
        wire = io.BytesIO()
        p.send(folder, wire)
        return wire.getvalue()

    def test_signature_and_archive(self):
        meta, _ = self.verify()
        image.oci_archive(self.folder, meta, self.cd / "image.tar")

    def test_signature_expired(self):
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        meta = dict(
            self.meta,
            issued_at=(now - timedelta(hours=2)).isoformat(),
            expires_at=(now - timedelta(hours=1)).isoformat()
        )
        self.path.write_bytes(p.canonical(meta))
        (self.folder / "manifest.sig").unlink()
        runner.sign(self.folder, self.key.read_text())

        self.assertRaisesRegex(ValueError, "expired", self.verify)

    def test_signature_from_future(self):
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        meta = dict(
            self.meta,
            issued_at=(now + timedelta(minutes=10)).isoformat(),
            expires_at=(now + timedelta(minutes=70)).isoformat()
        )
        self.path.write_bytes(p.canonical(meta))
        (self.folder / "manifest.sig").unlink()
        runner.sign(self.folder, self.key.read_text())

        self.assertRaisesRegex(ValueError, "future", self.verify)

    def test_signature_lifetime_too_long(self):
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        meta = dict(
            self.meta,
            issued_at=now.isoformat(),
            expires_at=(now + timedelta(hours=24)).isoformat()
        )
        self.path.write_bytes(p.canonical(meta))
        (self.folder / "manifest.sig").unlink()
        runner.sign(self.folder, self.key.read_text())

        self.assertRaisesRegex(ValueError, "lifetime", self.verify)

    def test_signature_clock_skew(self):
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        self.resign(dict(self.meta, issued_at=(now + timedelta(seconds=30)).isoformat(),
                         expires_at=(now + timedelta(minutes=60)).isoformat()))
        self.verify()
        self.resign(dict(self.meta, issued_at=(now + timedelta(seconds=90)).isoformat(),
                         expires_at=(now + timedelta(minutes=60)).isoformat()))
        self.assertRaisesRegex(ValueError, "future", self.verify)

    def test_signature_window_missing_or_non_utc(self):
        self.resign(dict(self.meta, issued_at="2026-01-01T00:00:00+08:00",
                         expires_at="2026-01-01T01:00:00+08:00"))
        self.assertRaisesRegex(ValueError, "UTC", self.verify)
        self.resign(dict(self.meta, issued_at="bad", expires_at="2026-01-01T01:00:00+00:00"))
        self.assertRaisesRegex(ValueError, "invalid signature timestamp", self.verify)
        meta = dict(self.meta)
        del meta["issued_at"]
        self.resign(meta)
        self.assertRaisesRegex(ValueError, "missing signature timestamps", self.verify)

    def test_bad_signature(self):
        (self.folder / "manifest.sig").write_text("invalid")
        self.assertRaises(subprocess.CalledProcessError, self.verify)

    def test_namespace(self):
        with patch.object(p, "NAMESPACE", "unrelated"):
            self.assertRaises(subprocess.CalledProcessError, self.verify)

    def test_principal(self):
        with patch.object(p, "IDENTITY", "python-deploy"):
            self.assertRaises(subprocess.CalledProcessError, self.verify)

    def test_tampered_manifest(self):
        self.path.write_bytes(self.path.read_bytes() + b" ")
        self.assertRaises(subprocess.CalledProcessError, self.verify)

    def test_signed_wrong_metadata(self):
        for key, value in dict(image="other", environment="test", architecture="arm64",
                               protocol_version=1, commit_sha=OLD, deployment_id="gha-3-1").items():
            with self.subTest(field=key):
                self.path.write_bytes(p.canonical(dict(self.meta, **{key: value})))
                (self.folder / "manifest.sig").unlink()
                runner.sign(self.folder, self.key.read_text())
                self.assertRaises(ValueError, self.verify)

    def test_approved_code_and_template(self):
        for name in (*p.CODE, "compose.yaml", "release-compose.yaml"):
            file = self.cd / name
            saved = file.read_bytes()
            file.write_bytes(saved + b" ")
            self.assertRaises(ValueError, self.verify)
            file.write_bytes(saved)

    def rejected_before_consumption(self, reason, location):
        self.wire.seek(0)
        def dispatch(cd, sha, task, packet):
            engine.deploy(cd, self.docker, sha, task, packet)

        with redirect_stderr(io.StringIO()):
            try:
                p.receive(COMMAND, self.wire, self.cd, dispatch)
            except ValueError as error:
                self.assertIn(reason, str(error))
                message = engine.failure_message(error)
            else:
                self.fail("expected rejection")
        self.assertTrue(message.startswith("Java deployment failed: ValueError [transaction] "))
        self.assertRegex(message, location + r":[0-9]+$")
        self.assertNotIn(str(self.cd), message)
        self.assertNotIn("PRIVATE", message)
        self.assertFalse(any((self.cd / "incoming").iterdir()))
        self.assertFalse(list(self.cd.glob(".deploy.*")))
        for path in (self.record(), self.journal, self.log, self.cd / "releases" / TASK):
            self.assertFalse(path.exists())
        self.assertEqual(self.docker.mock_calls, [])
        return message

    def test_signed_installation_drift_and_payload_have_distinct_locations(self):
        script = self.cd / "engine.py"
        original = script.read_bytes()
        script.write_bytes(original + b"\n")
        drift = self.rejected_before_consumption("approved code", "protocol.py:verify")
        script.write_bytes(original)
        self.pack.write_bytes(b"PRIVATE")
        self.wire = io.BytesIO()
        p.send(self.folder, self.wire)  # valid transport checksums, unchanged signed manifest
        payload = self.rejected_before_consumption("signed payload", "protocol.py:verify")
        self.assertNotEqual(drift, payload)

    def test_transaction_diagnostics_for_authorization_record_and_ancestry(self):
        self.authorization.write_bytes(b'{"enabled": true}\n')
        self.rejected_before_consumption("invalid deployment authorization", "engine.py:require_authorized")
        self.authorize()
        engine.atomic(self.state, dict(self.previous, result="PRIVATE"))
        self.rejected_before_consumption("invalid version record", "engine.py:record")
        engine.atomic(self.state, dict(self.previous, commit_sha="c" * 40))
        self.rejected_before_consumption("divergent release", "engine.py:deploy")

    def test_transaction_does_not_echo_parser_errors(self):
        self.resign(dict(self.meta, build_time="PRIVATE"))
        self.wire = io.BytesIO()
        p.send(self.folder, self.wire)
        self.rejected_before_consumption("PRIVATE", "protocol.py:verify")

    def test_redis_network_must_match_signed_template(self):
        for name in ("compose.yaml", "release-compose.yaml"):
            path = self.cd / name
            original = path.read_bytes()
            changed = original.replace(b"teaching-aid-java-redis", b"wrong-redis-network")
            self.assertNotEqual(original, changed)
            path.write_bytes(changed)
            self.assertRaises(ValueError, self.verify)
            path.write_bytes(original)

    def test_reject_other_ssh_users_before_key_access(self):
        for user in ("java-cd", "root"):
            self.assertRaisesRegex(ValueError, "invalid SSH endpoint", runner.deliver, self.folder,
                                   SHA, TASK, self.digest, "local.invalid", "22", user, "", "")

    def test_reused_key(self):
        self.assertRaises(ValueError, runner.deliver, self.folder, SHA, TASK, self.digest, "local.invalid",
                          "22", "hit", "", self.key.read_text())

    def test_ghcr_tag_changed(self):
        token = io.BytesIO(b'{"token":"fixture"}')
        response = io.BytesIO(self.raw)
        response.headers = {"Docker-Content-Digest": self.digest}
        with patch.object(runner, "build_opener") as client:
            client.return_value.open.side_effect = [token, response]
            self.assertRaisesRegex(ValueError, "SHA tag", runner.prepare, self.cd / "download",
                                   SHA, TASK, image.digest(b"other"), "fixture", "fixture")

    def test_runner_round_trip_without_server_runner(self):
        folder = self.cd / "download"
        token = io.BytesIO(b'{"token":"fixture"}')
        manifest = io.BytesIO(self.raw)
        manifest.headers = {"Docker-Content-Digest": self.digest}
        with patch.object(runner, "build_opener") as client, patch.object(subprocess, "run") as git:
            client.return_value.open.side_effect = [token, manifest, *map(io.BytesIO, self.blobs.values())]
            git.side_effect = lambda cmd, stdout, **kw: stdout.write((SHA + "\n").encode())
            runner.prepare(folder, SHA, TASK, self.digest, "fixture", "private-token")
        runner.sign(folder, self.key.read_text())
        self.assertFalse((self.cd / "runner.py").exists())
        key = self.cd / "login"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
        run = subprocess.run

        def dispatch(cd, sha, task, packet):
            dest = cd / "verified"
            dest.mkdir()
            p.unpack(packet, folder=dest)
            p.verify(dest, cd, sha, task)

        def local(cmd, **kwargs):
            if cmd[0] != "ssh":
                return run(cmd, **kwargs)
            p.receive(cmd[-1], kwargs["stdin"], self.cd, dispatch)
            return subprocess.CompletedProcess(cmd, 0, receipt)

        receipt = f"VERIFIED {TASK} {SHA} {self.digest}\n".encode()
        out, err = io.StringIO(), io.StringIO()
        with patch.object(subprocess, "run", side_effect=local), redirect_stderr(err), redirect_stdout(out):
            runner.deliver(folder, SHA, TASK, self.digest, "local.invalid", "22", "hit", "", key.read_text())
        self.assertEqual(out.getvalue().encode(), receipt)
        log = err.getvalue()
        for marker in ("packet-ready", "ssh-start", "receive-start", "upload-complete", "eof",
                       "receive-complete", "dispatch-end", "ssh-end"):
            self.assertIn("java-cd " + marker, log)
        for name in p.LIMITS:
            self.assertIn(f"received {name} bytes={(folder / name).stat().st_size} sha256=ok hash_ms=", log)
        for secret in ("private-token", "PRIVATE KEY", self.digest, "local.invalid"):
            self.assertNotIn(secret, log)

    def test_manual_restore_preserves_baseline(self):
        self.authorize(False)
        engine.atomic(self.cd / "backups/image.env", self.previous)
        self.docker.live.return_value = {
            "State": {"Status": "exited"}, "Image": self.previous["image_id"],
            "Config": {"Image": engine.image_ref(self.previous)}}
        before = self.state.read_bytes()
        admin.restore(self.cd, self.docker, OLD, self.previous["image_id"])
        self.assertEqual([call[0] for call in self.docker.method_calls],
                         ["live", "image_id", "admit", "up", "healthy"])
        self.docker.healthy.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            admin.restore(self.cd, self.docker, OLD, self.previous["image_id"])
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual((self.cd / "backups/image.env").read_bytes(), before)
        self.assertFalse(self.record().exists())

    def test_manual_restore_fails_closed(self):
        def restore():
            admin.restore(self.cd, self.docker, OLD, self.previous["image_id"])

        self.assertRaises(ValueError, restore)
        self.authorize(False)
        self.assertRaises(ValueError, restore)
        engine.atomic(self.cd / "backups/image.env", self.previous)
        self.journal.touch()
        self.assertRaises(ValueError, restore)
        self.journal.unlink()
        self.docker.live.return_value = {"State": {"Status": "running"}}
        self.assertRaises(ValueError, restore)
        self.assertRaises(ValueError, admin.restore, self.cd, self.docker, SHA, self.previous["image_id"])
        (self.cd / "compose.yaml").write_text("drift")
        self.assertRaisesRegex(ValueError, "template", restore)
        self.docker.up.assert_not_called()

    def test_restore_refuses_missing_image_and_failed_database_admission(self):
        self.authorize(False)
        engine.atomic(self.cd / "backups/image.env", self.previous)
        self.docker.live.return_value = {
            "State": {"Status": "exited"}, "Image": self.previous["image_id"],
            "Config": {"Image": engine.image_ref(self.previous)}}
        self.docker.image_id.return_value = image.digest(b"wrong")
        self.assertRaises(ValueError, admin.restore, self.cd, self.docker, OLD, self.previous["image_id"])
        self.docker.admit.assert_not_called()
        self.docker.image_id.return_value = self.previous["image_id"]
        self.docker.admit.side_effect = ValueError("database admission failed")
        self.assertRaisesRegex(ValueError, "admission failed", admin.restore,
                               self.cd, self.docker, OLD, self.previous["image_id"])
        self.docker.up.assert_not_called()

        self.docker.admit.side_effect = lambda version: self.authorize(True)
        self.assertRaisesRegex(ValueError, "disable deployment", admin.restore,
                               self.cd, self.docker, OLD, self.previous["image_id"])
        self.docker.up.assert_not_called()

    def test_corrupt_frame_reports_failure_without_dispatch(self):
        data = bytearray(self.wire.getvalue())
        data[-1] ^= 1
        dispatch = Mock()
        log = io.StringIO()
        with redirect_stderr(log), self.assertRaisesRegex(ValueError, "corrupt frame"):
            p.receive(COMMAND, io.BytesIO(data), self.cd, dispatch)
        self.assertIn("sha256=failed", log.getvalue())
        self.assertNotIn("upload-complete", log.getvalue())
        dispatch.assert_not_called()

    def test_receipt_required(self):
        key = self.cd / "login"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
        login = key.read_text()
        from subprocess import run
        def local_only(cmd, **options):
            if cmd[0] != "ssh":
                return run(cmd, **options)
            self.assertIn("StrictHostKeyChecking=yes", cmd)
            self.assertEqual(cmd[cmd.index("-l") + 1], "hit")
            self.assertIn("ClearAllForwardings=yes", cmd)
            self.assertEqual(cmd[-1], COMMAND)
            return subprocess.CompletedProcess(cmd, 0, b"VERIFIED wrong\n")
        with patch.object(runner.subprocess, "run", side_effect=local_only):
            self.assertRaisesRegex(ValueError, "receipt", runner.deliver, self.folder, SHA, TASK,
                                   self.digest, "local.invalid", "22", "hit", "", login)

    def test_pinned_image_references(self):
        manifest, config = self.digest, image.digest(b"config")
        self.assertEqual(engine.image_ref(dict(image_digest=manifest)), p.IMAGE + "@" + manifest)
        self.assertEqual(engine.image_ref(dict(image_digest=manifest, image_id=manifest,
                                               config_digest=config)), p.IMAGE + "@" + manifest)
        self.assertEqual(engine.image_ref(dict(image_digest=manifest, image_id=config,
                                               config_digest=config)), config)
        for version in (dict(image_digest="latest"),
                        dict(image_digest=manifest, image_id="latest", config_digest="latest")):
            self.assertRaises(ValueError, engine.image_ref, version)

    def test_import_failure_stage_before_journal(self):
        docker = engine.Docker(self.cd)
        for phase, responses in (("image-load", []), ("image-inspect", ["loaded"])):
            failure = subprocess.CalledProcessError(1, ["docker"], stderr="private-test-output")
            with patch.object(docker, "run", side_effect=[*responses, failure]):
                with self.assertRaises(subprocess.CalledProcessError) as result:
                    docker.load(self.pack, self.meta)
            self.assertEqual(result.exception.deployment_stage, phase)
        self.docker.load.side_effect = failure
        self.assertRaises(subprocess.CalledProcessError, self.deploy)
        self.assertTrue(self.record().is_file())
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.log.exists())
        self.docker.up.assert_not_called()
        self.assertEqual(engine.record(self.state), self.previous)

    def test_bad_digest(self):
        bad = dict(self.meta, image_digest=image.digest(b"x"))
        self.assertRaises(ValueError, image.oci_archive, self.folder, bad, self.cd / "bad.tar")

    def test_tag_mismatch(self):
        bad = dict(self.meta, commit_sha=OLD)
        self.assertRaises(ValueError, image.oci_archive, self.folder, bad, self.cd / "bad.tar")

    def test_corrupt_layer_and_checksum(self):
        self.pack.write_bytes(self.pack.read_bytes()[:-1] + b"x")
        self.assertRaises(ValueError, self.verify)
        self.assertRaises(ValueError, image.oci_archive, self.folder, self.meta, self.cd / "bad.tar")

    def test_receiver(self):
        calls = []
        p.receive(COMMAND, self.wire, self.cd, lambda c, s, t, f: calls.append((s, t, f.read())))
        self.assertEqual(calls, [(SHA, TASK, self.wire.getvalue())])
        self.assertFalse(list((self.cd / "incoming").iterdir()))

    def test_receiver_rejects_inexact_mode_and_acl(self):
        incoming = self.cd / "incoming"
        trap = Mock()
        for mode in (0o500, 0o1700, 0o755):
            incoming.chmod(mode)
            self.assertRaisesRegex(ValueError, "unsafe staging", p.receive,
                                   COMMAND, self.wire, self.cd, trap)
        incoming.chmod(0o700)
        with patch.object(p.os, "getxattr", return_value=b"acl"):
            self.assertRaisesRegex(ValueError, "ACL", p.receive,
                                   COMMAND, self.wire, self.cd, trap)
        trap.assert_not_called()
        self.assertFalse(list(incoming.iterdir()))

    def test_executable_denies_shell(self):
        for request in ("", "sh", "scp -t file", COMMAND+"\n", COMMAND+"; id", "submit ../ gha-1-1"):
            r = subprocess.run([BASE / "cd/receive"], env={"SSH_ORIGINAL_COMMAND": request},
                               capture_output=True, input=b"")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(b"rejected: ValueError", r.stderr)

    def reject(self, data):
        trap = Mock()
        with self.assertRaises(ValueError):
            p.receive(COMMAND, io.BytesIO(data), self.cd, trap)
        trap.assert_not_called()
        self.assertFalse(list((self.cd / "incoming").iterdir()))

    def test_count_and_extra(self):
        self.reject(b"TAJ1 5\n")
        self.reject(self.wire.getvalue() + b"extra")

    def test_traversal_and_names(self):
        for name in (b"../engine.py", b"/tmp/a", b"manifest.sig", b"deploy.sh"):
            self.reject(self.wire.getvalue().replace(b"manifest.json", name, 1))

    def test_size(self):
        self.reject(p.HEADER + b"manifest.json 16385 " + b"a"*64 + b"\n")

    def test_truncated_or_changed(self):
        self.reject(self.wire.getvalue()[:-1])
        self.reject(self.wire.getvalue()[:-1] + b"x")

    def test_symlink_and_active_id(self):
        stage = self.cd / "incoming" / TASK
        stage.symlink_to(self.folder)
        self.assertRaises(FileExistsError, p.receive, COMMAND, self.wire, self.cd)
        stage.unlink()
        stage.mkdir()
        self.assertRaises(FileExistsError, p.receive, COMMAND, self.wire, self.cd)
        (stage / "manifest.json").symlink_to(self.state)
        self.assertRaises(FileExistsError, p.unpack, self.wire, stage)
        self.assertEqual(engine.record(self.state), self.previous)

    def test_lock(self):
        with (self.cd / "deploy.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertRaises(BlockingIOError, self.deploy)
        self.docker.load.assert_not_called()

    def test_success_and_replay(self):
        self.deploy()
        self.assertEqual(engine.record(self.state)["image_digest"], self.digest)
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.up.assert_called_once()

    def test_duplicate_or_divergent_commit(self):
        for sha in (SHA, "d"*40):
            engine.atomic(self.state, dict(self.previous, commit_sha=sha))
            self.assertRaisesRegex(ValueError, "duplicate", self.deploy)
        self.docker.load.assert_not_called()

    def test_bootstrap_requires_pin(self):
        self.state.unlink()
        self.assertRaises(FileNotFoundError, self.deploy)
        (self.cd / "bootstrap.sha").write_text(SHA + " " + image.digest(b"wrong"))
        self.assertRaises(ValueError, self.deploy)
        self.docker.load.assert_not_called()

    def rollback(self, failure, startup=False):
        if startup:
            self.docker.up.side_effect = [failure, None]
        else:
            self.docker.healthy.side_effect = [None, failure, None]
        self.assertRaises(type(failure), self.deploy)
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertEqual(self.docker.up.call_args.args[0], self.previous)
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "rolled_back")
        self.assertFalse(self.journal.exists())
        self.docker.compose.assert_not_called()
        self.assertTrue(self.record().is_file())
        self.assertEqual(self.record().stat().st_mode & 0o777, 0o600)
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.assertEqual(self.docker.up.call_count, 2)

    def test_start_failure(self):
        self.rollback(RuntimeError(), True)

    def test_unhealthy(self):
        self.rollback(ValueError())

    def test_timeout(self):
        self.rollback(TimeoutError())

    def test_interruption(self):
        self.rollback(InterruptedError())

    def test_failed_recovery_and_retry(self):
        self.docker.up.side_effect = [RuntimeError(), RuntimeError()]
        self.assertRaises(RuntimeError, self.deploy)
        self.assertTrue(self.journal.exists())
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "rollback_failed")
        pending = json.loads(self.journal.read_bytes())
        self.assertEqual(pending["previous"], self.previous)
        self.assertEqual(pending["deployment_id"], TASK)
        self.assertTrue(self.record().is_file())
        self.docker.up.side_effect = None
        self.assertRaisesRegex(RuntimeError, "reconciled", self.deploy)
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)

    def test_recover_committed_unhealthy_candidate(self):
        candidate = dict(
            self.previous,
            commit_sha=SHA,
            deployment_id=TASK,
            image_digest=self.digest,
            image_id=image.digest(b"candidate")
        )
        txn = dict(candidate, previous=self.previous, result="pending")

        engine.atomic(self.state, candidate)
        engine.atomic(self.cd / "backups/image.env", candidate)
        engine.atomic(self.journal, txn)

        self.docker.healthy.side_effect = [
            ValueError("candidate unhealthy"), None
        ]

        engine.recover(self.cd, self.docker)

        self.docker.up.assert_called_once_with(self.previous)
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertEqual(
            engine.record(self.cd / "backups/image.env"),
            self.previous
        )
        self.assertFalse(self.journal.exists())
        self.assertEqual(
            json.loads(self.log.read_bytes())["result"],
            "rolled_back"
        )

    def test_recover_committed_healthy_candidate(self):
        candidate = dict(
            self.previous,
            commit_sha=SHA,
            deployment_id=TASK
        )
        engine.atomic(self.state, candidate)
        engine.atomic(
            self.journal,
            dict(candidate, previous=self.previous, result="pending")
        )

        engine.recover(self.cd, self.docker)

        self.docker.up.assert_not_called()
        self.assertEqual(engine.record(self.state), candidate)
        self.assertFalse(self.journal.exists())

    def test_restore_record(self):
        self.state.rename(self.cd / "backups/image.env")
        self.docker.admit.side_effect = ValueError()
        self.assertRaises(ValueError, self.deploy)
        self.assertEqual(engine.record(self.state), self.previous)
        self.docker.healthy.assert_called_with(self.previous)

    def test_database_admission_failure_leaves_old_version(self):
        self.docker.admit.side_effect = ValueError("database admission failed")
        self.assertRaisesRegex(ValueError, "database admission", self.deploy)
        self.docker.load.assert_not_called()
        self.docker.up.assert_not_called()
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.load.assert_not_called()

    def test_schema_failure_only_reverts_application(self):
        self.rollback(RuntimeError("simulated schema incompatibility"), True)
        self.assertEqual(self.docker.up.call_count, 2)

    def test_manifest_identity(self):
        self.assertEqual(self.meta["protocol_version"], 2)
        self.assertEqual(self.meta["repository_id"], "1460018098")
        self.assertEqual(self.meta["workflow_run_id"], "123")
        self.assertEqual(self.meta["workflow_run_attempt"], "1")
        self.assertEqual(self.meta["target_id"], "java-production")
        for field in ("issued_at", "expires_at", "repository_id", "workflow_run_id",
                      "workflow_run_attempt", "target_id"):
            self.assertIn(field, self.meta)

    def test_forged_repository_id(self):
        for value in ("1460018099", "0", "1460018098x", 1460018098):
            with self.subTest(value=value):
                self.resign(dict(self.meta, repository_id=value))
                self.assertRaisesRegex(ValueError, "repository", self.verify)

    def test_forged_workflow_run_id(self):
        for value in ("999", "0123", "123x", 123):
            with self.subTest(value=value):
                self.resign(dict(self.meta, workflow_run_id=value))
                self.assertRaisesRegex(ValueError, "workflow", self.verify)

    def test_forged_workflow_run_attempt(self):
        for value in ("2", "01", "1x", 1):
            with self.subTest(value=value):
                self.resign(dict(self.meta, workflow_run_attempt=value))
                self.assertRaisesRegex(ValueError, "workflow", self.verify)

    def test_forged_target_id(self):
        for value in ("java-staging", "python-production", "Java-Production", 1):
            with self.subTest(value=value):
                self.resign(dict(self.meta, target_id=value))
                self.assertRaisesRegex(ValueError, "target", self.verify)

    def test_missing_identity_fields(self):
        for field in ("repository_id", "workflow_run_id", "workflow_run_attempt", "target_id"):
            with self.subTest(field=field):
                meta = dict(self.meta)
                del meta[field]
                self.resign(meta)
                self.assertRaisesRegex(ValueError, "missing identity field " + field, self.verify)

    def test_deployment_id_must_match_task(self):
        self.resign(dict(self.meta, deployment_id="gha-124-1"))
        self.assertRaisesRegex(ValueError, "deployment identity mismatch", self.verify)

    def test_tampered_identity_after_signing(self):
        self.path.write_bytes(p.canonical(dict(self.meta, repository_id="1460018099")))
        self.assertRaises(subprocess.CalledProcessError, self.verify)

    def test_consumed_before_docker_import(self):
        seen = []

        def load(archive, meta):
            record = self.record()
            seen.append(record.is_file())
            self.assertTrue(record.is_file() and not record.is_symlink())
            self.assertEqual(record.stat().st_mode & 0o777, 0o600)
            self.assertEqual((self.cd / "consumed").stat().st_mode & 0o777, 0o700)
            data = json.loads(record.read_bytes())
            self.assertEqual(data["deployment_id"], TASK)
            self.assertEqual(data["commit_sha"], SHA)
            self.assertEqual(data["image_digest"], self.digest)
            self.assertEqual(data["repository_id"], "1460018098")
            self.assertEqual(data["workflow_run_id"], "123")
            self.assertEqual(data["workflow_run_attempt"], "1")
            self.assertEqual(data["target_id"], "java-production")
            return image.digest(b"candidate")

        self.docker.load.side_effect = load
        self.deploy()
        self.assertEqual(seen, [True])

    def test_legacy_release_without_consumed_is_replayed(self):
        (self.cd / "releases" / TASK).mkdir(mode=0o700)
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.load.assert_not_called()
        self.assertIsNone(engine.consumption(self.cd, TASK))

    def test_replayed_task_rejected_after_release_removed(self):
        self.deploy()
        shutil.rmtree(self.cd / "releases" / TASK)
        self.docker.load.reset_mock()
        self.docker.up.reset_mock()
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.load.assert_not_called()
        self.docker.up.assert_not_called()

    def test_consumption_failure_stops_before_docker(self):
        for name in ("replace", "fsync"):
            with self.subTest(failure=name):
                with patch.object(engine.os, name, side_effect=OSError(errno.ENOSPC, "disk full")):
                    with self.assertRaises(OSError):
                        self.deploy()
                self.assertFalse(self.record().exists())
                self.assertFalse(self.journal.exists())
                self.assertFalse((self.cd / "releases" / TASK).exists())
                self.assertEqual(engine.record(self.state), self.previous)
                self.assertEqual(list((self.cd / "consumed").iterdir()), [])
                self.docker.admit.assert_not_called()
                self.docker.load.assert_not_called()
                self.docker.up.assert_not_called()

    def test_consumption_directory_untrusted(self):
        consumed = self.cd / "consumed"
        saved = self.cd / "consumed.saved"
        consumed.rename(saved)
        try:
            self.assertRaises(FileNotFoundError, self.deploy)
            self.docker.load.assert_not_called()
        finally:
            saved.rename(consumed)

        consumed.chmod(0o755)
        try:
            self.assertRaisesRegex(ValueError, "consumption directory", self.deploy)
            self.docker.load.assert_not_called()
        finally:
            consumed.chmod(0o700)

        consumed.rename(saved)
        consumed.symlink_to(saved)
        try:
            self.assertRaisesRegex(ValueError, "consumption directory", self.deploy)
            self.docker.load.assert_not_called()
        finally:
            consumed.unlink()
            saved.rename(consumed)

        record = self.record()
        record.write_bytes(b"{}\n")
        record.chmod(0o644)
        self.assertRaisesRegex(ValueError, "consumption record", self.deploy)
        record.unlink()
        self.docker.load.assert_not_called()
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)

    def test_interrupted_before_image_import_stays_consumed(self):
        with patch.object(engine, "oci_archive", side_effect=InterruptedError("simulated power loss")):
            self.assertRaises(InterruptedError, self.deploy)
        self.assertTrue(self.record().is_file())
        self.assertFalse(self.journal.exists())
        self.assertFalse((self.cd / "releases" / TASK).exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.docker.load.assert_not_called()
        self.docker.up.assert_not_called()
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.load.assert_not_called()
        self.docker.up.assert_not_called()

    def test_interrupted_after_image_import_before_journal(self):
        with patch.object(engine.os, "rename", side_effect=InterruptedError("simulated power loss")):
            self.assertRaises(InterruptedError, self.deploy)
        self.assertTrue(self.record().is_file())
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.docker.load.assert_called_once()
        self.docker.up.assert_not_called()
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.up.assert_not_called()

    def test_new_task_after_interrupted_attempt(self):
        with patch.object(engine, "oci_archive", side_effect=InterruptedError("simulated power loss")):
            self.assertRaises(InterruptedError, self.deploy)
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertFalse(self.journal.exists())
        new_task = "gha-124-1"
        engine.deploy(self.cd, self.docker, SHA, new_task, io.BytesIO(self.wire_for(new_task)))
        self.assertEqual(engine.record(self.state)["deployment_id"], new_task)
        self.assertTrue((self.cd / "consumed" / new_task).is_file())
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)

    def test_concurrent_same_task(self):
        entered, release = threading.Event(), threading.Event()

        def admit(version):
            entered.set()
            self.assertTrue(release.wait(10))

        self.docker.admit.side_effect = admit
        failures = []

        def first():
            try:
                engine.deploy(self.cd, self.docker, SHA, TASK, io.BytesIO(self.wire.getvalue()))
            except BaseException as error:  # noqa: BLE001 - surfaced below
                failures.append(error)

        worker = threading.Thread(target=first)
        worker.start()
        try:
            self.assertTrue(entered.wait(10))
            with self.assertRaises(BlockingIOError):
                engine.deploy(self.cd, self.docker, SHA, TASK, io.BytesIO(self.wire.getvalue()))
        finally:
            release.set()
            worker.join(20)
        self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        self.docker.load.assert_called_once()
        self.docker.up.assert_called_once()
        self.assertEqual([item.name for item in (self.cd / "consumed").iterdir()], [TASK])
        self.assertTrue((self.cd / "releases" / TASK).is_dir())
        self.assertEqual(engine.record(self.state)["deployment_id"], TASK)

    def test_restart_replay_rejected_by_new_process(self):
        self.deploy()
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import engine\n"
            "class NoDocker:\n"
            "    def __getattr__(self, name):\n"
            "        raise AssertionError('docker used: ' + name)\n"
            "try:\n"
            "    engine.deploy(Path(sys.argv[2]), NoDocker(), sys.argv[3], sys.argv[4], sys.stdin.buffer)\n"
            "except ValueError as error:\n"
            "    print(error)\n"
            "    sys.exit(0)\n"
            "sys.exit(2)\n"
        )
        result = subprocess.run([sys.executable, "-B", "-c", script, str(BASE / "cd"), str(self.cd), SHA, TASK],
                                input=self.wire.getvalue(), capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertIn(b"replayed deployment ID", result.stdout)
        self.assertTrue(self.record().is_file())

    def test_recovery_ignores_expired_original_signature(self):
        from datetime import datetime, timedelta, timezone

        candidate = dict(self.previous, commit_sha=SHA, deployment_id=TASK,
                         image_digest=self.digest, image_id=image.digest(b"candidate"))
        engine.atomic(self.journal, dict(candidate, previous=self.previous, result="pending"))
        engine.consume(self.cd, self.meta, SHA, TASK)
        # Recovery must not require the server authorization switch to stay enabled.
        self.authorize(False)
        now = datetime.now(timezone.utc)
        expired = dict(self.meta, issued_at=(now - timedelta(hours=3)).isoformat(),
                       expires_at=(now - timedelta(hours=2)).isoformat())
        self.resign(expired)
        self.assertRaisesRegex(ValueError, "expired", self.verify)
        with patch.object(p, "validate_window", side_effect=AssertionError("signature window checked")):
            engine.recover(self.cd, self.docker)
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "rolled_back")
        self.assertTrue(self.record().is_file())
        self.resign(self.meta)
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        self.docker.up.assert_called_once_with(self.previous)

    def test_recovery_of_expired_task_triggered_by_new_request(self):
        from datetime import datetime, timedelta, timezone

        old = dict(self.previous, deployment_id="gha-99-1")
        engine.atomic(self.journal, dict(old, previous=self.previous, result="pending"))
        engine.consume(self.cd, dict(self.meta, deployment_id="gha-99-1", workflow_run_id="99",
                                     workflow_run_attempt="1"), SHA, "gha-99-1")
        # Authorization revoked + original signature expired: recovery must still run.
        self.authorize(False)
        now = datetime.now(timezone.utc)
        self.resign(dict(self.meta, deployment_id="gha-99-1", workflow_run_id="99",
                         workflow_run_attempt="1",
                         issued_at=(now - timedelta(hours=3)).isoformat(),
                         expires_at=(now - timedelta(hours=2)).isoformat()))
        # The old task signature is expired and cannot authorize anything on its own.
        self.assertRaisesRegex(ValueError, "expired", self.verify)
        new_task = "gha-124-1"
        self.assertRaisesRegex(RuntimeError, "reconciled",
                               lambda: engine.deploy(self.cd, self.docker, SHA, new_task,
                                                     io.BytesIO(self.wire_for(new_task))))
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertTrue(engine.consumption(self.cd, "gha-99-1").is_file())
        self.assertIsNone(engine.consumption(self.cd, new_task))
        self.docker.up.assert_called_once_with(self.previous)
        self.authorize(True)
        engine.deploy(self.cd, self.docker, SHA, new_task, io.BytesIO(self.wire_for(new_task)))
        self.assertEqual(engine.record(self.state)["deployment_id"], new_task)
        self.assertTrue((self.cd / "consumed" / new_task).is_file())
        self.assertTrue(engine.consumption(self.cd, "gha-99-1").is_file())

    def test_recovery_trigger_is_not_consumed(self):
        old = dict(self.previous, deployment_id="gha-99-1")
        engine.atomic(self.journal, dict(old, previous=self.previous, result="pending"))
        engine.consume(self.cd, dict(self.meta, deployment_id="gha-99-1", workflow_run_id="99",
                                     workflow_run_attempt="1"), SHA, "gha-99-1")
        self.assertRaisesRegex(RuntimeError, "reconciled", self.deploy)
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertTrue(engine.consumption(self.cd, "gha-99-1").is_file())
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.deploy()
        self.assertEqual(engine.record(self.state)["deployment_id"], TASK)
        self.assertTrue(self.record().is_file())

    def test_authorization_missing_rejects_new_deploy(self):
        self.authorization.unlink()
        self.assertRaisesRegex(ValueError, "authorization missing", self.deploy)
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.assertFalse(self.record().exists())
        self.assertFalse(self.journal.exists())
        self.assertFalse((self.cd / "releases" / TASK).exists())
        self.assertEqual(engine.record(self.state), self.previous)
        for method in ("admit", "load", "up"):
            getattr(self.docker, method).assert_not_called()

    def test_authorization_disabled_rejects_new_deploy(self):
        self.authorize(False)
        self.assertRaisesRegex(ValueError, "authorization disabled", self.deploy)
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.assertFalse(self.record().exists())
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        for method in ("admit", "load", "up"):
            getattr(self.docker, method).assert_not_called()

    def test_authorization_invalid_or_unsafe_rejected(self):
        bad_contents = (b"", b"enabled\n", b'{"enabled": true}\n',
                        p.canonical({"enabled": "true"}), p.canonical({"enabled": True, "extra": 1}),
                        p.canonical({"enabled": 1}), p.canonical(["enabled"]))
        for data in bad_contents:
            with self.subTest(content=data):
                self.authorization.write_bytes(data)
                self.authorization.chmod(0o600)
                self.assertRaisesRegex(ValueError, "invalid deployment authorization", self.deploy)
        self.authorize(True)
        self.authorization.chmod(0o644)
        self.assertRaisesRegex(ValueError, "unsafe deployment authorization", self.deploy)
        self.authorize(True)
        saved = self.cd / "authorization.saved"
        self.authorization.rename(saved)
        self.authorization.symlink_to(saved)
        self.assertRaisesRegex(ValueError, "unsafe deployment authorization", self.deploy)
        self.authorization.unlink()
        self.authorization.mkdir(mode=0o700)
        self.assertRaisesRegex(ValueError, "unsafe deployment authorization", self.deploy)
        self.authorization.rmdir()
        saved.rename(self.authorization)
        self.authorize(True)
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        for method in ("admit", "load", "up"):
            getattr(self.docker, method).assert_not_called()

    def test_authorization_revoked_during_admission_prevents_import(self):
        def admit(version):
            self.authorize(False)

        self.docker.admit.side_effect = admit
        self.assertRaisesRegex(ValueError, "authorization disabled", self.deploy)
        self.assertTrue(self.record().is_file())
        self.assertFalse(self.journal.exists())
        self.assertFalse((self.cd / "releases" / TASK).exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.docker.load.assert_not_called()
        self.docker.up.assert_not_called()

    def test_expired_during_archive_prevents_import(self):
        with patch.object(engine, "validate_window", side_effect=ValueError("expired")):
            self.assertRaisesRegex(ValueError, "expired", self.deploy)
        self.docker.load.assert_not_called()
        self.docker.up.assert_not_called()
        self.assertTrue(self.record().exists())
        self.assertFalse(self.journal.exists())

    def test_authorization_revoked_during_import_rejects_start(self):
        def load(archive, meta):
            self.authorize(False)
            return image.digest(b"candidate")

        self.docker.load.side_effect = load
        self.assertRaisesRegex(ValueError, "authorization disabled", self.deploy)
        self.docker.load.assert_called_once()
        self.docker.up.assert_not_called()
        self.assertTrue(self.record().is_file())
        self.assertFalse(self.journal.exists())
        self.assertFalse((self.cd / "releases" / TASK).exists())
        self.assertEqual(engine.record(self.state), self.previous)

    def test_authorization_revoked_after_journal_allows_rollback(self):
        def up(version):
            if version["deployment_id"] == TASK:
                self.authorize(False)
                raise RuntimeError("revoked during start")
            return None

        self.docker.up.side_effect = up
        self.assertRaisesRegex(RuntimeError, "revoked during start", self.deploy)
        self.assertEqual(self.docker.up.call_args.args[0], self.previous)
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "rolled_back")
        self.assertFalse(self.journal.exists())
        self.assertTrue(self.record().is_file())
        self.assertFalse(json.loads(self.authorization.read_bytes())["enabled"])
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)

    def test_authorization_revoked_during_health_rolls_back(self):
        def healthy(version, seconds=180):
            if version["deployment_id"] == TASK:
                self.authorize(False)
            return None

        self.docker.healthy.side_effect = healthy
        self.assertRaisesRegex(ValueError, "authorization disabled", self.deploy)
        self.assertEqual(self.docker.up.call_args.args[0], self.previous)
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "rolled_back")
        self.assertFalse(self.journal.exists())
        self.assertTrue(self.record().is_file())
        self.assertFalse(json.loads(self.authorization.read_bytes())["enabled"])

    def test_recovery_allows_untrusted_authorization_file(self):
        old = dict(self.previous, deployment_id="gha-99-1")
        engine.atomic(self.journal, dict(old, previous=self.previous, result="pending"))
        engine.consume(self.cd, dict(self.meta, deployment_id="gha-99-1", workflow_run_id="99",
                                     workflow_run_attempt="1"), SHA, "gha-99-1")
        self.authorization.write_bytes(b"not-json")
        self.authorization.chmod(0o644)
        self.assertRaisesRegex(RuntimeError, "reconciled", self.deploy)
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertTrue(engine.consumption(self.cd, "gha-99-1").is_file())
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.assertRaisesRegex(ValueError, "unsafe deployment authorization", self.deploy)
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.docker.load.assert_not_called()

    def test_authorization_disabled_allows_transaction_recovery(self):
        old = dict(self.previous, deployment_id="gha-99-1")
        engine.atomic(self.journal, dict(old, previous=self.previous, result="pending"))
        engine.consume(self.cd, dict(self.meta, deployment_id="gha-99-1", workflow_run_id="99",
                                     workflow_run_attempt="1"), SHA, "gha-99-1")
        self.authorize(False)
        self.assertRaisesRegex(RuntimeError, "reconciled", self.deploy)
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)
        self.assertTrue(engine.consumption(self.cd, "gha-99-1").is_file())
        self.assertIsNone(engine.consumption(self.cd, TASK))
        # New deployments stay closed after recovery; the trigger task was not consumed.
        self.assertRaisesRegex(ValueError, "authorization disabled", self.deploy)
        self.assertIsNone(engine.consumption(self.cd, TASK))
        self.docker.load.assert_not_called()
        self.docker.admit.assert_not_called()

    def test_result_written_after_journal_and_before_switch(self):
        events = []
        original_atomic = engine.atomic

        def atomic(path, data):
            events.append(("atomic", path))
            return original_atomic(path, data)

        self.docker.up.side_effect = lambda version: events.append(("up", version))
        with patch.object(engine, "atomic", side_effect=atomic):
            self.deploy()
        journal_index = events.index(("atomic", self.journal))
        result_index = events.index(("atomic", self.log))
        up_index = next(index for index, event in enumerate(events) if event[0] == "up")
        self.assertLess(journal_index, result_index)
        self.assertLess(result_index, up_index)
        self.assertEqual(events[journal_index + 1], ("atomic", self.log))

    def test_success_unlinks_journal_durably(self):
        with patch.object(engine, "durable_unlink", wraps=engine.durable_unlink) as unlink:
            self.deploy()
        self.assertIn(self.journal, [call.args[0] for call in unlink.call_args_list])
        self.assertFalse(self.journal.exists())

    def test_durable_unlink_fsyncs_parent_directory(self):
        path = self.cd / "scratch.json"
        path.write_bytes(b"{}\n")
        with patch.object(engine.os, "open", wraps=os.open) as opened, \
                patch.object(engine.os, "fsync") as synced:
            engine.durable_unlink(path)
        opened.assert_called_once_with(self.cd, os.O_DIRECTORY)
        synced.assert_called_once()
        self.assertFalse(path.exists())
        engine.durable_unlink(self.cd / "missing", missing_ok=True)
        self.assertRaises(FileNotFoundError, engine.durable_unlink, self.cd / "missing")

    def test_bootstrap_journal_written_before_permit_consumed(self):
        self.state.unlink()
        permit = self.cd / "bootstrap.sha"
        permit.write_bytes((SHA + " " + self.digest).encode())
        events = []
        original_atomic = engine.atomic
        original_unlink = engine.durable_unlink

        def atomic(path, data):
            if path == self.journal:
                events.append("journal")
            if path == self.log:
                events.append("result")
            return original_atomic(path, data)

        def unlink(path, missing_ok=False):
            if path == permit:
                events.append("permit")
            return original_unlink(path, missing_ok=missing_ok)

        with patch.object(engine, "atomic", side_effect=atomic), \
                patch.object(engine, "durable_unlink", side_effect=unlink):
            self.deploy()
        self.assertEqual(events[:3], ["journal", "permit", "result"])
        self.assertFalse(permit.exists())
        self.assertEqual(engine.record(self.state)["deployment_id"], TASK)
        self.assertFalse(self.journal.exists())
        self.assertTrue(self.record().is_file())

    def test_bootstrap_permit_removal_failure_recovered(self):
        self.state.unlink()
        permit = self.cd / "bootstrap.sha"
        permit.write_bytes((SHA + " " + self.digest).encode())
        original_unlink = engine.durable_unlink

        def unlink(path, missing_ok=False):
            if path == permit:
                raise OSError("simulated permit removal failure")
            return original_unlink(path, missing_ok=missing_ok)

        with patch.object(engine, "durable_unlink", side_effect=unlink):
            self.assertRaises(OSError, self.deploy)
        self.assertTrue(self.journal.exists())
        self.assertTrue(permit.exists())
        self.assertEqual(engine.record(self.state), self.previous) if self.state.exists() else None
        self.assertFalse(self.state.exists())
        self.assertFalse(self.log.exists())
        self.docker.up.assert_not_called()
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(RuntimeError, "reconciled", self.deploy)
        self.assertFalse(self.journal.exists())
        self.assertFalse(permit.exists())
        self.assertFalse(self.state.exists())
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "bootstrap_failed")
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)

    def test_bootstrap_interruption_before_journal_keeps_permit(self):
        self.state.unlink()
        permit = self.cd / "bootstrap.sha"
        permit.write_bytes((SHA + " " + self.digest).encode())
        original_atomic = engine.atomic

        def atomic(path, data):
            if path == self.journal:
                raise OSError("simulated crash before journal")
            return original_atomic(path, data)

        with patch.object(engine, "atomic", side_effect=atomic):
            self.assertRaises(OSError, self.deploy)
        # The task was consumed and its release was written, but the journal/permit
        # were not; the bootstrap authorization is therefore still unused.
        self.assertTrue(self.record().is_file())
        self.assertTrue((self.cd / "releases" / TASK).is_dir())
        self.assertTrue(permit.exists())
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.state.exists())
        self.assertFalse(self.log.exists())
        self.docker.up.assert_not_called()
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)
        new_task = "gha-124-1"
        engine.deploy(self.cd, self.docker, SHA, new_task, io.BytesIO(self.wire_for(new_task)))
        self.assertFalse(permit.exists())
        self.assertEqual(engine.record(self.state)["deployment_id"], new_task)
        self.assertFalse(self.journal.exists())

    def test_bootstrap_start_failure_marks_failed_and_consumes_permit(self):
        self.state.unlink()
        permit = self.cd / "bootstrap.sha"
        permit.write_bytes((SHA + " " + self.digest).encode())
        self.docker.up.side_effect = RuntimeError("start failed")
        self.assertRaisesRegex(RuntimeError, "start failed", self.deploy)
        self.assertFalse(permit.exists())
        self.assertFalse(self.state.exists())
        self.assertFalse(self.journal.exists())
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "bootstrap_failed")
        self.assertTrue(self.record().is_file())
        self.docker.compose.assert_not_called()
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)

    def test_bootstrap_interrupted_after_permit_before_start_is_recovered(self):
        self.state.unlink()
        txn = dict(commit_sha=SHA, image_digest=self.digest, deployment_id=TASK,
                   image_id=image.digest(b"candidate"), started=engine.now(), result="pending",
                   previous=None)
        engine.atomic(self.journal, txn)
        engine.consume(self.cd, self.meta, SHA, TASK)
        engine.recover(self.cd, self.docker)
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.state.exists())
        self.assertFalse((self.cd / "backups/image.env").exists())
        self.assertFalse((self.cd / "bootstrap.sha").exists())
        self.assertEqual(json.loads(self.log.read_bytes())["result"], "bootstrap_failed")
        self.docker.up.assert_not_called()
        self.docker.compose.assert_not_called()
        self.assertTrue(self.record().is_file())
        self.assertRaisesRegex(ValueError, "replayed", self.deploy)


class DatabaseTransport(unittest.TestCase):
    reader = "[client]\nuser=reader\npassword=fixture-only\n"


    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cd = Path(tmp.name)
        for name in ("database.sql", "database.baseline"):
            shutil.copy(BASE / "cd" / name, self.cd)
        self.ca = f"ssl-ca={self.cd}/mysql-ca.pem\n"
        self.env = dict(DB_HOST="10.0.0.8", DB_PORT="5001", DB_NAME="fixture", DB_USER="app")

    def check(self, config, mode=None, status=0):
        (self.cd / "database.cnf").write_text(config)
        env = dict(self.env)
        if mode is not None:
            env["JAVA_DEPLOY_MODE"] = mode
        result = subprocess.CompletedProcess([], status, (self.cd / "database.baseline").read_text())
        with patch.object(Path, "lstat", return_value=Mock(st_uid=0, st_mode=0o100600)), \
                patch.object(subprocess, "run", return_value=result) as run:
            engine.database.check(self.cd, env)
            run.assert_called_once()
            return run.call_args.args[0]

    def test_admission_requires_verified_tls_in_every_mode(self):
        for mode in (None, "https", "http-demo"):
            with self.subTest(mode=mode):
                self.assertRaises(ValueError, self.check, self.reader, mode)
                args = self.check(self.reader + self.ca, mode)
                self.assertEqual([arg for arg in args if arg.startswith("--ssl-mode=")],
                                 ["--ssl-mode=VERIFY_IDENTITY"])
                self.assertNotIn("--get-server-public-key", args)
                self.assertIn("--host=10.0.0.8", args)
                self.assertIn("--port=5001", args)
                self.assertRaisesRegex(ValueError, "query failed", self.check, self.reader + self.ca, mode, 1)
        for mode in ("", "demo", "HTTP-DEMO"):
            self.assertRaises(ValueError, self.check, self.reader + self.ca, mode)

    def test_demo_still_requires_separate_reader_and_strict_options(self):
        for config in (self.reader.replace("reader", "root"), self.reader.replace("reader", "app"),
                       self.reader + "user=other", self.reader + "ssl-mode=DISABLED",
                       self.reader + "ssl-ca=/etc/mysql/ca.pem",
                       self.reader + "ssl-ca=relative", self.reader.replace("fixture-only", "")):
            self.assertRaises(ValueError, self.check, config, "http-demo")


class RenderedTrustStore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.trust = root / "mysql-trust.p12"
        self.trust.write_bytes(b"fixture")
        self.trust.chmod(0o644)
        # Simulate only root ownership on a non-root runner. Keep real mode, links and ACLs.
        lstat = Path.lstat

        def fixture_stat(path):
            st = lstat(path)
            if path == self.trust:
                return os.stat_result((*st[:4], 0, *st[5:]))
            return st

        self.enterContext(patch.object(Path, "lstat", fixture_stat))
        self.docker = engine.Docker(root / "cd")
        self.version = {"image_digest": "sha256:" + "a" * 64}
        self.mount = dict(type="bind", source=str(self.trust), target="/app/mysql-trust.p12",
                          read_only=True, bind={"create_host_path": False})
        self.env = dict(APPLICATION_URL="https://ui.invalid", SERVER_PORT="8080",
                        SPRING_LIQUIBASE_ENABLED="false", SNAIL_JOB_ENABLED="false",
                        AI_PYTHON_URL="http://teaching-aid-python:8000")

    def render(self, volumes):
        service = dict(image=engine.image_ref(self.version), container_name=self.docker.container,
                       pull_policy="never", user="10001:10001", environment=self.env, volumes=volumes,
                       ports=[dict(host_ip="127.0.0.1", published="18001", target=8080)])
        self.docker.compose = Mock(return_value=json.dumps(
            dict(name=self.docker.project, services={"backend": service})))
        return self.docker.config(self.version)

    def test_valid_mount(self):
        # Compose 2.40.3 omits create_host_path=false from rendered JSON.
        self.assertEqual(self.render([dict(self.mount, bind={})]), self.env)
        self.docker.compose.assert_called_once_with(self.version, "config", "--format", "json")
        self.assertEqual(self.render([self.mount]), self.env)
        self.docker.compose.assert_called_once_with(self.version, "config", "--format", "json")

    def test_missing_store(self):
        self.trust.unlink()
        self.assertRaises(FileNotFoundError, self.render, [dict(self.mount, bind={})])

    def test_empty_store(self):
        self.trust.write_bytes(b"")
        self.assertRaisesRegex(ValueError, "invalid MySQL trust store", self.render, [dict(self.mount, bind={})])

    def test_invalid_rendered_mounts(self):
        for change in (dict(source="/tmp/mysql-trust.p12"), dict(target="/app/other.p12"),
                       dict(read_only=False), dict(bind={"create_host_path": True}),
                       dict(bind=None), dict(type="volume")):
            with self.subTest(change=change):
                self.assertRaisesRegex(ValueError, "trust store mount", self.render,
                                       [dict(self.mount, **change)])
        for mounts in ([], [self.mount, self.mount]):
            self.assertRaisesRegex(ValueError, "trust store mount", self.render, mounts)

    def test_recheck_before_recreation(self):
        self.render([self.mount])
        self.trust.write_bytes(b"")
        self.assertRaisesRegex(ValueError, "invalid MySQL trust store", self.docker.up, self.version)
        self.assertEqual(self.docker.compose.call_count, 2)

    def test_reject_changed_owner_before_recreation(self):
        self.render([self.mount])
        st = self.trust.lstat()
        with patch.object(Path, "lstat", return_value=os.stat_result((*st[:4], 10001, *st[5:]))):
            self.assertRaisesRegex(ValueError, "untrusted installation", self.docker.up, self.version)
        self.assertEqual(self.docker.compose.call_count, 2)

    def test_reject_changed_mode_before_recreation(self):
        self.render([self.mount])
        for mode in (0o600, 0o664, 0o666, 0o4644):
            with self.subTest(mode=mode):
                self.trust.chmod(mode)
                self.assertRaisesRegex(ValueError, "untrusted installation", self.docker.up, self.version)

    def test_reject_hard_link_before_recreation(self):
        self.render([self.mount])
        self.trust.with_suffix(".link").hardlink_to(self.trust)
        self.assertRaisesRegex(ValueError, "untrusted installation", self.docker.up, self.version)

    def test_reject_extended_acl_before_recreation(self):
        self.render([self.mount])
        with patch.object(engine.os, "getxattr", return_value=b"acl") as acl:
            self.assertRaisesRegex(ValueError, "ACL", self.docker.up, self.version)
            acl.assert_called_once_with(self.trust, "system.posix_acl_access", follow_symlinks=False)


class Configuration(unittest.TestCase):
    def test_transport_requires_explicit_demo_origin(self):
        engine.validate_origin({"APPLICATION_URL": "https://ui.invalid"})
        engine.validate_origin({"JAVA_DEPLOY_MODE": "https", "APPLICATION_URL": "https://ui.invalid:8443"})
        demo = {"JAVA_DEPLOY_MODE": "http-demo", "APPLICATION_URL": "http://demo.internal:5005"}
        engine.validate_origin(demo)
        for mode in ("", "https", "demo"):
            self.assertRaises(ValueError, engine.validate_origin, dict(demo, JAVA_DEPLOY_MODE=mode))
        self.assertRaises(ValueError, engine.validate_origin, {"APPLICATION_URL": demo["APPLICATION_URL"]})
        for origin in ("http://demo.internal:8080", "https://demo.internal:5005", "http://*:5005",
                       "http://user@demo.internal:5005", "http://demo.internal:5005/", "http://x:5005?q"):
            self.assertRaises(ValueError, engine.validate_origin, dict(demo, APPLICATION_URL=origin))
        self.assertRaises(ValueError, engine.validate_origin, {"APPLICATION_URL": "https://ui.invalid:65536"})

    def test_migration_guards(self):
        prod = BASE.parents[1] / "java-backend/continew-server/src/main/resources/config/application-prod.yml"
        self.assertRegex(prod.read_text(), r"spring\.liquibase:\s*#[^\n]*\s+enabled: false")
        self.assertIn("SPRING_LIQUIBASE_ENABLED=false", (BASE / "java.env.example").read_text())
        self.assertIn("--spring.liquibase.enabled=false", (BASE / "entrypoint.sh").read_text())
        self.assertIn("--spring.sql.init.mode=never", (BASE / "entrypoint.sh").read_text())
        subprocess.run(["bash", BASE / "test-env.sh"], check=True)

    def test_jdbc_identity_is_independent_of_http_mode(self):
        config, = (BASE.parents[1] / "java-backend").glob("*/src/main/resources/config/application-prod.yml")
        url, = [line.strip() for line in config.read_text().splitlines() if line.strip().startswith("url: jdbc:mysql:")]
        options = url.split("?", 1)[1].split("&")
        self.assertEqual([o for o in options if o.startswith("sslMode=")], ["sslMode=VERIFY_IDENTITY"])
        self.assertIn("trustCertificateKeyStoreUrl=file:/app/mysql-trust.p12", options)
        self.assertIn("fallbackToSystemTrustStore=false", options)
        self.assertNotIn("allowPublicKeyRetrieval", url)
        entry = (BASE / "entrypoint.sh").read_text()
        self.assertNotIn("ssl-mode", entry)
        self.assertNotIn("DISABLED", entry)
        for name in ("compose.yaml", "compose.local.yaml"):
            template = (BASE / name).read_text()
            self.assertIn("target: /app/mysql-trust.p12", template)
            self.assertIn("read_only: true", template)
            self.assertIn("create_host_path: false", template)

    def test_production_network(self):
        text = (BASE / "compose.yaml").read_text()
        self.assertIn('ports: ["127.0.0.1:18001:8080"]', text)
        self.assertEqual(text.count("ports:"), 1)
        self.assertIn("networks: [default, ai, redis]", text)
        for key, name in (("ai", "teaching-aid-ai"), ("redis", "teaching-aid-java-redis")):
            self.assertIn(f"  {key}:\n    external: true\n    name: {name}\n", text)
        self.assertNotIn("6379:", text)
        self.assertNotIn("127.0.0.1:18000", text)


class RunnerEnvironment(unittest.TestCase):
    """GITHUB_* trusted environment binding for manifest identity."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.env = dict(os.environ)
        self.env.update(
            GITHUB_SHA=SHA, GITHUB_RUN_ID="456", GITHUB_RUN_ATTEMPT="2",
            GITHUB_REPOSITORY="nanxun00/TeachingAidSystem", GITHUB_REPOSITORY_ID="1460018098",
            GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/main",
            GITHUB_WORKFLOW_REF="nanxun00/TeachingAidSystem/.github/workflows/java-image.yml@refs/heads/main",
            GITHUB_WORKFLOW_SHA=SHA, RELEASE_SHA=SHA, RELEASE_DIGEST=image.digest(b"x"),
            JAVA_CD_ENABLED="true",
            RUNNER_TEMP=str(self.tmp), GITHUB_ACTOR="fixture", GHCR_TOKEN="fixture")

    def test_sign_cli_and_verify(self):
        folder = self.tmp / "gha-456-2"
        folder.mkdir()
        (folder / "image.pack").write_bytes(b"x")
        (folder / "allowed-versions").write_text(SHA + "\n" + OLD + "\n")
        runner.write_manifest(folder, SHA, folder.name, self.env["RELEASE_DIGEST"], TIME)
        key = self.tmp / "ephemeral"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
        (self.tmp / "allowed_signers").write_text(
            f'{p.IDENTITY} namespaces="{p.NAMESPACE}" ' + key.with_suffix(".pub").read_text())
        for name in p.CODE:
            shutil.copy(BASE / "cd" / name, self.tmp)
        shutil.copy(BASE / "compose.yaml", self.tmp / "release-compose.yaml")
        shutil.copy(BASE / "compose.yaml", self.tmp / "compose.yaml")
        self.env["JAVA_DEPLOY_SIGNING_PRIVATE_KEY"] = "\ufeff" + key.read_text().rstrip().replace("\n", "\r\n")
        result = subprocess.run([sys.executable, "-B", runner.__file__, "sign"],
                                env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 0)
        p.verify(folder, self.tmp, SHA, folder.name)

    def test_sign_cli_sanitized_errors(self):
        for value, reason in ((None, "missing or empty"), ("", "missing or empty"),
                              ("invalid-test-material", "signing key unreadable")):
            self.env.pop("JAVA_DEPLOY_SIGNING_PRIVATE_KEY", None)
            if value is not None:
                self.env["JAVA_DEPLOY_SIGNING_PRIVATE_KEY"] = value
            result = subprocess.run([sys.executable, "-B", runner.__file__, "sign"],
                                    env=self.env, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn(reason.encode(), result.stderr)
            self.assertNotIn(b"invalid-test-material", result.stdout + result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)

    def test_sign_command_failure(self):
        failure = subprocess.CalledProcessError(1, ["ssh-keygen", "-Y", "sign"])
        with patch.dict(os.environ, self.env, clear=True), patch.object(runner, "sign", side_effect=failure):
            with self.assertRaisesRegex(runner.SigningError, "manifest signing failed"):
                runner.main("sign")

    def test_prepare_uses_validated_identity(self):
        with patch.dict(os.environ, self.env, clear=True), patch.object(runner, "prepare") as prepare:
            runner.main("prepare")
        prepare.assert_called_once_with(self.tmp / "gha-456-2", SHA, "gha-456-2", image.digest(b"x"),
                                        "fixture", "fixture", "1460018098")

    def test_untrusted_runner_environment_rejected(self):
        for key, value in (
            ("GITHUB_REPOSITORY_ID", "1460018099"),
            ("GITHUB_REPOSITORY", "fork/TeachingAidSystem"),
            ("GITHUB_WORKFLOW_REF",
             "nanxun00/TeachingAidSystem/.github/workflows/other.yml@refs/heads/main"),
            ("GITHUB_WORKFLOW_SHA", OLD),
            ("GITHUB_EVENT_NAME", "workflow_dispatch"),
            ("GITHUB_REF", "refs/heads/topic"),
            ("RELEASE_SHA", OLD),
            ("RELEASE_DIGEST", "sha256:bad"),
            ("GITHUB_RUN_ID", "0123"),
            ("GITHUB_RUN_ATTEMPT", "0"),
            ("JAVA_CD_ENABLED", "false"),
            ("JAVA_CD_ENABLED", ""),
        ):
            with self.subTest(field=key):
                with patch.dict(os.environ, dict(self.env, **{key: value}), clear=True), \
                        patch.object(runner, "prepare") as prepare:
                    with self.assertRaises(ValueError) as caught:
                        runner.main("prepare")
                prepare.assert_not_called()
                self.assertIn("release", str(caught.exception))

    def test_manifest_identity_from_trusted_task(self):
        folder = self.tmp / "pkg"
        folder.mkdir()
        (folder / "image.pack").write_bytes(b"x")
        (folder / "allowed-versions").write_text(SHA + "\n")
        runner.write_manifest(folder, SHA, "gha-789-3", image.digest(b"x"), TIME)
        meta = json.loads((folder / "manifest.json").read_bytes())
        self.assertEqual(meta["protocol_version"], 2)
        self.assertEqual(meta["repository_id"], "1460018098")
        self.assertEqual(meta["workflow_run_id"], "789")
        self.assertEqual(meta["workflow_run_attempt"], "3")
        self.assertEqual(meta["target_id"], "java-production")
        self.assertEqual(meta["deployment_id"], "gha-789-3")
        self.assertIn("issued_at", meta)
        self.assertIn("expires_at", meta)


class Installation(unittest.TestCase):
    """H-01 trusted installation checks. Runs against a synthetic root-owned layout."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / "java-backend"
        self.base.mkdir(mode=0o700)
        self.cd = self.base / "cd"
        self.cd.mkdir(mode=0o700)
        for name in p.CODE:
            shutil.copy(BASE / "cd" / name, self.cd / name)
            if name in ("deploy.sh", "receive"):
                (self.cd / name).chmod(0o750)
            elif name in ("database.py", "database.sql", "database.baseline"):
                (self.cd / name).chmod(0o600)
            else:
                (self.cd / name).chmod(0o640)
        for name in ("compose.yaml", "release-compose.yaml"):
            shutil.copy(BASE / "compose.yaml", self.cd / name)
            (self.cd / name).chmod(0o600)
        for name in ("releases", "backups", "logs", "consumed", "incoming"):
            (self.cd / name).mkdir(mode=0o700)
        (self.cd / "mysql-ca.pem").touch(mode=0o600)
        (self.cd / "allowed_signers").write_text("fixture\n")
        (self.cd / "allowed_signers").chmod(0o600)
        (self.cd / "target").write_text("teaching-aid-java\nbackend\n")
        (self.cd / "target").chmod(0o600)
        (self.base / "java.env").write_text("fixture\n")
        (self.base / "java.env").chmod(0o600)
        (self.base / "mysql-trust.p12").write_bytes(b"fixture")
        (self.base / "mysql-trust.p12").chmod(0o644)
        for name in ("data", "logs"):
            (self.base / name).mkdir(mode=0o700)
        self.owner = os.geteuid()

    def install(self):
        engine.installation(self.cd, owner=self.owner, data_owner=self.owner,
                            incoming_owner=self.owner, top=self.base)

    def install_default(self):
        engine.installation(self.cd, owner=self.owner, data_owner=self.owner, top=self.base)

    def rejected(self, pattern="untrusted installation"):
        self.assertRaisesRegex(ValueError, pattern, self.install)

    def test_mysql_ca_installation(self):
        ca = self.cd / "mysql-ca.pem"
        self.install()
        original = Path.lstat

        def wrong_owner(path):
            if path == ca:
                return Mock(st_mode=0o100600, st_uid=self.owner + 1, st_nlink=1)
            return original(path)

        with patch.object(Path, "lstat", wrong_owner):
            self.rejected()
        ca.chmod(0o664)
        self.rejected()
        ca.unlink()
        self.assertRaises(FileNotFoundError, self.install)

    def test_mysql_trust_store_must_be_readable_and_protected(self):
        path = self.base / "mysql-trust.p12"
        for mode in (0o600, 0o666):
            with self.subTest(mode=mode):
                path.chmod(mode)
                self.rejected()
        path.unlink()
        path.symlink_to(self.base / "java.env")
        self.rejected()

    def test_shared_install_manifest(self):
        site = {"allowed_signers", "target", "mysql-ca.pem"}
        for name in set(engine.INSTALLED_FILES) - site:
            (self.cd / name).unlink()
        (self.cd / "database.cnf").touch(mode=0o600)
        before = set(self.cd.iterdir())
        trusted = engine._trusted_file
        run = subprocess.run

        def local_install(cmd, **kwargs):
            self.assertEqual(cmd[0], "/usr/bin/install")
            return run([cmd[0], *cmd[5:]], **kwargs)

        # Exercise real install and installation() using only the test account.
        install_check = engine.installation

        def verify_install(cd):
            install_check(cd, owner=self.owner, data_owner=self.owner, incoming_owner=self.owner, top=self.base)

        def trusted_file(path, uid, **kw):
            return trusted(path, self.owner, **kw)

        with patch.object(engine, "_trusted_file", side_effect=trusted_file), \
                patch.object(engine, "installation", side_effect=verify_install), \
                patch.object(subprocess, "run", side_effect=local_install):
            for phase in ("init", "upgrade"):
                with self.subTest(phase=phase):
                    if phase == "upgrade":
                        (self.cd / "engine.py").write_text("stale")
                    admin.install(BASE, self.cd)
                    self.assertEqual(set(self.cd.iterdir()), before | {self.cd / n for n in engine.INSTALLED_FILES})
                    self.assertEqual(p.approved(self.cd), p.approved(BASE / "cd", BASE / "compose.yaml"))
                    self.assertFalse((self.cd / "runner.py").exists())
            for unexpected in ("runner.py", "backup.py", "cd.bak"):
                extra = self.cd / unexpected
                extra.touch()
                with self.assertRaisesRegex(ValueError, "unexpected installation entry"):
                    admin.install(BASE, self.cd)
                extra.unlink()

    def test_trusted_installation_accepted(self):
        self.install()
        for name in ("deploy.lock", "pending.json", "image.env", "bootstrap.sha", "database.cnf"):
            path = self.cd / name
            path.write_text("{}\n")
            path.chmod(0o600)
        for name in ("backups/image.env",):
            path = self.cd / name
            path.write_text("{}\n")
            path.chmod(0o600)
        self.install()
        # incoming and business data/logs are owned by non-root accounts by design.
        self.assertEqual((self.cd / "incoming").stat().st_uid, self.owner)
        self.assertEqual((self.base / "data").stat().st_uid, self.owner)

    def test_non_root_owner_rejected(self):
        self.assertRaisesRegex(ValueError, "untrusted installation", engine.installation,
                               self.cd, data_owner=self.owner, top=self.base)
        self.assertRaisesRegex(ValueError, "untrusted installation", engine.installation,
                               self.cd, owner=self.owner + 1, data_owner=self.owner, top=self.base)

    def test_symlink_and_hardlink_rejected(self):
        for name in ("protocol.py", "engine.py", "compose.yaml", "allowed_signers"):
            with self.subTest(symlink=name):
                path = self.cd / name
                moved = self.base / (name + ".saved")
                path.rename(moved)
                path.symlink_to(moved)
                try:
                    self.rejected()
                finally:
                    path.unlink()
                    moved.rename(path)
        moved = self.base / "consumed.saved"
        (self.cd / "consumed").rename(moved)
        (self.cd / "consumed").symlink_to(moved)
        try:
            self.rejected()
        finally:
            (self.cd / "consumed").unlink()
            moved.rename(self.cd / "consumed")
        link = self.base / "image.link"
        os.link(self.cd / "image.py", link)
        try:
            self.rejected()
        finally:
            link.unlink()

    def test_writable_code_or_directory_rejected(self):
        for path, mode in ((self.cd / "protocol.py", 0o664), (self.cd / "protocol.py", 0o646),
                           (self.cd / "deploy.sh", 0o775), (self.cd / "releases", 0o755),
                           (self.cd / "consumed", 0o750), (self.base, 0o777)):
            saved = path.stat().st_mode & 0o777
            path.chmod(mode)
            try:
                with self.subTest(path=path.name, mode=oct(mode)):
                    self.rejected()
            finally:
                path.chmod(saved)

    def test_untrusted_state_files_rejected(self):
        for name in ("deploy.lock", "pending.json", "image.env", "bootstrap.sha", "database.cnf"):
            path = self.cd / name
            path.write_text("{}\n")
            path.chmod(0o644)
            try:
                with self.subTest(state=name):
                    self.rejected()
            finally:
                path.unlink()
        backup = self.cd / "backups/image.env"
        backup.write_text("{}\n")
        backup.chmod(0o640)
        try:
            self.rejected()
        finally:
            backup.unlink()
        (self.cd / "image.env").symlink_to(self.base / "java.env")
        try:
            self.rejected()
        finally:
            (self.cd / "image.env").unlink()
        for name in ("allowed_signers", "target", "compose.yaml", "release-compose.yaml"):
            path = self.cd / name
            saved = path.stat().st_mode & 0o777
            path.chmod(0o664)
            try:
                with self.subTest(required=name):
                    self.rejected()
            finally:
                path.chmod(saved)
        application = self.base / "java.env"
        saved = application.stat().st_mode & 0o777
        application.chmod(0o644)
        try:
            self.rejected()
        finally:
            application.chmod(saved)
        target = self.cd / "target"
        target.write_text("teaching-aid-java\nother\n")
        try:
            self.rejected("wrong target")
        finally:
            target.write_text("teaching-aid-java\nbackend\n")
        self.install()

    def test_data_logs_owner_and_type_checked(self):
        self.assertRaisesRegex(ValueError, "invalid data or log mount", engine.installation,
                               self.cd, owner=self.owner, data_owner=self.owner + 1,
                               incoming_owner=self.owner, top=self.base)
        data = self.base / "data"
        saved = self.base / "data.saved"
        data.rename(saved)
        data.symlink_to(saved)
        try:
            self.rejected("invalid data or log mount")
        finally:
            data.unlink()
            saved.rename(data)
        self.install()

    def test_interrupted_atomic_write_does_not_block_installation(self):
        # Kill the process at the rename boundary, leaving the fsynced temp file.
        script = """
import os, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import engine
with patch.object(engine.os, "replace", side_effect=lambda *_: os._exit(91)):
    engine.atomic(Path(sys.argv[2]), {"result": "pending"})
"""
        engine.atomic(self.cd / "pending.json", {"result": "pending"})
        result = subprocess.run([sys.executable, "-B", "-c", script, str(BASE / "cd"),
                                 str(self.cd / "image.env")])
        self.assertEqual(result.returncode, 91)
        orphan, = self.cd.glob(".atomic.*")
        self.assertTrue((self.cd / "pending.json").is_file())
        self.assertFalse((self.cd / "image.env").exists())
        self.install()
        orphan.chmod(0o644)
        self.rejected()
        orphan.unlink()
        orphan.symlink_to(self.cd / "target")
        self.rejected()

    def test_pycache_and_unexpected_modules_rejected(self):
        for name in ("__pycache__", "json.py", "sitecustomize.py"):
            entry = self.cd / name
            if name == "__pycache__":
                entry.mkdir(mode=0o700)
            else:
                entry.write_text("raise SystemExit(99)\n")
                entry.chmod(0o600)
            try:
                with self.subTest(entry=name):
                    self.rejected("unexpected installation entry")
            finally:
                if entry.is_dir():
                    entry.rmdir()
                else:
                    entry.unlink()
        self.install()

    def test_acl_rejected(self):
        with patch.object(engine.os, "getxattr", return_value=b"\x02\x00\x00\x00"):
            self.rejected("ACL")
        with patch.object(engine.os, "getxattr", side_effect=OSError(errno.ENODATA, "none")):
            self.install()
        with patch.object(engine.os, "getxattr", side_effect=OSError(errno.EACCES, "denied")):
            self.assertRaises(OSError, self.install)

    def test_authorization_state_does_not_block_trusted_loading(self):
        # A broken or disabled authorization file must still let root load the
        # engine and recover an already-started transaction; require_authorized()
        # rejects new deployments at the transaction gate instead.
        auth = self.cd / "authorization.json"
        auth.write_text("not-json")
        auth.chmod(0o644)
        self.install()
        auth.unlink()
        self.install()

    def test_incoming_directory_trusted(self):
        self.install()
        incoming = self.cd / "incoming"
        self.assertEqual((incoming.stat().st_uid, incoming.stat().st_mode & 0o777), (self.owner, 0o700))

    def test_incoming_wrong_owner_rejected(self):
        self.assertRaisesRegex(ValueError, "untrusted installation", engine.installation,
                               self.cd, owner=self.owner, data_owner=self.owner,
                               incoming_owner=self.owner + 1, top=self.base)

    def test_incoming_mode_0755_rejected(self):
        incoming = self.cd / "incoming"
        incoming.chmod(0o755)
        try:
            self.rejected()
        finally:
            incoming.chmod(0o700)
        self.install()

    def test_incoming_acl_rejected(self):
        incoming = self.cd / "incoming"

        def acl(path, name, follow_symlinks=False):
            if Path(path) == incoming and name == "system.posix_acl_access":
                return b"\x02\x00\x00\x00"
            raise OSError(errno.ENODATA, "none")

        with patch.object(engine.os, "getxattr", side_effect=acl):
            self.rejected("ACL")
        self.install()

    def test_incoming_symlink_rejected(self):
        incoming = self.cd / "incoming"
        saved = self.base / "incoming.saved"
        incoming.rename(saved)
        incoming.symlink_to(saved)
        try:
            self.rejected()
        finally:
            incoming.unlink()
            saved.rename(incoming)
        self.install()

    def test_incoming_uses_hit_account(self):
        lookup = Mock(pw_uid=self.owner)
        with patch.object(engine.pwd, "getpwnam", return_value=lookup) as getpwnam:
            self.install_default()
        getpwnam.assert_called_once_with("hit")
        with patch.object(engine.pwd, "getpwnam", side_effect=KeyError("hit")):
            self.assertRaisesRegex(ValueError, "hit account missing", self.install_default)
        self.assertEqual((self.cd / "incoming").stat().st_uid, self.owner)

    def test_unsafe_module_search_path_rejected(self):
        for path in (["", "/usr/lib"], [str(self.cd)], ["relative/path"], [str(self.cd / "sub")]):
            with self.subTest(path=path):
                with patch.object(engine.sys, "path", path):
                    self.assertRaisesRegex(ValueError, "module search path", engine._check_search_path, self.cd)
        with patch.object(engine.sys, "path", ["/usr/lib"]):
            engine._check_search_path(self.cd)

    def test_constants_match_protocol(self):
        self.assertEqual(engine.CD, p.CD)
        self.assertEqual(engine.INSTALLED_CODE, p.CODE)

    def test_engine_bootstrap_rejects_before_importing_project_modules(self):
        marker = self.base / "project-module-imported"
        (self.cd / "protocol.py").write_text(
            f"open({str(marker)!r}, 'w').write('imported')\nraise SystemExit(99)\n", encoding="utf-8")
        (self.cd / "protocol.py").chmod(0o640)
        source = (BASE / "cd" / "engine.py").read_text(encoding="utf-8")
        old = 'CD = Path("/opt/teaching-aid/java-backend/cd")'
        self.assertEqual(source.count(old), 1)
        (self.cd / "engine.py").write_text(source.replace(old, f"CD = Path({str(self.cd)!r})"), encoding="utf-8")
        (self.cd / "engine.py").chmod(0o640)
        result = subprocess.run([sys.executable, "-I", "-B", str(self.cd / "engine.py"), SHA, TASK],
                                input=b"", capture_output=True, timeout=60, cwd=str(self.base))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Java deployment failed: ValueError", result.stderr)
        self.assertFalse(marker.exists())
