# Java 上线前的数据库与后台任务检查

> 2026-12-17 · 代码静态审计和隔离容器验证。生产库、实际迁移历史、锁、权限与备份均未检查。当前禁止启用生产 CD。

## 当前边界

[prod 配置](../../java-backend/continew-server/src/main/resources/config/application-prod.yml) 关闭 Liquibase。[构建上下文](../../deploy/java-backend/Dockerfile.dockerignore) 排除变更目录。[入口](../../deploy/java-backend/entrypoint.sh) 拒绝额外参数并固定关闭 Liquibase、SQL 初始化和 SnailJob。[变量检查](../../deploy/java-backend/check-env.sh) 拒绝开启迁移、root 数据库账号及常见启动覆盖项，部署程序在加载镜像前再次检查 Compose 开关。生产应用账户应由 DBA 限制为必需的业务权限，无 DDL、授权或迁移元数据写权限。不能依靠 DDL 限制阻止业务删除。

隔离测试只在临时 MySQL 创建[空视图](../../deploy/java-backend/ci/empty-views.sql)，没有启动 Liquibase。readiness 检测连接，不能证明权限、所有表列、索引、数据语义、加密材料或历史文件兼容。模拟结构不兼容时部署返回失败并尝试恢复应用。实际迁移失败未执行、未验收。

## 历史迁移风险

[主清单](../../java-backend/continew-server/src/main/resources/db/changelog/db.changelog-master.yaml) 在历史 44 项基础上新增两项独立的性别列 DDL。八项历史清理默认过滤，当前默认执行 38 项。[历史逐项审计](java-migration-audit.md)保留当时的行为记录。

- DBA 应比对 DATABASECHANGELOG 中的路径、作者、ID、执行类型和校验和。改路径、历史缺失或错误基线会让已做过的变更再次成为候选。MARK_RAN 不能证明结构存在，main_data 已移除 validCheckSum ANY。未经验证的历史摘要必须由 DBA 对照原始来源核实。检查 runAlways、runOnChange 和历史手工改表。
- 早期空库测试中 edu-table-017 使用 COLUMNS.INDEX_NAME 且未限定当前库，曾中止。main 已改为查询当前库的 STATISTICS，本阶段在 MySQL 8.4 验证文件索引。历史 edu-drop-unused-001 曾删除九表，随后重建资料表无法恢复二进制。prod-clean-001、公告统一、角色和示例清理可移除真实记录。**禁止原样补跑或用空表掩盖缺失数据。**
- DATABASECHANGELOGLOCK 管迁移互斥，CD 的 deploy.lock 只串行 Java 部署。若锁残留或迁移失败，暂停放行，保存版本、失败语句、执行历史与锁持有者，由 DBA 排查仍在运行的实例和部分提交的 DDL。禁止自动释放锁、清空校验和、跳过失败项或连续重试。另批修复或恢复，脱敏副本验证后重新审批。

## 启动和后台副作用

排查范围为仓库 Java 源码中的调度注解、启动回调、异步执行和任务执行器。第三方自动配置、服务器外部任务和实际调度中心配置仍需联调。ContiNewAdminApplication 开启 Spring 调度。以下三处 @Scheduled 在当前配置下均需评审，即使尚无业务流量也可能执行。

