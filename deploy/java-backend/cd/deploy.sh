#!/bin/sh
set -eu
umask 077
[ "$#" -eq 2 ] && [ "$(/usr/bin/id -u)" = 0 ] && [ "${SUDO_USER:-}" = java-cd ] || exit 64
cd /opt/teaching-aid/java-backend/cd
exec /usr/bin/env -i PATH=/usr/bin:/bin HOME=/root LC_ALL=C.UTF-8 \
  /usr/bin/python3 -I -B /opt/teaching-aid/java-backend/cd/engine.py "$1" "$2"
