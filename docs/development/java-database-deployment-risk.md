# Java 上线前的数据库与后台任务检查

> 2026-12-15 · 代码静态审计和隔离容器验证。生产库、实际迁移历史、锁、权限与备份均未检查。当前禁止启用生产 CD。

## 当前边界

[prod 配置](../../java-backend/continew-server/src/main/resources/config/application-prod.yml) 关闭 Liquibase。[构建上下文](../../deploy/java-backend/Dockerfile.dockerignore) 排除变更目录。[入口](../../deploy/java-backend/entrypoint.sh) 拒绝额外参数并固定关闭 Liquibase、SQL 初始化和 SnailJob。[变量检查](../../deploy/java-backend/check-env.sh) 拒绝开启迁移、root 数据库账号及常见启动覆盖项，部署程序在加载镜像前再次检查 Compose 开关。生产应用账户应由 DBA 限制为必需的业务权限，无 DDL、授权或迁移元数据写权限。不能依靠 DDL 限制阻止业务删除。

隔离测试只在临时 MySQL 创建[空视图](../../deploy/java-backend/ci/empty-views.sql)，没有启动 Liquibase。readiness 检测连接，不能证明权限、所有表列、索引、数据语义、加密材料或历史文件兼容。模拟结构不兼容时部署返回失败并尝试恢复应用。实际迁移失败未执行、未验收。

## 历史迁移风险

[主清单](../../java-backend/continew-server/src/main/resources/db/changelog/db.changelog-master.yaml) 的 19 个 MySQL 文件、44 项变更详见[逐项审计](java-migration-audit.md)。本阶段没有修改或重放历史 SQL。

- DBA 应比对 DATABASECHANGELOG 中的路径、作者、ID、执行类型和校验和。改路径、历史缺失或错误基线会让已做过的变更再次成为候选。MARK_RAN 不能证明结构存在，main_data 的 validCheckSum ANY 需另比对文件哈希。检查 runAlways、runOnChange 和历史手工改表。
- 早期空库测试中 edu-table-017 使用 COLUMNS.INDEX_NAME 且未限定当前库，曾中止。未修复。edu-drop-unused-001 删除九表，随后重建资料表无法恢复二进制。prod-clean-001、公告统一、角色和示例清理可移除真实记录。**禁止原样补跑或用空表掩盖缺失数据。**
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
3. 任一数据库检查失败都应拒绝 Environment 审批。CD 不会自动感知独立 DBA 作业结果。**应用回滚仅替换 Java 镜像和版本记录**，无法撤销数据库、Redis、文件、已发送消息或日志清理。结构不兼容时暂停发布并由 DBA 与业务负责人决定恢复方案。