| 入口 | 触发与影响 | 上线前责任 |
| --- | --- | --- |
| [LogCleanupJob](../../java-backend/continew-server/src/main/java/top/continew/admin/job/LogCleanupJob.java) | 初始延迟 10 秒，完成后间隔 5 分钟，忽略租户，删除登录和其他日志各最新 20 条以外的记录 | 业务与审计负责人确认保留期、归档和租户边界。可能早于健康判定 |
| [NoticePublishJob](../../java-backend/continew-server/src/main/java/top/continew/admin/job/NoticePublishJob.java) | SnailJob 关闭时每分钟查询到期公告，发送站内消息并改为已发布。开启时有同名 JobExecutor | 核对时区、待发量、重复投递、事务和跨租户影响 |
| [EduSyncQueueService](../../java-backend/continew-system/main/java/top/continew/admin/edu/service/EduSyncQueueService.java) | 默认每 5 秒轮询，Redis 运行标记有效期两小时。先移除队首再同步给学生，异常只记日志 | 核实队列隔离、遗留任务、幂等和补偿，避免中断丢任务 |
| DemoEnvironmentJob / SnailJobConfiguration | ResetEnvironmentData 执行器涉及演示数据重置和缓存，另有客户端启动事件监听 | 维持当前禁用配置，确认生产调度中心无重置任务 |
| FileStorageConfigLoader / SmsConfigLoader | 启动读取 sys_storage、sys_sms_config 并配置运行组件 | 核对存储根目录、密钥、短信路由，禁止误接真实通知通道做试验 |
| 其他启动回调 | 应用 Runner 记录启动信息，AccessTokenSecretValidator 校验密钥，DictItemServiceImpl 缓存枚举，SaTokenConfiguration 在就绪事件中更新权限缓存和排除项 | 这些回调中未发现主动迁移，仍需验证真实配置和依赖 |
| DatabaseLogDao / AuthTokenServiceImpl | 异步持久化日志，登录时并行查询权限、角色与密码期限 | 检查关停排空、写权限与连接池容量 |

## 上线阻断项

1. Java 负责人和 DBA 联签候选及上版 SHA、数据库结构基线、MySQL 版本、字符集、索引、租户约束、数据字典、Redis 键空间与文件存储映射。在脱敏副本分别验证新旧版本读写。先扩展兼容结构，待回滚窗口结束再另批收缩。
2. 在隔离副本演练备份恢复、启动超过一个清理周期、公告发布、同步异常和中断。明确是否需另行开发业务开关，当前未擅自停用功能。未获评审不得把生产连接交给试跑容器。
3. 任一数据库检查失败都应拒绝 Environment 审批。CD 在容器启动前只读验证 schema 与必要的已执行变更。DBA 仍需核实审批、备份和业务语义。**应用回滚仅替换 Java 镜像和版本记录**，无法撤销数据库、Redis、文件、已发送消息或日志清理。结构不兼容时暂停发布并由 DBA 与业务负责人决定恢复方案。

## 数据库准入与迁移流程

