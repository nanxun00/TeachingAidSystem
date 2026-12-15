FROM eclipse-temurin:17-jdk-jammy AS build
WORKDIR /src
# Wrapper 3.3.4 selects tar.gz without unzip, but its checksum pins the ZIP.
# Use JDK jar for the wrapper's single "unzip [-q] archive -d directory" call.
RUN <<'SETUP'
set -eu
cat > /usr/local/bin/unzip <<'EXTRACT'
#!/bin/sh
set -eu
if [ "$1" = -q ]; then shift; fi
[ "$#" = 3 ] && [ "$2" = -d ] || exit 2
cd "$3"
jar xf "$1"
chmod +x apache-maven-*/bin/mvn
EXTRACT
chmod +x /usr/local/bin/unzip
SETUP
COPY java-backend/ ./
RUN --mount=type=cache,id=teaching-aid-java-maven,target=/root/.m2 \
    sh ./mvnw -B -ntp clean verify -DincludeScope=runtime

# Fail if the assembled runtime differs from the Thin JAR's relative class path.
WORKDIR /src/continew-server/target/app
RUN set -eu; \
    jar xf bin/continew-admin.jar META-INF/MANIFEST.MF; \
    tr -d '\r' < META-INF/MANIFEST.MF | \
    awk '/^ / {line=line substr($0,2); next} /^Class-Path: / {line=substr($0,13); next} \
         line {print line; exit}' | tr ' ' '\n' | sort -u > /expected; \
    (cd bin && printf '%s\n' ../config/ ../lib/*.jar) | sort > /actual; \
    diff -u /expected /actual

FROM eclipse-temurin:17-jre-jammy
RUN command -v curl && command -v bash && fc-match sans && \
    groupadd -g 10001 app && useradd -u 10001 -g app -M -d /app -s /usr/sbin/nologin app && \
    install -d -o app -g app -m 0750 /app/data/file /app/logs
WORKDIR /app/bin
COPY --from=build /src/continew-server/target/app/lib/ /app/lib/
COPY --from=build /src/continew-server/target/app/bin/continew-admin.jar ./
COPY --from=build /src/continew-server/target/app/config/application.yml \
    /src/continew-server/target/app/config/application-prod.yml \
    /src/continew-server/target/app/config/logback-spring.xml /app/config/
COPY --from=build /src/continew-server/target/app/config/templates/import/user.xlsx /app/config/templates/import/
COPY --from=build /src/continew-server/target/app/config/templates/mail/captcha.ftl /app/config/templates/mail/
COPY deploy/java-backend/check-env.sh deploy/java-backend/entrypoint.sh /app/
USER 10001:10001
EXPOSE 18001
HEALTHCHECK --start-period=90s --interval=15s --timeout=5s --retries=3 \
    CMD curl -fsS --max-time 4 http://127.0.0.1:18001/actuator/health/liveness | grep -Fxq '{"status":"UP"}'
ENTRYPOINT ["/bin/bash", "/app/entrypoint.sh"]
