"""Used exclusively inside the disposable, offline container created by ssh.sh."""
import os
import stat
import subprocess
import unittest
from pathlib import Path
import test_cd as fixture

CD = fixture.p.CD


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def install():
    if (not Path("/.dockerenv").exists() or Path.cwd() != Path("/fixture")
            or Path("/var/run/docker.sock").exists() or CD.parent.exists()
            or os.listdir("/sys/class/net") != ["lo"]):
        raise RuntimeError("requires a fresh isolated fixture")
    os.umask(0o077)
    run("useradd", "-u", "1002", "-G", "sudo", "-M", "-s", "/bin/sh", "-p", "*", "hit")
    run("install", "-d", "-m755", "/run/sshd", "/home/hit")
    run("install", "-d", "-m750", "-g", "hit", CD.parent, CD, "/home/hit/.ssh")
    run("install", "-d", "-m750", "-o10001", "-g10001", CD.parent / "data", CD.parent / "logs")
    run("install", "-d", "-m700", "-o", "hit", "-g", "hit", CD / "incoming")
    for name in ("logs", "backups", "releases", "consumed"):
        (CD / name).mkdir()
    (CD / "allowed_signers").write_text("fixture\n")
    (CD / "database.cnf").touch(mode=0o600)
    (CD / "mysql-ca.pem").touch(mode=0o600)
    (CD / "target").write_text("teaching-aid-java\nbackend\n")
    (CD.parent / "java.env").touch()
    (CD.parent / "mysql-trust.p12").write_bytes(b"fixture")
    (CD.parent / "mysql-trust.p12").chmod(0o644)
    Path("admin.py").chmod(0o600)
    module = Path("cd/engine.py")
    saved = module.read_bytes()
    module.write_bytes(b'raise RuntimeError("untrusted module executed")\n')
    module.chmod(0o666)
    denied = subprocess.run(["python3", "-IB", "admin.py", "init"], capture_output=True, timeout=15)
    if denied.returncode == 0 or b"unsafe maintenance source file" not in denied.stderr:
        raise AssertionError("root must check the source before importing engine")
    module.write_bytes(saved)
    module.chmod(0o644)
    run("python3", "-IB", "admin.py", "init")
    (CD / "authorization.json").write_bytes(fixture.p.canonical({"enabled": True}))
    run("install", "-m440", "cd/java.sudoers", "/etc/sudoers.d/teaching-aid-java-cd")
    run("visudo", "-c")
    for key in ("host", "login"):
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key)
    Path("known").write_text("127.0.0.1 " + Path("host.pub").read_text())
    Path("authorized").write_text(f'restrict,command="{CD}/receive" ' + Path("login.pub").read_text())
    run("install", "-m640", "-g", "hit", "authorized", "/home/hit/.ssh/authorized_keys")
    Path("config").write_text("""ListenAddress 127.0.0.1
HostKey /fixture/host
PasswordAuthentication no
AuthenticationMethods publickey
AllowUsers hit
""")
    run("/usr/sbin/sshd", "-f", "/fixture/config")


