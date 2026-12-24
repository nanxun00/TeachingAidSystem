"""Run only inside the offline throwaway SSH test image."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest

from test_cd import Package, SHA, TASK, DIGEST, protocol, runner

CD = protocol.CD


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def setup_sshd():
    if (not Path("/.dockerenv").exists() or Path.cwd() != Path("/fixture")
            or Path("/var/run/docker.sock").exists() or CD.parent.exists()
            or os.listdir("/sys/class/net") != ["lo"]):
        raise RuntimeError("requires a fresh network-isolated container")
    os.umask(0o077)
    run("useradd", "-M", "-s", "/bin/sh", "-p", "*", "vue-cd")
    run("install", "-d", "-m755", "/run/sshd", "/home/vue-cd")
    run("install", "-d", "-m750", "-g", "vue-cd", CD.parent, CD, "/home/vue-cd/.ssh")
    run("install", "-d", "-m700", "-o", "vue-cd", "-g", "vue-cd", CD / "incoming")
    for name in ("logs", "backups", "releases"):
        (CD / name).mkdir()
    run("install", "-g", "vue-cd", "-m750", "cd/receive", "cd/deploy.sh", CD)
    run("install", "-g", "vue-cd", "-m640", "cd/protocol.py", "cd/engine.py", "cd/image.py", "cd/gateway.locations.conf", CD)
    for name in ("compose.yaml", "release-compose.yaml"):
        run("install", "-m600", "compose.yaml", CD / name)
    (CD / "target").write_text("teaching-aid-vue\nfrontend\n")
    (CD / "site.json").write_text('{"probe_origin":"http://127.0.0.1:5005"}\n')
    run("install", "-m440", "cd/vue.sudoers", "/etc/sudoers.d/vue-cd")
    run("visudo", "-c")
    for key in ("host", "login", "wrong"):
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key)
    public_key = " ".join(Path("host.pub").read_text().split()[:2])
    Path("known").write_text("127.0.0.1 " + public_key + "\n")
    Path("authorized").write_text(f'restrict,command="{CD}/receive" ' + Path("login.pub").read_text())
    run("install", "-m640", "-g", "vue-cd", "authorized", "/home/vue-cd/.ssh/authorized_keys")
    Path("config").write_text("""ListenAddress 127.0.0.1
HostKey /fixture/host
PasswordAuthentication no
AuthenticationMethods publickey
AllowUsers vue-cd
DisableForwarding yes
PermitTTY no
PermitUserRC no
""")
    run("/usr/sbin/sshd", "-f", "/fixture/config")


class SSHAcceptance(unittest.TestCase):
    def test_pinned_host_and_forced_sudo(self):
        pkg = Package()
        pkg.setUp()
        self.addCleanup(pkg.doCleanups)
        (CD / "allowed_signers").write_bytes(pkg.signers.read_bytes())
        (CD / "bootstrap.sha").write_text(f"{SHA} {DIGEST}\n")
        client = ["ssh", "-F", "/dev/null", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
                  "-oUserKnownHostsFile=/fixture/known", "-i", "login", "-T", "vue-cd@127.0.0.1"]

        def denied(command, payload, message):
            result = subprocess.run([*client, command], input=payload, capture_output=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)
            self.assertEqual(result.stdout, b"")

        denied("id", b"", b"delivery rejected: ValueError")
        denied(f"submit {SHA} {TASK}", b"TAV1 4\n", b"delivery rejected: ValueError")
        forwarding = subprocess.run([*client[:-1], "-oExitOnForwardFailure=yes", "-R",
                                     "0:127.0.0.1:22", client[-1], "id"], capture_output=True, timeout=15)
        self.assertIn(b"remote port forwarding failed", forwarding.stderr)
        self.assertFalse((CD / "deploy.lock").exists())

        known = Path("known").read_text()
        wrong = "127.0.0.1 " + " ".join(Path("wrong.pub").read_text().split()[:2])
        with self.assertRaises(subprocess.CalledProcessError):
            runner.deliver(pkg.folder, SHA, TASK, DIGEST, "127.0.0.1", "22", wrong, Path("login").read_text())
        self.assertFalse((CD / "deploy.lock").exists())
        (CD / "allowed_signers").write_bytes(b"")
        denied(f"submit {SHA} {TASK}", pkg.wire.getvalue(), b"deployment failed: CalledProcessError")
        (CD / "allowed_signers").write_bytes(pkg.signers.read_bytes())
        # Correct SSH, sudo and signature reach the deliberately absent Docker executable.
        self.assertIsNone(shutil.which("docker"))
        denied(f"submit {SHA} {TASK}", pkg.wire.getvalue(), b"deployment failed: FileNotFoundError")
        self.assertEqual((CD / "deploy.lock").stat().st_uid, 0)
        self.assertFalse((CD / "image.env").exists())
        self.assertFalse(list((CD / "incoming").iterdir()))
        with self.assertRaises(subprocess.CalledProcessError):
            runner.deliver(pkg.folder, SHA, TASK, DIGEST, "127.0.0.1", "22", known, Path("login").read_text())


if __name__ == "__main__":
    setup_sshd()
    unittest.main(verbosity=2)
