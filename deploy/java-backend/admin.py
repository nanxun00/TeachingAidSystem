"""Root maintenance from a reviewed checkout only. Never installed in cd/."""
import argparse
import fcntl
import os
import pwd
import stat
import subprocess
import sys
from pathlib import Path


def check_source(script):
    """Check the reviewed tree before importing any of its privileged modules."""
    if os.geteuid() != 0 or not sys.flags.isolated or not sys.dont_write_bytecode:
        sys.exit("run as root with python3 -IB")
    modules = script.parent / "cd"
    for path in (*reversed(modules.parents), modules):
        st = path.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != 0 or st.st_mode & 0o022:
            sys.exit("unsafe maintenance source directory")
    # Reject import shadows (including bytecode caches) in the module search path.
    for path in (script, *modules.iterdir()):
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid != 0 or st.st_nlink != 1 or st.st_mode & 0o022:
            sys.exit("unsafe maintenance source file")
        if path.suffix in (".so", ".pyc"):
            sys.exit("unexpected compiled module")


if __name__ == "__main__":
    check_source(Path(__file__).absolute())

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE / "cd"))
import engine
import protocol


def install(source, cd):
    """Both bootstrap and upgrade supply the site-owned inputs separately."""
    engine.check_entries(cd)
    files = {name: source / "cd" / name for name in engine.INSTALLED_CODE}
    for name in ("compose.yaml", "release-compose.yaml"):
        files[name] = source / "compose.yaml"
    site = {"allowed_signers", "target", "mysql-ca.pem"}
    protocol.require(set(files) | site == set(engine.INSTALLED_FILES)
                     and engine.INSTALLED_CODE == protocol.CODE
                     and "runner.py" not in files, "installation manifest mismatch")
    for name in site:
        engine._trusted_file(cd / name, 0, mode=0o600)
    engine._trusted_file(cd / "database.cnf", 0, mode=0o600)
    for name, path in files.items():
        engine._trusted_file(path, 0)
        if (cd / name).exists() or (cd / name).is_symlink():
            engine._trusted_file(cd / name, 0)
    for name, path in files.items():
        if name in ("receive", "deploy.sh"):
            mode, gid = "0750", "hit"
        elif name in ("engine.py", "protocol.py", "image.py"):
            mode, gid = "0640", "hit"
        else:
            mode, gid = "0600", "root"
        subprocess.run(["/usr/bin/install", "-o", "root", "-g", gid, "-m", mode,
                        "-T", "--", path, cd / name], check=True)
        protocol.require(protocol.checksum(path) == protocol.checksum(cd / name),
                         "installed bytes differ")
    engine.installation(cd)


def require_disabled(cd):
    auth = cd / engine.AUTHORIZATION
    protocol.require(auth.is_file() and auth.read_bytes() == protocol.canonical({"enabled": False}),
                     "disable deployment before recovery")


def restore(cd, docker, commit, image_id):
    """Restore only the independently approved stopped baseline, under deploy.lock."""
    require_disabled(cd)
    pending = cd / "pending.json"
    protocol.require(not pending.exists() and not pending.is_symlink(), "pending transaction requires reconciliation")
    version = engine.record(cd / "image.env")
    protocol.require(version and version == engine.record(cd / "backups/image.env")
                     and version["commit_sha"] == commit and version["image_id"] == image_id,
                     "baseline does not match approval")
    protocol.require(protocol.checksum(cd / "compose.yaml") == protocol.checksum(cd / "release-compose.yaml"),
                     "active template differs from release template")
    live = docker.live()
    protocol.require(live and live["State"]["Status"] == "exited"
                     and live["Image"] == image_id and live["Config"]["Image"] == engine.image_ref(version)
                     and docker.image_id(version) == image_id, "unexpected baseline container or image")
    docker.admit(version)
    require_disabled(cd)
    docker.up(version)
    docker.healthy(version)
    require_disabled(cd)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("upgrade")
    recovery = commands.add_parser("restore-exited")
    recovery.add_argument("commit")
    recovery.add_argument("image_id")
    args = parser.parse_args()
    cd = engine.CD
    os.umask(0o077)
    for path in reversed([cd, *cd.parents]):
        engine._trusted_dir(path, 0)
    engine._trusted_dir(cd / "incoming", pwd.getpwnam("hit").pw_uid, mode=0o700)
    if args.command == "init":
        protocol.require(not any((cd / "incoming").iterdir()), "upload in progress")
        reserved = engine.INSTALLED_CODE + tuple(name for name in engine.STATE_FILES if name != "database.cnf")
        reserved += (engine.AUTHORIZATION, "compose.yaml", "release-compose.yaml")
        protocol.require(not any((cd / name).exists() or (cd / name).is_symlink() for name in reserved),
                         "existing installation")
        install(SOURCE, cd)
        return
    engine._trusted_file(cd / "deploy.lock", 0, mode=0o600)
    # Upgrade inherits the same open file description held since the backup.
    lock_path = cd / "deploy.lock"
    lock_file = os.fdopen(os.dup(9), "rb") if args.command == "upgrade" else lock_path.open("rb")
    with lock_file as lock:
        protocol.require(os.path.samestat(os.fstat(lock.fileno()), (cd / "deploy.lock").stat()),
                         "wrong maintenance lock")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        protocol.require(not (cd / "pending.json").exists() and not (cd / "pending.json").is_symlink(),
                         "deployment in progress")
        protocol.require(not any((cd / "incoming").iterdir()), "upload in progress")
        auth = cd / engine.AUTHORIZATION
        if auth.exists() or auth.is_symlink():
            engine._trusted_file(auth, 0, mode=0o600)
            protocol.require(auth.read_bytes() == protocol.canonical({"enabled": False}),
                             "deployment authorization must be off")
        if args.command == "upgrade":
            install(SOURCE, cd)
        else:
            engine.installation(cd)
            restore(cd, engine.Docker(cd), args.commit, args.image_id)


if __name__ == "__main__":
    main()
