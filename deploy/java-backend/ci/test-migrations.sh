#!/usr/bin/env bash
# Run from the repository root. Creates only an isolated, disposable fixture.
set -euo pipefail
image=${1:?provide the tested application image}
historical=5ff3dab
base=java-backend/continew-server/src/main/resources
# Prepare disposable test runtime images.
docker pull mysql:8.0.46
docker pull eclipse-temurin:17-jdk-jammy
network="java-db-test-$(openssl rand -hex 6)"
tmp=$(mktemp -d)
container=
copy=
cleanup() {
  [[ -z $container ]] || docker rm -fv "$container" >/dev/null
  [[ -z $copy ]] || docker rm "$copy" >/dev/null
  docker network rm "$network" >/dev/null
  rm -r -- "$tmp"
}
docker network create --internal "$network" >/dev/null
trap cleanup EXIT
mkdir "$tmp/current" "$tmp/old"
cp -r "$base/db" "$tmp/current/"
git archive "$historical" "$base/db" | tar -x --strip-components=5 -C "$tmp/old"
cp deploy/java-backend/ci/{MigrateFixture,JdbcTlsProbe}.java "$tmp/"
copy=$(docker create --network none "$image")
docker cp "$copy:/app/lib" "$tmp/lib"
bash deploy/java-backend/ci/mysql-tls.sh "$image" "$tmp/tls"
MYSQL_ROOT_PASSWORD=$(openssl rand -hex 24)
MYSQL_PASSWORD=$(openssl rand -hex 24)
READER_PASSWORD=$(openssl rand -hex 24)
export MYSQL_ROOT_PASSWORD MYSQL_PASSWORD READER_PASSWORD
export FIXTURE_PASSWORD=$MYSQL_PASSWORD
database() {
  [[ -z $container ]] || docker rm -fv "$container" >/dev/null
  container=
  container=$(docker run --pull=never -d --network "$network" --network-alias mysql --hostname mysql --tmpfs /var/lib/mysql \
    -v "$tmp/tls/trusted.pem:/tls/ca.pem:ro" -v "$tmp/tls/server.pem:/tls/server.pem:ro" \
    -v "$tmp/tls/server.key:/tls/server.key:ro" \
    -e MYSQL_ROOT_PASSWORD -e MYSQL_PASSWORD -e MYSQL_DATABASE=fixture -e MYSQL_USER=fixture mysql:8.0.46 \
    --ssl-ca=/tls/ca.pem --ssl-cert=/tls/server.pem --ssl-key=/tls/server.key --require-secure-transport=ON)
  for attempt in {1..90}; do
    if sql -e 'SELECT 1' >/dev/null 2>&1; then
      docker exec -e MYSQL_ROOT_PASSWORD -e READER_PASSWORD "$container" sh -ec '
        printf "CREATE USER reader IDENTIFIED BY \\047%s\\047 REQUIRE SSL; GRANT REFERENCES ON fixture.* TO reader;\n" "$READER_PASSWORD" |
          MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot
      '
      [[ $(sql -e 'SELECT VERSION()') == 8.0.46 ]]
      [[ $(sql -e 'SELECT @@require_secure_transport') == 1 ]]
      echo 'PASS MySQL 8.0.46 requires secure transport'
      return
    fi
    sleep 1
  done
  return 1
}
sql() {
  docker exec -e MYSQL_PASSWORD -i "$container" sh -ec \
    'MYSQL_PWD=$MYSQL_PASSWORD exec mysql --ssl-mode=VERIFY_IDENTITY --ssl-ca=/tls/ca.pem -hmysql -ufixture -N -B fixture "$@"' sql "$@"
}
migrate() {
  docker run --rm --pull=never --network "$network" -e FIXTURE_PASSWORD -v "$tmp:/fixture:ro" \
    eclipse-temurin:17-jdk-jammy java -cp '/fixture/lib/*' /fixture/MigrateFixture.java "/fixture/$1"
}
grant_reader() {
  if snapshot 2>"$tmp/denied"; then exit 1; fi
  grep -q 'ERROR 1142' "$tmp/denied"
  docker exec -e MYSQL_ROOT_PASSWORD "$container" sh -ec '
    MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot -e "
      GRANT SELECT ON fixture.DATABASECHANGELOG TO reader;
      GRANT SELECT ON fixture.DATABASECHANGELOGLOCK TO reader;"
  '
  if reader -e 'SELECT 1 FROM sys_user LIMIT 1' >"$tmp/denied" 2>&1; then exit 1; fi
  grep -q 'ERROR 1142' "$tmp/denied"
  echo 'PASS reader denied business data'
}
reader() {
  docker exec -e READER_PASSWORD -i "$container" sh -ec \
    'MYSQL_PWD=$READER_PASSWORD exec mysql --ssl-mode=VERIFY_IDENTITY --ssl-ca=/tls/ca.pem -hmysql -ureader -N -B fixture "$@"' reader "$@"
}
snapshot() {
  reader <deploy/java-backend/cd/database.sql | LC_ALL=C sort >"$tmp/observed"
}
admit() {
  PYTHONPATH=deploy/java-backend/cd python3 -B - "$tmp/observed" <<'PY'
import sys
from pathlib import Path
from database import compare
compare(Path("deploy/java-backend/cd/database.baseline").read_text(), Path(sys.argv[1]).read_text())
PY
}
database
migrate current
# Run the same candidate URL and bundled driver against the actual migrated tables.
docker run --rm --pull never --user "$(id -u):$(id -g)" --network none -v "$tmp:/fixture" eclipse-temurin:17-jdk-jammy \
  javac -proc:none --release 17 -cp '/fixture/lib/*' -d /fixture /fixture/JdbcTlsProbe.java
