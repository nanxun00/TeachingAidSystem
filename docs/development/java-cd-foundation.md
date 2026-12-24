# Java 容器化前置治理

> 状态：本地验证，禁止生产发布 ｜ 更新：2026-12-14 ｜ 基线：b8b2325966006bba06c87379e4b847d6f0b13d84

现行本地镜像与启动流程见[Java 本地容器化](java-docker.md)。下文记录前置治理阶段的环境和后续建议。

## 已实现及验证边界

[服务 POM](../../java-backend/continew-server/pom.xml) 使用受管 Boot 4.1.1 Actuator。Thin JAR 排除 server 重复的 mapper/，由 continew-system 提供 16 份相同 XML。原打包启动时 UserMapper SQL 片段重复注册。ProductionConfigurationTest 按字节检查映射副本，新增独有映射要同步调整打包规则。未修改业务实现或 Fat JAR。

[基础配置](../../java-backend/continew-server/src/main/resources/config/application.yml) 限定 Actuator 为只读 health，关闭发现页、JMX 暴露、组件和详情显示。dev 与 prod 的 Sa-Token 仅新增两个精确例外。排除统一响应包装和高频请求日志，避免故障体带 success=true。组成员校验开启。livenessState 仅反映应用存活，readinessState、db、redis 共同判断能否接流量。Python、邮件、短信和调度不进入这两组。聚合 health 仍可包含其他指标，实测曾返回 503，不作为发布依据。网关应阻止外网访问整个 /actuator 前缀。

本机 Docker 引擎不可用。回环独立进程 MySQL 8.4.13、Redis 7.4.12，端口 33384 和 36374，临时凭据、独立数据目录。空库重放在 edu-table-017 失败，详见[迁移审计](java-migration-audit.md)。以下使用该部分初始化的隔离库、关闭 Liquibase 和 SnailJob 的 prod Thin JAR，移除开发配置和迁移资源后一次启动日志 8.147 秒。仅证明探针与连接，不能证明表完整、业务可用、容器兼容或生产容量。

|本地 127.0.0.1:18001 实测|/actuator/health/liveness|/actuator/health/readiness|
|---|---|---|
|正常、每次单独恢复后|200 UP|200 UP|
|停 MySQL|200 UP|503 DOWN|
|停 Redis|200 UP|503 DOWN|

仅在独立回环进程临时显示组件，观察到 livenessState、db、readinessState、redis，启动中 readinessState 从 OUT_OF_SERVICE 转为 UP。故障日志分别命中 DataSourceHealthIndicator 和 DataRedisReactiveHealthIndicator，Redisson 4.8.0 连接实际参与，无需新适配。响应仅 status，env 与 beans 匿名请求 401。可用 `python3 deploy/java-backend/test-health.py` 检查，单依赖故障时加 `--down`。脚本不操作服务。MySQL 断连可能等待连接池约 30 秒，发布探测应区分超时与未就绪，先用 45 秒请求上限和总等待预算，再据压测调整。容器存活探测只读 liveness，切流前另查 readiness、迁移版本和业务冒烟。

## 下一阶段启动约束

- 按[变量清单](../../deploy/java-backend/java.env.example)从受控运行环境注入，禁止提交真实 env、构建参数传密、打印环境或开启命令跟踪。独立 java-production、SSH 身份、签名、目录 /opt/teaching-aid/java-backend 与 Compose 项目。入口先运行 `bash /app/check-env.sh`，失败退出，成功后 exec Java 并固定参数 `--spring.profiles.active=prod --spring.liquibase.enabled=false`。禁止任意覆盖启动参数、外部配置和 JVM 选项。模板检查需由未来入口调用，不能替代密钥强度和实际连接校验。
- DB_USER 限业务库所需权限。两种令牌各用独立高熵值，至少 32 字符。AES 密码与 RSA 密钥对需稳定、分环境托管、备份并演练历史密文解密。APPLICATION_URL 使用真实 HTTPS 前端 Origin，核对 Cookie、跨域和 WebSocket。模板以 CONTINEW_STARTER_LOG_INCLUDES 限制日志字段，禁用 DEBUG、请求和响应头及正文采集，限制读取和保留期。DatabaseLogDao 依赖头和响应体解析租户、跟踪号和登录审计，需验证实际过滤效果及审计完整性后才允许上线。
- 首轮 SNAIL_JOB_ENABLED=false。关闭时 Feign 仍解析 SCHEDULE_PASSWORD，令牌与密码使用不可用于真实服务的随机值，地址限回环。后续启用需复审检查脚本、服务端地址、组、命名空间、令牌与任务副作用。
- 仅在批准的共享内部网络设置 AI_PYTHON_URL 为 Python 服务 DNS 的 HTTP 8000 地址。容器内 localhost 不通向另一容器。保留 Python 宿主机 18000，Java 第二阶段已确定 127.0.0.1:18001 映射 8080。未验证真实 AI 契约。
- 备份 sys_storage 和文件，核对 local_dev 的 Windows 默认路径及未启用的 local_prod 相对目录。管理员通过受审配置新增 Linux 本地存储，持久卷按 UID/GID 10001 授予 /app/data/file 和 /app/logs 写权，禁止全局可写。复制并校验旧文件、试读写下载后切换唯一默认项，保留旧映射和恢复点。edu_material_file 二进制内容需另随库备份。未改种子。
- 下一阶段用 Java 17、Wrapper 3.9.16 和 Maven 缓存构建同 SHA 的完整 target/app，现有 CI 单独 JAR 不足。多阶段镜像只复制 bin、审核过的运行依赖 lib、application.yml、application-prod.yml、logback-spring.xml 与必要模板。排除 dev、生成器配置、历史 SQL、测试依赖与本地密钥，先回归依赖裁剪。使用非 root JRE、容器内存上限、SIGTERM 宽限和可轮换日志。GHCR 按 SHA 与 digest 固定，后续在完整 Git 历史的仓库根目录运行 `bash .github/scripts/check-version.sh java "$IMAGE_SHA"`，仅在命令成功且输出 `current=true` 时继续发布。部署时使用独立锁并校验已部署版本。先验证 Compose 隔离和回滚，再评审自动发布。
