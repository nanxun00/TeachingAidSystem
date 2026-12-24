#!/usr/bin/env bash
# Run from repository root. Never read the developer's java.env or reuse their volumes.
set +x
set -euo pipefail
umask 077
cd deploy/java-backend
bash test-env.sh
export CI_IMAGE=${1:?provide the locally built image}
docker image inspect "$CI_IMAGE" >/dev/null
project="java-ci-$(openssl rand -hex 8)"
tmp=$(mktemp -d)
export CI_TLS_DIR="$tmp/tls" JAVA_MYSQL_TRUST="$tmp/tls/trusted.p12"
export JAVA_ENV_FILE="$tmp/java.env" COMPOSE_PROJECT_NAME="$project"
export CI_DB_PASSWORD CI_REDIS_PASSWORD CI_ROOT_PASSWORD
CI_DB_PASSWORD=$(openssl rand -hex 24)
CI_REDIS_PASSWORD=$(openssl rand -hex 24)
CI_ROOT_PASSWORD=$(openssl rand -hex 24)
compose_ci() {
  docker compose --env-file /dev/null -p "$project" -f compose.local.yaml -f ci/compose.yaml "$@"
}
cleanup() {
  local rc=$?
  set +e
  compose_ci down --volumes --remove-orphans || rc=1
  rm -f -- "$JAVA_ENV_FILE"
  rm -rf -- "$tmp/tls"
  rmdir "$tmp" || rc=1
  local kind remaining
  local -a flags
  for kind in container network volume; do
    flags=()
    if [[ $kind == container ]]; then flags=(-a); fi
    remaining=$(docker "$kind" ls -q --filter "label=com.docker.compose.project=$project" "${flags[@]}") || rc=1
    [[ -z $remaining ]] || rc=1
  done
  if (( rc == 0 )); then echo "PASS $project cleaned"; fi
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
while IFS='=' read -r key value; do
  [[ $key =~ ^[A-Z_]+$ ]] || continue
  case $key in
    JAVA_DEPLOY_MODE) value=http-demo ;;
    APPLICATION_URL) value=http://ui.invalid:5005 ;;
    AI_PYTHON_URL) value=http://ai.invalid ;;
    DB_HOST) value=mysql ;;
    DB_NAME|DB_USER) value=fixture ;;
    DB_PWD) value=$CI_DB_PASSWORD ;;
    REDIS_HOST) value=redis ;;
    REDIS_PWD) value=$CI_REDIS_PASSWORD ;;
    *) value=${value:-$(openssl rand -hex 32)} ;;
  esac
  printf '%s=%s\n' "$key" "$value"
done < java.env.example > "$JAVA_ENV_FILE"

bash ci/mysql-tls.sh "$CI_IMAGE" "$CI_TLS_DIR"
# Compile against the same Connector/J shipped in the candidate.
docker run --rm --pull never --network none --entrypoint sh "$CI_IMAGE" -ec \
  'set -- /app/lib/mysql-connector-j-*.jar; test "$#" = 1; test -f "$1"; cat "$1"' > "$CI_TLS_DIR/driver.jar"
javac -proc:none --release 17 -cp "$CI_TLS_DIR/driver.jar" -d "$CI_TLS_DIR" ci/JdbcTlsProbe.java
chmod 0444 "$CI_TLS_DIR/JdbcTlsProbe.class"
compose_ci config -q

# Prepare disposable infrastructure images.
compose_ci pull mysql redis

compose_ci up -d --wait --wait-timeout 150 mysql redis
compose_ci exec -T mysql sh -ec 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -ufixture fixture' < ci/empty-views.sql
# Empty placeholders only. The separate migration job owns actual schema checks.
compose_ci exec -T mysql sh -ec 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -ufixture fixture' <<'SQL'
CREATE VIEW sys_user AS SELECT NULL AS id WHERE FALSE;
CREATE VIEW sys_role_menu AS SELECT NULL AS id WHERE FALSE;
CREATE VIEW edu_course AS SELECT NULL AS id WHERE FALSE;
CREATE VIEW edu_question AS SELECT NULL AS id WHERE FALSE;
CREATE VIEW edu_paper AS SELECT NULL AS id WHERE FALSE;
CREATE VIEW edu_record AS SELECT NULL AS id WHERE FALSE;
CREATE VIEW edu_record_item AS SELECT NULL AS id WHERE FALSE;
SQL
for scenario in trusted wrong-ca wrong-san; do
  store=trusted
  if [[ $scenario == wrong-ca ]]; then store=unrelated; fi
  JAVA_MYSQL_TRUST="$CI_TLS_DIR/$store.p12" compose_ci run --rm --no-deps -T --entrypoint java \
    -v "$CI_TLS_DIR/JdbcTlsProbe.class:/app/bin/JdbcTlsProbe.class:ro" \
    backend -cp '/app/bin:/app/lib/*' JdbcTlsProbe "$scenario"
done
compose_ci up -d --no-build --pull never --wait --wait-timeout 150 backend
container=$(compose_ci ps -q backend)
[[ $(docker inspect -f '{{.Image}}' "$container") == "$(docker image inspect -f '{{.Id}}' "$CI_IMAGE")" ]]
compose_ci exec -T backend sh -ec 'id; test "$(id -u)" = 10001; test "$(cat /proc/1/comm)" = java'
wait_ready() {
  local deadline=$((SECONDS + 90))
  until curl -fsS --max-time 10 http://127.0.0.1:18001/actuator/health/readiness >/dev/null; do
    (( SECONDS < deadline )) || return 1
    sleep 2
  done
  python3 test-health.py
}
wait_ready
# The fixture supports TLS. Check the actual demo pool, not just the JDBC URL.
cipher_length=$(compose_ci exec -T mysql sh -ec 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot -N -B' <<'SQL'
SELECT MIN(LENGTH(s.VARIABLE_VALUE))
FROM performance_schema.threads t JOIN performance_schema.status_by_thread s USING (THREAD_ID)
WHERE t.PROCESSLIST_USER = 'fixture' AND s.VARIABLE_NAME = 'Ssl_cipher';
SQL
)
[[ $cipher_length =~ ^[1-9][0-9]*$ ]]
echo 'PASS HTTP demo JDBC sessions use TLS'
compose_ci stop redis
python3 test-health.py --down
compose_ci start redis
wait_ready
compose_ci stop backend
state=$(docker inspect -f '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.RestartCount}}' "$container")
echo "$state"
[[ $state == 'exited 143 false 0' || $state == 'exited 0 false 0' ]]
docker logs "$container" 2>&1 | grep -F 'Graceful shutdown complete' >/dev/null
echo 'PASS graceful shutdown'