class Ssh(unittest.TestCase):
    def test_real_ssh_sudo_boundary(self):
        pkg = fixture.Package()
        pkg.setUp()
        self.addCleanup(pkg.doCleanups)
        (CD / "allowed_signers").write_bytes(pkg.signers.read_bytes())
        client = ["ssh", "-F", "/dev/null", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
                  "-oUserKnownHostsFile=/fixture/known", "-i", "login", "-T", "hit@127.0.0.1"]

        def denied(command, packet, message):
            result = subprocess.run([*client, command], input=packet, capture_output=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)
            self.assertEqual(result.stdout, b"")

        denied("id", b"", b"delivery rejected: ValueError")
        denied(fixture.COMMAND, b"TAJ1 4\n", b"delivery rejected: ValueError")
        forwarding = subprocess.run([*client[:-1], "-oExitOnForwardFailure=yes", "-R",
                                     "0:127.0.0.1:22", client[-1], "id"],
                                    capture_output=True, timeout=15)
        self.assertIn(b"remote port forwarding failed", forwarding.stderr)
        self.assertFalse((CD / "deploy.lock").exists())
        (CD / "allowed_signers").write_bytes(b"")
        denied(fixture.COMMAND, pkg.wire.getvalue(), b"deployment failed: CalledProcessError")
        lock_inode = (CD / "deploy.lock").stat().st_ino
        def upgrade():
            return subprocess.run(["bash", "-ec",
                                   'exec 9<>"$1/deploy.lock"; flock -n 9; python3 -IB admin.py upgrade',
                                   "fixture", CD], capture_output=True, timeout=20)

        self.assertNotEqual(upgrade().returncode, 0)
        (CD / "authorization.json").write_bytes(fixture.p.canonical({"enabled": False}))
        (CD / "runner.py").touch()
        self.assertIn(b"unexpected installation entry", upgrade().stderr)
        (CD / "runner.py").unlink()
        (CD / "pending.json").touch()
        self.assertNotEqual(upgrade().returncode, 0)
        (CD / "pending.json").unlink()
        result = upgrade()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((CD / "deploy.lock").stat().st_ino, lock_inode)
        self.assertFalse((CD / "runner.py").exists())
        (CD / "authorization.json").write_bytes(fixture.p.canonical({"enabled": True}))
        (CD / "allowed_signers").write_bytes(pkg.signers.read_bytes())
        (CD / "bootstrap.sha").write_text(fixture.SHA + " " + pkg.digest)
        # A legitimate session must pass sudo and SSHSIG verification, then stop at
        # the deliberately absent /usr/bin/docker. Never accept this as a release.
        denied(fixture.COMMAND, pkg.wire.getvalue(), b"deployment failed: FileNotFoundError")
        record = CD / "consumed" / fixture.TASK
        consumed = CD / "consumed"
        self.assertEqual((consumed.stat().st_uid, stat.S_IMODE(consumed.stat().st_mode)), (0, 0o700))
        self.assertEqual((record.stat().st_uid, stat.S_IMODE(record.stat().st_mode)), (0, 0o600))
        # The unconsumed task may not be executed or imported a second time.
        denied(fixture.COMMAND, pkg.wire.getvalue(), b"deployment failed: ValueError")
        self.assertNotEqual(subprocess.run(["runuser", "-u", "hit", "--", "cat", str(record)],
                                           capture_output=True).returncode, 0)
        self.assertEqual((CD / "deploy.lock").stat().st_uid, 0)
        self.assertFalse((CD / "image.env").exists())
        self.assertFalse(list((CD / "incoming").iterdir()))
        self.assertFalse(list(CD.glob(".deploy.*")))

        def submit(task):
            return f"submit {fixture.SHA} {task}"

        auth = CD / "authorization.json"
        saved_auth = auth.read_bytes()
        new_task = "gha-124-1"
        packet = pkg.wire_for(new_task)
        # Server-side authorization: missing, disabled and unsafe states deny a new task.
        auth.unlink()
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        auth.write_bytes(fixture.p.canonical({"enabled": False}))
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        auth.write_bytes(saved_auth)
        auth.chmod(0o644)
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        auth.chmod(0o600)
        os.chown(auth, 10001, 10001)
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        os.chown(auth, 0, 0)
        self.assertNotEqual(subprocess.run(["runuser", "-u", "hit", "--", "sh", "-c",
                                            "printf x > " + str(auth)], capture_output=True).returncode, 0)
        # Untrusted state files (including deploy.lock) are rejected by the engine bootstrap.
        (CD / "deploy.lock").chmod(0o644)
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        (CD / "deploy.lock").chmod(0o600)
        # Untrusted state file is rejected by the engine bootstrap, before any import/consume.
        (CD / "image.env").write_bytes(b"{}\n")
        (CD / "image.env").chmod(0o644)
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        (CD / "image.env").unlink()
        # Untrusted code/path is rejected before root executes project modules.
        image = CD / "image.py"
        saved_image = Path("/tmp/image.py.saved")
        image.rename(saved_image)
        image.symlink_to(saved_image)
        denied(submit(new_task), packet, b"delivery rejected: CalledProcessError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        image.unlink()
        saved_image.rename(image)
        (CD / "protocol.py").chmod(0o660)
        denied(submit(new_task), packet, b"delivery rejected: CalledProcessError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        (CD / "protocol.py").chmod(0o640)
        engine_file = CD / "engine.py"
        original = engine_file.stat()
        os.chown(engine_file, 10001, 10001)
        denied(submit(new_task), packet, b"delivery rejected: CalledProcessError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        os.chown(engine_file, original.st_uid, original.st_gid)
        link = CD.parent / "image.link"
        os.link(image, link)
        denied(submit(new_task), packet, b"delivery rejected: CalledProcessError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        link.unlink()
        # Bytecode cache in the installation is rejected by the engine bootstrap.
        (CD / "__pycache__").mkdir(mode=0o700)
        denied(submit(new_task), packet, b"deployment failed: ValueError")
        self.assertFalse((CD / "consumed" / new_task).exists())
        (CD / "__pycache__").rmdir()
        # With valid state the new task consumes once and stops at the absent Docker.
        denied(submit(new_task), packet, b"deployment failed: FileNotFoundError")
        self.assertTrue((CD / "consumed" / new_task).is_file())
        denied(submit(new_task), packet, b"deployment failed: ValueError")

        # incoming must belong to hit, be exactly 0700 and have no extended ACL.
        incoming = CD / "incoming"
        trusted_incoming = incoming.stat()
        extra = "gha-125-1"
        extra_packet = pkg.wire_for(extra)

        def direct(task, payload):
            # Bypass receive so the root-side engine installation() check is exercised.
            return subprocess.run([str(CD / "deploy.sh"), fixture.SHA, task], input=payload,
                                  capture_output=True, timeout=15,
                                  env={"SUDO_USER": "hit", "PATH": "/usr/bin:/bin"})

        os.chown(incoming, 10001, 10001)
        result = direct(extra, extra_packet)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Java deployment failed: ValueError", result.stderr)
        self.assertFalse((CD / "consumed" / extra).exists())
        os.chown(incoming, trusted_incoming.st_uid, trusted_incoming.st_gid)
        incoming.chmod(0o755)
        result = direct(extra, extra_packet)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Java deployment failed: ValueError", result.stderr)
        self.assertFalse((CD / "consumed" / extra).exists())
        incoming.chmod(0o700)
        saved_incoming = CD.parent / "incoming.saved"
        incoming.rename(saved_incoming)
        incoming.symlink_to(saved_incoming)
        result = direct(extra, extra_packet)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Java deployment failed: ValueError", result.stderr)
        self.assertFalse((CD / "consumed" / extra).exists())
        incoming.unlink()
        saved_incoming.rename(incoming)
        # Correct hit owner, 0700 and no ACL: the task consumes then stops at absent Docker.
        denied(submit(extra), extra_packet, b"deployment failed: FileNotFoundError")
        self.assertTrue((CD / "consumed" / extra).is_file())
        denied(submit(extra), extra_packet, b"deployment failed: ValueError")

        for args in (["id"], [str(CD / "deploy.sh"), fixture.SHA, fixture.TASK, "extra"]):
            result = subprocess.run(["runuser", "-u", "hit", "--", "sudo", "-n", *args],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotEqual(result.returncode, 64)


if __name__ == "__main__":
    install()
    unittest.main(verbosity=2)
