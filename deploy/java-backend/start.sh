#!/usr/bin/env bash
# Start the Java project only. Readiness is separate from Docker liveness.
set -euo pipefail
cd "$(dirname "$0")"
compose_java() {
  docker compose -p teaching-aid-java -f compose.local.yaml "$@"
}
compose_java config -q
compose_java up -d --no-build --wait --wait-timeout 150 backend
deadline=$((SECONDS + 90))
while (( SECONDS < deadline )); do
  if curl -fsS --max-time "$((deadline - SECONDS + 1))" http://127.0.0.1:18001/actuator/health/readiness |
    grep -Fxq '{"status":"UP"}'; then
    echo 'Java ready'
    exit 0
  fi
  sleep 2
done
echo 'Java not ready. Inspect the Java logs and dependency connectivity.' >&2
exit 1
