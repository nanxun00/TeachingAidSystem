#!/bin/bash
set -euo pipefail
if (( $# )); then
  echo 'Unexpected startup arguments' >&2
  exit 1
fi
bash /app/check-env.sh
# Keep the production profile and all its non-transport safeguards in both modes.
cookie=(--continew-starter.refresh-token.cookie-secure=true --continew-starter.refresh-token.cookie-name=__Host-refresh_token)
if [[ ${JAVA_DEPLOY_MODE-https} == http-demo ]]; then
  echo 'HTTP demo only: isolated network and synthetic data required' >&2
  cookie=(--continew-starter.refresh-token.cookie-secure=false --continew-starter.refresh-token.cookie-name=demo_refresh_token)
fi
[[ -s /app/mysql-trust.p12 && -r /app/mysql-trust.p12 ]] || { echo 'Missing MySQL trust store' >&2; exit 1; }
exec java -XX:InitialRAMPercentage=15 -XX:MaxRAMPercentage=60 -XX:+ExitOnOutOfMemoryError \
  -jar continew-admin.jar "${cookie[@]}" --continew-starter.refresh-token.cookie-same-site=Lax \
  --continew-starter.refresh-token.cookie-path=/ --spring.profiles.active=prod --spring.liquibase.enabled=false \
  --spring.sql.init.mode=never --snail-job.enabled=false --server.port=8080 --server.shutdown=graceful \
  --spring.lifecycle.timeout-per-shutdown-phase=30s
