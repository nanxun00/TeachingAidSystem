#!/bin/sh
set -eu
umask 077
[ "$#" -eq 2 ] && [ "$(/usr/bin/id -u)" = 0 ] && [ "${SUDO_USER:-}" = hit ] || exit 64
cd /opt/teaching-aid/java-backend/cd
# Verify the fixed root-owned path and the files loaded before engine.py can run
# its own standard-library bootstrap. Inline Python keeps the checks independent
# of every project module, including engine.py itself.
/usr/bin/env -i PATH=/usr/bin:/bin HOME=/root LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -I -B -c '
import errno, os, stat, sys
cd = "/opt/teaching-aid/java-backend/cd"
def check(path, directory, group_only=False):
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        raise SystemExit(65)
    if directory:
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != 0 or st.st_mode & 0o022:
            raise SystemExit(65)
    else:
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != 0 or st.st_nlink != 1
                or st.st_mode & (0o022 if group_only else 0o077)):
            raise SystemExit(65)
    for name in ("system.posix_acl_access", "system.posix_acl_default"):
        try:
            os.getxattr(path, name, follow_symlinks=False)
        except OSError as error:
            if error.errno in (errno.ENODATA, errno.ENOTSUP, errno.EOPNOTSUPP):
                continue
            raise SystemExit(65)
        raise SystemExit(65)
for item in ("/", "/opt", "/opt/teaching-aid", "/opt/teaching-aid/java-backend", cd):
    check(item, True)
for item in (cd + "/deploy.sh", cd + "/engine.py"):
    check(item, False, True)
for item in (cd + "/protocol.py", cd + "/image.py", cd + "/receive", cd + "/database.py",
             cd + "/database.sql", cd + "/database.baseline", cd + "/allowed_signers",
             cd + "/mysql-ca.pem", cd + "/target", cd + "/compose.yaml", cd + "/release-compose.yaml"):
    check(item, False, True)
' || exit 65
exec /usr/bin/env -i PATH=/usr/bin:/bin HOME=/root LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -I -B /opt/teaching-aid/java-backend/cd/engine.py "$1" "$2"
