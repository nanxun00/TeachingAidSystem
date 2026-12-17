#!/bin/sh
set -eu
umask 077
[ "$#" -eq 2 ] && [ "$(/usr/bin/id -u)" = 0 ] && [ "${SUDO_USER:-}" = vue-cd ] || exit 64
cd /opt/teaching-aid/frontend/cd
exec /usr/bin/env -i PATH=/usr/bin:/bin HOME=/root LC_ALL=C.UTF-8 \
  /usr/bin/python3 -I -B /opt/teaching-aid/frontend/cd/engine.py "$1" "$2"