chmod 0444 "$tmp/JdbcTlsProbe.class"
DB_PWD=$FIXTURE_PASSWORD docker run --rm --pull never --network "$network" -e DB_PWD \
  -v "$tmp/tls/trusted.p12:/app/mysql-trust.p12:ro" \
  -v "$tmp/JdbcTlsProbe.class:/app/bin/JdbcTlsProbe.class:ro" --entrypoint java \
  "$image" -cp '/app/bin:/app/lib/*' JdbcTlsProbe trusted
grant_reader
snapshot
cmp deploy/java-backend/cd/database.baseline "$tmp/observed"
admit
cp "$tmp/observed" "$tmp/before"
migrate current
snapshot
cmp "$tmp/before" "$tmp/observed"
echo 'PASS fresh migration, admission and repeat migration'
sql -e 'ALTER TABLE edu_student DROP INDEX uk_edu_student_email'
snapshot
if grep -q '^constraint|edu_student|uk_edu_student_email|' "$tmp/observed"; then exit 1; fi
if admit; then exit 1; fi
echo 'PASS missing unique constraint rejected'

database
migrate old
grant_reader
sql <<'SQL'
INSERT INTO edu_material_file (material_id,content) VALUES ('retained',X'ABCD');
SQL
migrate current
snapshot
admit
[[ $(sql -e "SELECT HEX(content) FROM edu_material_file WHERE material_id='retained'") == ABCD ]]
echo 'PASS historical upgrade, checksums and file data preservation'
# Liquibase can skip checking the lock when there is no work queued.
sql -e "UPDATE DATABASECHANGELOGLOCK SET LOCKED=1, LOCKGRANTED=NOW(), LOCKEDBY='fixture' WHERE ID=1"
snapshot
if admit; then exit 1; fi
sql -e "DELETE FROM DATABASECHANGELOG WHERE ID='edu_student-gender-002'"
if migrate current >"$tmp/locked.log" 2>&1; then exit 1; fi
grep -i 'could not acquire change log lock' "$tmp/locked.log"
sql -e 'UPDATE DATABASECHANGELOGLOCK SET LOCKED=0, LOCKGRANTED=NULL, LOCKEDBY=NULL WHERE ID=1'
snapshot
if admit; then exit 1; fi
migrate current
snapshot
admit
sql -e 'ALTER TABLE edu_material DROP INDEX idx_edu_material_file'
snapshot
if admit; then exit 1; fi
sql -e 'ALTER TABLE edu_material ADD INDEX idx_edu_material_file (file_id)'
snapshot
admit
sql -e "UPDATE DATABASECHANGELOG SET MD5SUM='9:00000000000000000000000000000000' WHERE ID='edu-table-002'"
snapshot
if admit; then exit 1; fi
if migrate current >"$tmp/checksum.log" 2>&1; then exit 1; fi
grep 'Validation Failed' "$tmp/checksum.log"
echo 'PASS lock, schema drift and checksum rejection'