1. DBA 从待发布 Git SHA 取 `db/changelog/db.changelog-master.yaml` 和完整 SQL 目录。以实际生产库的脱敏副本验证备份恢复和旧版读写，核对历史校验和及待执行 SQL。Liquibase 使用与应用依赖相同的版本。按 `validate`、`status --verbose`、`update-sql`、DBA 复核、`update` 的顺序执行。通过受控配置提供 JDBC URL 和迁移账号。使用默认上下文。禁止执行 `legacy-cleanup`，除非另行评审其影响并获专项批准。
2. `legacy-cleanup` 保留历史 ID、作者、路径和 SQL 正文。它隔离旧菜单及角色清理、访客删除、公告清空、演示媒体覆盖、生产清理和删表。原混合迁移中的性别列改由独立、带列存在前置条件的 changeset 补齐。兼容已迁移旧库的字段检查由准入基线补上。系统初始 seed 仍包含示例数据、默认账号和存储配置，需在交付前审核。直接导入未知存量表结构可能发生冲突。
3. 部署主机使用 Oracle MySQL 8.0.46 或原有 8.4 客户端，用 root 拥有的 0600 文件 `cd/database.cnf` 保存独立准入账号，按[准入要求](#mysql-传输策略)配置 CA。隔离测试授予目标 schema 的 REFERENCES 以读取元数据，仅对 DATABASECHANGELOG 和 DATABASECHANGELOGLOCK 授予 SELECT，禁止读取业务表数据。禁用 DDL、DML 和授权能力。限制 TCP 来源。域名和端口取生产 Compose 实际解析的 DB_HOST、DB_PORT、DB_NAME，必须与应用连接到同一个 MySQL 实例。两种模式的准入均校验 MySQL 服务端身份。生产证书、DNS 和最小权限实际授权需在服务器验收时核对。
4. CD 验签后，用该账号执行签名绑定的 `database.sql`。SQL 在只读事务中收集 MySQL 版本、锁、变更历史、表和视图类型、字段类型及可空性、索引和约束。与从 MySQL 8.4 真实迁移导出的 `database.baseline` 比较，允许向后兼容的额外对象。要求每项必需 changeset 存在且 checksum 精确匹配。错误、缺少可信文件、未准备数据库或锁占用会停止候选镜像导入和容器切换。CI 对空库快照做精确比对，新增默认 changeset 时必须审查并更新基线。
5. 迁移期间暂停生产部署，避免准入查询之后仍有并发变更。管理员审核兼容性后再放行部署。准入规则检查已声明结构和迁移元数据，不能验证真实业务数据是否正确或记录曾否被手工伪造。保持应用自动迁移关闭。应用回滚只恢复镜像。破坏性或新旧版本不兼容的数据库变更须另行制定恢复窗口和经过演练的恢复方案。

隔离验收使用 `5ff3dab` 的原始资源构造历史库。真实生产可能有不同的路径、校验和、字符集或不完整的 DDL。发现差异时保留原记录和备份，禁止通配 checksum、自动清锁或通过标记已运行来覆盖问题。

## MySQL 8.0.46 首次接入

- 支持 MySQL 8.0.46 和原有 8.4.x，拒绝其他 8.0 补丁版本及 MariaDB。CI 使用独立 mysql:8.0.46 临时库，执行空库、重复、历史升级与拒绝用例。保留原有 791 行结构与校验和基线。历史文档中的 8.4 测试结果仍指原测试环境。
- 8.0.46 客户端不识别 `--no-login-paths`。固定 `--defaults-file` 并在受控环境中将 [MYSQL_TEST_LOGIN_FILE](https://dev.mysql.com/doc/refman/8.0/en/environment-variables.html) 指向不可创建的路径，避免加载个人登录配置。两种模式均使用 TCP。
- 现场共享实例为容器 `mysql`，宿主机映射端口 5001。若走宿主机映射，在 Java 的 java.env 配置 `DB_PORT=5001`。DB_HOST 必须同时可由宿主机和 Java 容器访问，不能直接套用回环地址或 CI 服务名。先核实绑定地址、路由和来源限制。正式 HTTPS 还要核实 CA 和证书名称，失败不得降级。禁止改变共享实例。CI 内部直连 3306，不发布数据库端口。
- 仅使用管理员已批准的独立业务库和独立账号，按上文流程在隔离副本验证。共享实例未经授权不得建库、改权限、执行迁移或更换证书。若没有已就绪的库和授权，保持部署关闭。

## MySQL 传输策略

验签后，CD 从正式 Compose 读取数据库目标。准入客户端和生产 JDBC 均固定使用 `VERIFY_IDENTITY`。应用的 HTTP 和 Cookie 行为继续由 `JAVA_DEPLOY_MODE` 控制。禁止另设数据源或 Liquibase URL 覆盖应用连接。

| 模式 | 准入客户端 | 应用 JDBC |
| --- | --- | --- |
| 未设置或 `https` | `VERIFY_IDENTITY` | `VERIFY_IDENTITY` |
| `http-demo` | `VERIFY_IDENTITY` | `VERIFY_IDENTITY` |
| 其他值或空字符串 | 拒绝 | 拒绝 |

### 两种模式共用的准入配置

`/opt/teaching-aid/java-backend/cd/database.cnf` 由 root 管理，root:root 0600。严格四行，无空行、注释或自定义连接参数。用独立只读账号替换占位值，不得使用 root、应用或迁移账号。

```ini
[client]
user=teaching_aid_reader
password=<只读账号密码>
ssl-ca=/opt/teaching-aid/java-backend/cd/mysql-ca.pem
```

`/opt/teaching-aid/java-backend/java.env` 中相关字段如下，以下为演示环境，示例地址和库名须替换。保留原文件的其他必填项、prod profile 和关闭迁移设置。

```dotenv
JAVA_DEPLOY_MODE=http-demo
APPLICATION_URL=http://demo.internal:5005
DB_HOST=10.0.0.8
DB_PORT=5001
DB_NAME=teaching_aid
DB_USER=teaching_aid_app
DB_PWD=<应用账号密码>
SPRING_LIQUIBASE_ENABLED=false
```

### 应用 JVM 的 MySQL 专用信任库

从受信渠道获取 DBA 确认指纹的公开 CA 证书。核对 CA 有效期、Basic Constraints、服务端完整证书链和 SAN。IP 地址必须有相应 IP SAN，DNS 名必须匹配 DNS SAN。主机准入读取 PEM，容器中的 Connector/J 读取独立的 PKCS12，仅信任导入的证书。保留 JVM 原有 HTTPS 信任范围。

在隔离的审核目录中，用 JDK 17+ 的 keytool 生成只含公共 CA 的无口令信任库。以下命令的 `changeit` 仅供 keytool 创建公开证书容器时使用。禁止导入私钥、客户端密钥或业务凭据。

```bash
test ! -e mysql-trust.p12 && keytool -importcert -alias mysql-ca \
  -file mysql-ca.pem -keystore mysql-trust.p12 -storetype PKCS12 \
  -J-Dkeystore.pkcs12.certProtectionAlgorithm=NONE \
  -J-Dkeystore.pkcs12.macAlgorithm=NONE -storepass changeit
keytool -list -keystore mysql-trust.p12 -storetype PKCS12 -storepass changeit
```

确认只有已批准的 trustedCertEntry。审批后由管理员在 java.env 同级预置 `mysql-trust.p12`，root:root 0644、普通文件、单链接、无扩展 ACL，父目录由 root 管理。正式 Compose 只读挂载到 `/app/mysql-trust.p12`，本地 Compose 可用 `JAVA_MYSQL_TRUST` 指向隔离夹具。入口拒绝缺失或空文件，JDBC 拒绝错误 CA 或主机名。信任库与准入 PEM 的指纹应一致。CA 轮换先测试候选与回退镜像，保留已审核旧信任库和配套 Compose。

### HTTPS 与独立迁移

恢复 HTTPS 时，使用 `JAVA_DEPLOY_MODE=https` 和 HTTPS Origin。主机客户端读取此文件，Java 容器和独立 Liquibase 进程的 JVM 也须分别信任签发 CA。仅安装主机证书不会更新 JVM 信任库。

应用和 CD 不运行 Liquibase。独立迁移工具使用 DBA 批准的同一目标、独立迁移账号及 `sslMode=VERIFY_IDENTITY`。隔离迁移夹具仅负责迁移历史和基线测试。

## 2026-12-22 排障增量

[Java 最新失败运行](https://github.com/nanxun00/TeachingAidSystem/actions/runs/50819292018) 在 Maven verify 阶段停止，continew-system 行、分支覆盖率分别为 0.031、0.034，未达到既有 0.033、0.036 门禁。[上一成功生产部署](https://github.com/nanxun00/TeachingAidSystem/actions/runs/50630728353) 对应已退出的现场容器，日志出现数据库连接拒绝。原内网映射地址已不可达，现场宿主 MySQL 监听 3306。必须由管理员核实原库身份、业务表、数据及只读准入，才可修改应用连接地址。公网转发由共享服务器管理员复核，未修改。

近期上传覆盖了生产探针、端口、Origin、数据库 TLS 策略及关闭自动迁移的配置。恢复受审配置并保留新增教师组卷路径。恢复历史清理 changeset 的显式 context 边界，去除新引入的 ANY 校验和豁免，新增存储域名更新须显式选择 storage-domain-maintenance。保留业务新增 edu_record_item DDL，隔离 MySQL 8.0.46 生成的准入基线只增加该表、字段、索引、主键及对应 changeset 共 25 行。新版本部署前由 DBA 核对现网 schema 并另行批准必要迁移，不自动执行历史清理或数据库迁移。生产配置默认关闭新增历史答题明细启动回填，由管理员单独批准后启用，保留原开发环境行为。

本地 JDK 17 / 经固定 SHA256 校验的 Maven 3.9.16 执行 continew-server 及依赖模块 verify，通过 41 个 system 测试、3 个 server 测试以及原 Spotless、SpotBugs、JaCoCo 门禁。system 行覆盖率 0.039066、分支 0.04。MySQL 隔离演练通过空库、重复执行、历史升级、文件数据保留、只读账号权限、schema 漂移、锁与 checksum 拒绝。Java CD 离线测试 113 项通过。生产恢复、真实数据库迁移签核、GitHub PR CI 与 CD 验收仍待完成。
