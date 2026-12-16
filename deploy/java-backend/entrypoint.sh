#!/bin/bash
set -euo pipefail
if (( $# )); then
  echo 'Unexpected startup arguments' >&2
  exit 1
fi
bash /app/check-env.sh
exec java -XX:InitialRAMPercentage=15 -XX:MaxRAMPercentage=60 -XX:+ExitOnOutOfMemoryError \
  -jar continew-admin.jar --spring.profiles.active=prod --spring.liquibase.enabled=false \
  --spring.sql.init.mode=never --snail-job.enabled=false --server.port=8080 --server.shutdown=graceful \
  --spring.lifecycle.timeout-per-shutdown-phase=30s
