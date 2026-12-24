# Java 本地容器化

> 状态：本地验收，生产发布待评审 ｜ 更新：2026-12-14 ｜ 对象：Java 开发和验收人员

## 使用边界

只连接独立、可丢弃的测试 MySQL 和 Redis。禁止把生产连接信息放进本地环境。项目已有 [迁移风险](java-migration-audit.md)，容器固定关闭 Liquibase 和 Spring SQL 初始化，不会建库或补齐缺表。启动会读取 sys_storage、sys_sms_config，空库无法满足业务前提。需由数据库负责人提供兼容的测试库。使用已有限权账户，禁止 DDL，按环境隔离库、Redis 实例和密钥。

**关闭 SnailJob 后仍有本地定时任务。** [日志清理](../../java-backend/continew-server/src/main/java/top/continew/admin/job/LogCleanupJob.java)启动约 10 秒后执行，之后每 5 分钟分别保留最近 20 条登录和其他日志。[公告任务](../../java-backend/continew-server/src/main/java/top/continew/admin/job/NoticePublishJob.java)每分钟可能发送消息和更新状态。探针通过不保证业务表齐全或任务安全。

## 构建与启停

生产模板已独立，见[Java CD](java-cd-architecture.md)。以下命令只在隔离开发主机执行。

使用 Docker Engine、BuildKit、支持 raw env_file 的 Compose v2.30+、Bash、curl 和 Python 3。首次在线构建需要基础镜像、Maven Central 和项目依赖仓库。以下命令从仓库根执行。

```bash
cd deploy/java-backend
# 首次创建，保留已有文件
(umask 077 && cp -n java.env.example java.env)
# 用编辑器填好 java.env 后继续
bash test-env.sh
docker compose -f compose.local.yaml config -q
docker compose -f compose.local.yaml build backend
bash start.sh
python3 test-health.py
docker compose -f compose.local.yaml ps
docker compose -f compose.local.yaml restart backend
bash start.sh
python3 test-health.py
docker compose -f compose.local.yaml stop backend
# 如果需要移除本项目容器和默认网络并保留命名卷
docker compose -f compose.local.yaml down
```

[启动脚本](../../deploy/java-backend/start.sh)使用已构建的本地镜像，先等 Docker 存活，再给就绪探针约 90 秒。失败返回非零，保留现场。排障可在受控终端查看 `docker compose -f compose.local.yaml logs --tail 100 backend`。配置变更后再次执行脚本以重建容器。不可使用 `down -v`。不要打印完整 Compose 配置、容器环境或直接共享业务日志。

## 配置与隔离

[变量模板](../../deploy/java-backend/java.env.example)为 raw 格式，不加引号，不写行尾注释，不用 shell 加载。可通过 JAVA_ENV_FILE 选择仓库外的绝对路径。只填模板列出的字段。入口拒绝缺值、弱令牌、错误端口、开启迁移或调度、常见 JVM 及外部配置覆盖。仅供可信操作者使用，Docker 管理员仍可读取运行环境。

