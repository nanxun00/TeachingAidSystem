"""Fail-closed, read-only deployment admission for the configured application database."""
import re
import subprocess

from protocol import require


def compare(contract, observed):
    expected = set(contract.splitlines())
    actual = set(observed.splitlines())
    guards = {"mysql-supported", "migration-unlocked", "migration-history-valid"}
    require(guards <= expected and all(any(row.startswith(kind + "|") for row in expected)
                                     for kind in ("change", "table", "column", "index", "constraint")),
            "database admission baseline is invalid")
    missing = expected - actual
    if missing:
        # Report only entries from the trusted baseline, never server output or credentials.
        raise ValueError(f"database admission failed ({len(missing)} missing): "
                         + ", ".join(sorted(missing)[:5]))
    required_changes = {line.rsplit("|", 1)[0]: line for line in expected if line.startswith("change|")}
    for row in actual:
        key = row.rsplit("|", 1)[0]
        require(key not in required_changes or required_changes[key] == row, "database admission checksum mismatch")


def check(cd, env):
    path = cd / "database.cnf"
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise ValueError("database admission credentials missing") from None
    require(path.is_file() and not path.is_symlink() and st.st_uid == 0 and st.st_mode & 0o077 == 0,
            "database admission credentials have unsafe ownership or mode")
    mode = env.get("JAVA_DEPLOY_MODE", "https")
    require(mode in ("https", "http-demo"), "invalid deployment mode")
    demo = mode == "http-demo"
    lines = path.read_text().splitlines()
    require(lines and lines[0] == "[client]" and len(lines) in (3, 4),
            "database admission client configuration is invalid")
    options = dict(line.split("=", 1) for line in lines[1:])
    require(len(options) == len(lines) - 1 and all(options.values())
            and (options.keys() == {"user", "password", "ssl-ca"} or
                 (demo and options.keys() == {"user", "password"}))
            and ("ssl-ca" not in options or options["ssl-ca"].startswith("/")),
            "invalid database options or missing absolute CA path")
    require(re.fullmatch(r"[a-zA-Z0-9_]+", options["user"]) and options["user"] != "root"
            and options["user"] != env["DB_USER"], "database admission requires a separate reader")
    transport = ["--ssl-mode=DISABLED", "--get-server-public-key"] if demo else ["--ssl-mode=VERIFY_IDENTITY"]
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", env["DB_HOST"])
            and re.fullmatch(r"[a-zA-Z0-9_]+", env["DB_NAME"])
            and re.fullmatch(r"[0-9]{1,5}", env["DB_PORT"])
            and 0 < int(env["DB_PORT"]) <= 65535, "database admission target is invalid")
    # 8.0 lacks --no-login-paths. Direct the implicit login file to a
    # non-existent child of a device, independent of root's home directory.
    result = subprocess.run(
        ["/usr/bin/mysql", f"--defaults-file={path}", "--protocol=TCP",
         *transport, "--connect-timeout=8", "--batch", "--skip-column-names",
         "--host=" + env["DB_HOST"], "--port=" + env["DB_PORT"], "--database=" + env["DB_NAME"]],
        env={"PATH": "/usr/bin:/bin", "HOME": "/dev/null",
             "MYSQL_TEST_LOGIN_FILE": "/dev/null/.mylogin.cnf"},
        input=(cd / "database.sql").read_text(),
        timeout=30, capture_output=True, text=True, check=False)
    require(result.returncode == 0, "database admission query failed (connection, TLS, objects or permissions)")
    compare((cd / "database.baseline").read_text(), result.stdout)
