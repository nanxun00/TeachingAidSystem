"""No production paths, SSH connections, Docker daemon or database required."""
import fcntl
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "cd"))
import engine
import image
import protocol as p
import runner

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
        for name in ("releases", "backups", "logs", "incoming", "payload"):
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
                                  config={"User": "10001:10001", "Labels": labels}))
        blobs = {image.digest(b): b for b in (config, b"layer")}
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
        engine.atomic(self.state, self.previous)

    def verify(self):
        return p.verify(self.folder, self.cd, SHA, TASK)

    def deploy(self):
        self.wire.seek(0)
        engine.deploy(self.cd, self.docker, SHA, TASK, self.wire)

    def test_signature_and_archive(self):
        meta, _ = self.verify()
        image.oci_archive(self.folder, meta, self.cd / "image.tar")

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
                               protocol_version=2, commit_sha=OLD, deployment_id="gha-3-1").items():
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

    def test_reused_key(self):
        self.assertRaises(ValueError, runner.deliver, self.folder, SHA, TASK, self.digest, "local.invalid",
                          "22", "java-cd", "", self.key.read_text())

    def test_ghcr_tag_changed(self):
        token = io.BytesIO(b'{"token":"fixture"}')
        response = io.BytesIO(self.raw)
        response.headers = {"Docker-Content-Digest": self.digest}
        with patch.object(runner, "build_opener") as client:
            client.return_value.open.side_effect = [token, response]
            self.assertRaisesRegex(ValueError, "SHA tag", runner.prepare, self.cd / "download",
                                   SHA, TASK, image.digest(b"other"), "fixture", "fixture")

    def test_receipt_required(self):
        key = self.cd / "login"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
        login = key.read_text()
        from subprocess import run
        def local_only(cmd, **options):
            if cmd[0] != "ssh":
                return run(cmd, **options)
            self.assertIn("StrictHostKeyChecking=yes", cmd)
            self.assertIn("ClearAllForwardings=yes", cmd)
            self.assertEqual(cmd[-1], COMMAND)
            return subprocess.CompletedProcess(cmd, 0, b"VERIFIED wrong\n")
        with patch.object(runner.subprocess, "run", side_effect=local_only):
            self.assertRaisesRegex(ValueError, "receipt", runner.deliver, self.folder, SHA, TASK,
                                   self.digest, "local.invalid", "22", "java-cd", "", login)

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
        self.docker.up.side_effect = None
        self.assertRaisesRegex(RuntimeError, "reconciled", self.deploy)
        self.assertFalse(self.journal.exists())
        self.assertEqual(engine.record(self.state), self.previous)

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

    def test_schema_failure_only_reverts_application(self):
        self.rollback(RuntimeError("simulated schema incompatibility"), True)
        self.assertEqual(self.docker.up.call_count, 2)


class Configuration(unittest.TestCase):
    def test_migration_guards(self):
        prod = BASE.parents[1] / "java-backend/continew-server/src/main/resources/config/application-prod.yml"
        self.assertRegex(prod.read_text(), r"spring\.liquibase:\s*#[^\n]*\s+enabled: false")
        self.assertIn("SPRING_LIQUIBASE_ENABLED=false", (BASE / "java.env.example").read_text())
        self.assertIn("--spring.liquibase.enabled=false", (BASE / "entrypoint.sh").read_text())
        self.assertIn("--spring.sql.init.mode=never", (BASE / "entrypoint.sh").read_text())
        subprocess.run(["bash", BASE / "test-env.sh"], check=True)

    def test_production_network(self):
        text = (BASE / "compose.yaml").read_text()
        self.assertIn('ports: ["127.0.0.1:18001:8080"]', text)
        self.assertEqual(text.count("ports:"), 1)
        self.assertIn("name: teaching-aid-ai", text)
        self.assertNotIn("127.0.0.1:18000", text)