|变量|用途|
|---|---|
|DB_HOST、DB_PORT、DB_NAME、DB_USER、DB_PWD|外部 MySQL，默认端口 3306，禁止 root|
|REDIS_HOST、REDIS_PORT、REDIS_DB、REDIS_PWD|专用 Redis，默认端口 6379|
|JAVA_DEPLOY_MODE、APPLICATION_URL|默认 `https`，填写精确的 HTTPS Origin。仅[隔离演示](java-server-bootstrap.md#http-受控演示)可显式选 `http-demo` 并填写 `http://demo.internal:5005`。|
|AI_PYTHON_URL|容器可访问的测试 AI 地址。探针不访问 AI|
|ACCESS_TOKEN_JWT_SECRET、REFRESH_TOKEN_SECRET|各自独立的高熵密钥，至少 32 字符|
|FIELD_ENCRYPT_PASSWORD、FIELD_ENCRYPT_PUBLIC_KEY、FIELD_ENCRYPT_PRIVATE_KEY|测试库匹配的 AES 密码和 RSA 密钥对，保持稳定|
|SCHEDULE_PASSWORD、SCHEDULE_TOKEN|仅为占位符解析注入独立无效随机值，调度地址保留回环|
|双 profile、端口、日志和开关|沿用模板，prod 配置配合隔离测试连接，日志不采集请求和响应正文|

[Compose](../../deploy/java-backend/compose.local.yaml) 项目 teaching-aid-java、容器 teaching-aid-java-backend、独立默认网络。只发布 127.0.0.1:18001 到容器 8080。未定义数据库或 Python 服务。容器内 localhost 指向自身。已有隔离依赖容器可在 `docker compose -f compose.local.yaml create --no-build` 后接入 teaching-aid-java_default，使用容器 DNS，结束后先断开再 down。未来另行批准共享网络。禁止将 /actuator 转发到公网。

文件卷挂到 /app/data/file，日志卷挂到 /app/logs，运行 UID/GID 10001。需核实 sys_storage 选择的 Linux 路径，工作目录 /app/bin 下的 ../data/file/ 指向文件卷。历史默认 local_dev 为 Windows 路径，local_prod 未启用。挂卷不会修改库中配置或搬移旧文件。头像子路径 user/avatar/，单文件 10 MB、每次请求 20 MB。另行验收实际上传、下载和库内二进制备份。

## 镜像与探针

[Dockerfile](../../deploy/java-backend/Dockerfile) 在仓库根上下文使用[专属忽略规则](../../deploy/java-backend/Dockerfile.dockerignore)，不改变 Python 上下文。JDK 17 使用 Wrapper 3.3.4、Maven 3.9.16 和独立 Maven 依赖缓存执行 clean verify，includeScope=runtime 只限制依赖复制，测试仍运行。构建阶段用 JDK 的 jar 解压 Wrapper 校验过的 ZIP，避免缺少 unzip 时切换为校验值不匹配的 tar.gz。升级 Wrapper 时需复核解压参数。禁止用构建参数传入凭据。

[镜像工作流](../../.github/workflows/java-image.yml)在 Runner 预取发行 ZIP，以 Buildx 命名上下文 `mavenzip` 只读挂载。直接构建不传该上下文时，Docker 在空白 Wrapper 层使用同一[下载脚本](../../deploy/java-backend/ci/maven-distribution.sh)。按[项目固定值](../../java-backend/.mvn/wrapper/maven-wrapper.properties)校验 SHA256。主地址 repo.maven.apache.org 下载失败时再尝试 repo1.maven.org，curl 对瞬时错误每个地址最多重试两次。校验失败立即停止。

仅在 `mvnw --version` 步骤通过 PATH 适配 Wrapper 3.3.4 的 `wget URL -O 目标` 调用。Wrapper 在解压前再次校验 ZIP。升级 Wrapper 时需复核下载参数和解压参数。Maven 安装目录保留在构建层，依赖继续复用 BuildKit 的 /root/.m2 缓存。冷缓存仍需访问项目依赖仓库。

默认 thin-jar 产物为 continew-server/target/app。入口 exec java -jar continew-admin.jar，主类 top.continew.admin.ContiNewAdminApplication。构建核对清单相对路径和 lib 文件集合。只带基础、prod、Logback 配置及导入和邮件模板。基础 YAML 仍 include generator，镜像不带生成器配置。2 GiB 容器上限，初始堆 15%、最大堆 60%，保留堆外空间。失败最多重启三次。SIGTERM 直达 Java，Spring 每阶段 30 秒，Compose 等待 60 秒。

|路径|判定|
|---|---|
|/actuator/health/liveness|仅 livenessState。Docker 宽限 90 秒，间隔 15 秒，超时 5 秒，连续失败 3 次标为 unhealthy，状态本身不触发重启|
|/actuator/health/readiness|readinessState、db、redis。启动成功后再检查，依赖故障时预期 503 DOWN。MySQL 可能等待约 30 秒|

仅返回 status。用 `python3 test-health.py --down` 检查隔离依赖故障，恢复后去掉 --down。检查脚本不操作依赖。冷启动依赖不可用时可能直接退出。详见[前置治理记录](java-cd-foundation.md)。

## 2026-12-14 本地验证记录

来源为 feature/java-cd-foundation 的 52d9622 及本次部署文件。根 POM 聚合 common、system、plugin 和 server，plugin 聚合 open、tenant、schedule、generator。原始 lib 共 390 个文件。清单的 367 个库引用含重复的 jaxb-core-4.0.9.jar，两种坐标同名，保留 Maven 原有文件选择方式。运行时范围复制去掉 23 个额外文件后，实际库集合仍与清单一致。此检查不判断同名文件的二进制兼容性。

环境为 WSL2、Docker Desktop Engine 29.9.2、Compose 5.6.1。Docker Hub 直接拉取超时，经镜像源按摘要核对后导入官方 Temurin 17 镜像。使用预热的 Maven Wrapper 和依赖缓存。另在无网络、空 Wrapper 目录下以本地 ZIP 替代下载，验证 Wrapper 的 SHA-256 校验、JDK 解压和 mvnw -version。未验证公网冷缓存下载。初次离线 Corretto 精简运行时缺少字体，最终镜像改用含字体的 Temurin JRE 并在构建时检查字体。

隔离 MySQL 8.4 使用临时内存目录，Redis 7 独立运行。两个容器仅接入测试网络，无宿主端口。首次只建两个空视图时探针通过但日志清理报缺 sys_log。最终夹具用 sys_storage、sys_sms_config、sys_log、sys_notice 四个空结果视图，无业务表或真实数据。未执行迁移或历史 SQL。脚本不负责创建这些夹具。

以下为命令与实测输出节选。宿主机在同一 HEAD 的临时副本运行，保留原工作区 target。现有 Checkstyle 违规按 POM 非阻断配置报告。

```text
$ ./mvnw -B -ntp -o clean verify -DincludeScope=runtime
[INFO] Tests run: 37, Failures: 0, Errors: 0, Skipped: 0
[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
[INFO] continew-admin ..................................... SUCCESS [  2.940 s]
[INFO] continew-common .................................... SUCCESS [ 14.143 s]
[INFO] continew-system .................................... SUCCESS [ 25.966 s]
[INFO] continew-plugin .................................... SUCCESS [  0.686 s]
[INFO] continew-plugin-open ............................... SUCCESS [  5.092 s]
[INFO] continew-plugin-tenant ............................. SUCCESS [  6.296 s]
[INFO] continew-plugin-schedule ........................... SUCCESS [  6.140 s]
[INFO] continew-plugin-generator .......................... SUCCESS [  5.870 s]
[INFO] continew-server .................................... SUCCESS [  9.279 s]
[INFO] BUILD SUCCESS
[INFO] Total time:  01:16 min
$ docker compose build backend
#13 25.91 [INFO] Tests run: 37, Failures: 0, Errors: 0, Skipped: 0
#13 63.87 [INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
#13 68.56 [INFO] BUILD SUCCESS
#13 68.56 [INFO] Total time:  01:07 min
 Image teaching-aid-java:local Built
```

再次构建命中 14 个缓存步骤。两次 linux/amd64 镜像清单摘要均为 `sha256:a4eaf9ab89f546cd3226ff2ee2af66ced99a38e47c3e6db179357c4269097586`。带构建证明的外层索引摘要不同。基础标签仍可能更新。

依次执行 config -q、test-env.sh、清空 DB_PWD 和开启 Liquibase 的两次隔离 docker run、start.sh、test-health.py、身份与卷检查、restart、再次健康检查、停止和恢复测试 Redis、stop。容器重建前在文件卷写入 volume-test，重建和重启后均读取成功，日志卷存在非空应用日志。

```text
compose config OK
PASS production configuration checks
Missing or unsafe setting: DB_PWD
exit=1
Missing or unsafe setting: Liquibase
exit=1
 Container teaching-aid-java-backend Recreated
Java ready
liveness 200 UP
readiness 200 UP
uid=10001(app) gid=10001(app) groups=10001(app)
java
/app/bin
volume-test
actuator/env 401
actuator/beans 401
 Container teaching-aid-java-backend Restarting
Java ready
liveness 200 UP
readiness 200 UP
uid=10001(app) gid=10001(app) groups=10001(app)
java
/app/bin
volume-test
tas-redis-boihxy
liveness 200 UP
readiness 503 DOWN
tas-redis-boihxy
liveness 200 UP
readiness 200 UP
status=exited exit=143 oom=false
2026-12-14 13:05:56 INFO  [main] [] top.continew.admin.ContiNewAdminApplication - Started ContiNewAdminApplication in 8.906 seconds (process running for 9.437)
2026-12-14 13:05:58 INFO  [tomcat-shutdown] [] org.springframework.boot.tomcat.GracefulShutdown - Graceful shutdown complete
2026-12-14 13:05:58 INFO  [SpringApplicationShutdownHook] [] com.zaxxer.hikari.HikariDataSource - HikariPool-1 - Shutdown completed.
2026-12-14 13:06:09 INFO  [main] [] top.continew.admin.ContiNewAdminApplication - Started ContiNewAdminApplication in 8.79 seconds (process running for 9.317)
2026-12-14 13:06:24 INFO  [tomcat-shutdown] [] org.springframework.boot.tomcat.GracefulShutdown - Graceful shutdown complete
2026-12-14 13:06:24 INFO  [SpringApplicationShutdownHook] [] com.zaxxer.hikari.HikariDataSource - HikariPool-1 - Shutdown completed.
```

另一次启动后先检查 OpenAPI，再断开临时 MySQL 与 Java 网络的连接，约 30 秒后收到未就绪响应。重新接入后恢复。以下为同轮输出节选。

```text
Java ready
liveness 200 UP
readiness 200 UP
v3/api-docs 200
{"code":"1","msg":"服务器异常，请联系管理员","data":null,"timestamp":1797253604630,"success":false}
liveness 200 UP
readiness 503 DOWN
liveness 200 UP
readiness 200 UP
```

依赖健康时匿名访问 /v3/api-docs 得到 HTTP 200 和业务错误体，未取得 OpenAPI 文档。prod 配置开启 NextDoc4j 生产模式，具体原因待 Java 组核对。未放开鉴权或修改业务实现。测试后已停止并移除 Java 容器和临时依赖，保留本地镜像及两个 Java 命名卷。

## 后续建议

Java CI 用相同提交构建完整镜像，在隔离依赖上复验探针、SIGTERM、卷权限及真实业务流程。评审基础镜像摘要、同名依赖、存储、定时任务和[迁移审计](java-migration-audit.md)后，再设计独立 GHCR 仓库、按提交和摘要追踪的镜像、发布环境审批及回滚。继续隔离 Python 发布权限与流程。
