"""Used exclusively inside the disposable, offline container created by ssh.sh."""
import os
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
    run("useradd", "-M", "-s", "/bin/sh", "-p", "*", "java-cd")
    run("install", "-d", "-m755", "/run/sshd", "/home/java-cd")
    run("install", "-d", "-m750", "-g", "java-cd", CD.parent, CD, "/home/java-cd/.ssh")
    run("install", "-d", "-m750", "-o10001", "-g10001", CD.parent / "data", CD.parent / "logs")
    run("install", "-d", "-m700", "-o", "java-cd", "-g", "java-cd", CD / "incoming")
    for name in ("logs", "backups", "releases"):
        (CD / name).mkdir()
    run("install", "-g", "java-cd", "-m750", "cd/receive", "cd/deploy.sh", CD)
    run("install", "-g", "java-cd", "-m640", "cd/protocol.py", "cd/engine.py", "cd/image.py", CD)
    run("install", "-m600", "cd/database.py", "cd/database.sql", "cd/database.baseline", CD)
    for name in ("compose.yaml", "release-compose.yaml"):
        run("install", "-m600", "compose.yaml", CD / name)
    (CD / "target").write_text("teaching-aid-java\nbackend\n")
    (CD.parent / "java.env").touch()
    run("install", "-m440", "cd/java.sudoers", "/etc/sudoers.d/java-cd")
    run("visudo", "-c")
    for key in ("host", "login"):
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key)
    Path("known").write_text("127.0.0.1 " + Path("host.pub").read_text())
    Path("authorized").write_text(f'restrict,command="{CD}/receive" ' + Path("login.pub").read_text())
    run("install", "-m640", "-g", "java-cd", "authorized", "/home/java-cd/.ssh/authorized_keys")
    Path("config").write_text("""ListenAddress 127.0.0.1
HostKey /fixture/host
PasswordAuthentication no
AuthenticationMethods publickey
AllowUsers java-cd
DisableForwarding yes
PermitTTY no
PermitUserRC no
""")
    run("/usr/sbin/sshd", "-f", "/fixture/config")


class Ssh(unittest.TestCase):
    def test_real_ssh_sudo_boundary(self):
        pkg = fixture.Package()
        pkg.setUp()
        self.addCleanup(pkg.doCleanups)
        (CD / "allowed_signers").write_bytes(pkg.signers.read_bytes())
        client = ["ssh", "-F", "/dev/null", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
                  "-oUserKnownHostsFile=/fixture/known", "-i", "login", "-T", "java-cd@127.0.0.1"]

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
        (CD / "allowed_signers").write_bytes(pkg.signers.read_bytes())
        (CD / "bootstrap.sha").write_text(fixture.SHA + " " + pkg.digest)
        # A legitimate session must pass sudo and SSHSIG verification, then stop at
        # the deliberately absent /usr/bin/docker. Never accept this as a release.
        denied(fixture.COMMAND, pkg.wire.getvalue(), b"deployment failed: FileNotFoundError")
        self.assertEqual((CD / "deploy.lock").stat().st_uid, 0)
        self.assertFalse((CD / "image.env").exists())
        self.assertFalse(list((CD / "incoming").iterdir()))
        self.assertFalse(list(CD.glob(".deploy.*")))
        for args in (["id"], [str(CD / "deploy.sh"), fixture.SHA, fixture.TASK, "extra"]):
            result = subprocess.run(["runuser", "-u", "java-cd", "--", "sudo", "-n", *args],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotEqual(result.returncode, 64)


if __name__ == "__main__":
    install()
    unittest.main(verbosity=2)
