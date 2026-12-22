#!/usr/bin/env bash
# Use only synthetic values and never evaluate the template as shell code.
set -euo pipefail
cd "$(dirname "$0")"
while IFS='=' read -r name value; do
  [[ $name =~ ^[A-Z_]+$ ]] || continue
  export "$name=$value"
done < java.env.example
reject() {
  if "$@" bash check-env.sh 2>/dev/null; then
    echo 'Invalid deployment configuration accepted' >&2
    exit 1
  fi
}
reject env
export APPLICATION_URL=https://ui.invalid AI_PYTHON_URL=http://python.invalid:8000
export DB_HOST=mysql.invalid DB_NAME=fixture DB_USER=fixture DB_PWD=fixture
export REDIS_HOST=redis.invalid REDIS_PWD=fixture
export FIELD_ENCRYPT_PASSWORD=fixture FIELD_ENCRYPT_PUBLIC_KEY=fixture FIELD_ENCRYPT_PRIVATE_KEY=fixture
export SCHEDULE_PASSWORD=fixture SCHEDULE_TOKEN=fixture
export ACCESS_TOKEN_JWT_SECRET REFRESH_TOKEN_SECRET
ACCESS_TOKEN_JWT_SECRET=$(openssl rand -hex 24)
REFRESH_TOKEN_SECRET=$(openssl rand -hex 24)
bash check-env.sh
env -u JAVA_DEPLOY_MODE bash check-env.sh
env JAVA_DEPLOY_MODE=http-demo APPLICATION_URL=http://demo.internal:5005 bash check-env.sh
reject env -u JAVA_DEPLOY_MODE APPLICATION_URL=http://demo.internal:5005
reject env JAVA_DEPLOY_MODE=
reject env JAVA_DEPLOY_MODE=demo
reject env APPLICATION_URL=https://demo.internal:65536
for url in https://demo.internal:5005 http://demo.internal http://demo.internal:8080 \
  http://demo.internal:5005/ http://user@demo.internal:5005 'http://*.internal:5005'; do
  reject env JAVA_DEPLOY_MODE=http-demo APPLICATION_URL="$url"
done
for key in DB_PWD REDIS_PWD FIELD_ENCRYPT_PASSWORD FIELD_ENCRYPT_PUBLIC_KEY FIELD_ENCRYPT_PRIVATE_KEY \
  ACCESS_TOKEN_JWT_SECRET REFRESH_TOKEN_SECRET SPRING_PROFILES_ACTIVE APPLICATION_URL SCHEDULE_PASSWORD; do
  reject env -u "$key"
done
reject env SPRING_LIQUIBASE_ENABLED=true
reject env PROFILES_ACTIVE=dev
reject env DEBUG=true
reject env CONTINEW_STARTER_LOG_INCLUDES=REQUEST_BODY
reject env DB_USER=root
reject env DB_PORT=65536
reject env DB_HOST='mysql/other?sslMode=DISABLED'
reject env DB_NAME='fixture?sslMode=DISABLED'
reject env SPRING_DATASOURCE_URL=jdbc:mysql://other/db
reject env SPRING_DATASOURCE_HIKARI_JDBC_URL=jdbc:mysql://other/db
reject env SPRING_LIQUIBASE_URL=jdbc:mysql://other/db
reject env SERVER_PORT=18000
reject env SERVER_PORT=18001
reject env JAVA_TOOL_OPTIONS=-Xmx8g
reject env SPRING_CONFIG_LOCATION=file:/tmp/
reject env SPRING_APPLICATION_JSON={}
reject env REFRESH_TOKEN_SECRET="$ACCESS_TOKEN_JWT_SECRET"
echo 'PASS production configuration checks'
