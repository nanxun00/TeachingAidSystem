#!/usr/bin/env bash
set +x
set -euo pipefail
reject() { echo "Missing or unsafe setting: $1" >&2; exit 1; }
for key in APPLICATION_URL DB_HOST DB_PORT DB_NAME DB_USER DB_PWD REDIS_HOST REDIS_PORT REDIS_DB \
  REDIS_PWD ACCESS_TOKEN_JWT_SECRET REFRESH_TOKEN_SECRET FIELD_ENCRYPT_PASSWORD \
  FIELD_ENCRYPT_PUBLIC_KEY FIELD_ENCRYPT_PRIVATE_KEY AI_PYTHON_URL SCHEDULE_PASSWORD SCHEDULE_TOKEN; do
  [[ ${!key:-} =~ [^[:space:]] ]] || reject "$key"
  case ${!key} in *\$\{*|changeme|123456|password) reject "$key" ;; esac
done
[[ ${PROFILES_ACTIVE:-} == prod && ${SPRING_PROFILES_ACTIVE:-} == prod ]] || reject profile
[[ ${DEBUG:-} == false && ${CONTINEW_STARTER_LOG_INCLUDES:-} == DESCRIPTION,MODULE,IP_ADDRESS,BROWSER,OS ]] || reject logging
[[ ${SPRING_LIQUIBASE_ENABLED:-} == false ]] || reject Liquibase
[[ ${SNAIL_JOB_ENABLED:-} == false ]] || reject SnailJob
[[ $DB_HOST =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*$ && $DB_NAME =~ ^[a-zA-Z0-9_]+$ ]] || reject database
[[ $DB_USER != root && $REDIS_DB =~ ^[0-9]+$ ]] || reject database
for key in DB_PORT REDIS_PORT SERVER_PORT; do
  [[ ${!key:-} =~ ^[0-9]{1,5}$ ]] || reject "$key"
  ((10#${!key} > 0 && 10#${!key} <= 65535)) || reject "$key"
done
host='[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*'
case ${JAVA_DEPLOY_MODE-https} in
  https)
    [[ $APPLICATION_URL =~ ^https://$host(:[1-9][0-9]{0,4})?$ ]] || reject APPLICATION_URL
    [[ -z ${BASH_REMATCH[4]} ]] || (( 10#${BASH_REMATCH[4]:1} <= 65535 )) || reject APPLICATION_URL
    ;;
  http-demo) [[ $APPLICATION_URL =~ ^http://$host:5005$ ]] || reject APPLICATION_URL ;;
  *) reject JAVA_DEPLOY_MODE ;;
esac
[[ $AI_PYTHON_URL =~ ^https?://[^[:space:]]+$ ]] || reject URL
[[ ${#ACCESS_TOKEN_JWT_SECRET} -ge 32 && ${#REFRESH_TOKEN_SECRET} -ge 32 &&
   $ACCESS_TOKEN_JWT_SECRET != "$REFRESH_TOKEN_SECRET" ]] || reject token
[[ $SERVER_PORT == 8080 && ${LOGGING_FILE_PATH:-} == /app/logs ]] || reject container
for key in JAVA_TOOL_OPTIONS JDK_JAVA_OPTIONS _JAVA_OPTIONS SPRING_APPLICATION_JSON \
  SPRING_CONFIG_LOCATION SPRING_CONFIG_ADDITIONAL_LOCATION SPRING_CONFIG_IMPORT \
  SPRING_CONFIG_NAME SPRING_PROFILES_INCLUDE LOGGING_CONFIG \
  SPRING_DATASOURCE_URL SPRING_DATASOURCE_HIKARI_JDBC_URL SPRING_LIQUIBASE_URL; do
  [[ -z ${!key:-} ]] || reject "$key"
done
