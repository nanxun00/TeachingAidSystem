# Python 服务阶段路线图

> 状态：公共底座已实现，后续里程碑待验收 ｜ 更新：2026-12-07 ｜ 对象：各团队负责人和 Python 成员

Python 团队的架构方向已通过 PLATFORM-001 评审。对已经实现的代码、待开发能力和跨团队协议，分别以下表所列证据推进。[公共规范索引](../decisions/python-platform-baseline.md)

| 阶段 | 当前状态 | 下一项验收 |
| --- | --- | --- |
| 公共开发底座 | 锁定安装、系统 GET、日志追踪、契约、Mock 注入和 Service 示例可本地运行。PR 自动检查已配置 | 首次实际 PR 核对 `Python service tests` 的结果 |
| 四人模块开发 | A 已完成 MinerU 多格式解析、首版保守清洗、SQL Chunk Set 版本管理、Document Task/Worker/HTTP/SSE 和 BM25 Retrieval 最小闭环；Document 与 Retrieval 保持独立模块和独立验收 | 先完成 Document 剩余验收；随后单独完成 Embedding/Milvus、混合检索、RRF、Rerank、索引验证和 Java 管理接口 |
| Java 与模型接入 | 五路 DTO 有离线测试；Java 资源读取及模型文本、向量接口有替身。真实调用待联调 | 双方确认调用方版本、凭据、资源范围、失败响应、超时与请求 ID；模型接入核对输出质量、版本、预算和日志脱敏 |
| 存储与任务运行 | Document 已有 SQLAlchemy async Repository、tenant 复合键、Task/Outbox、原子 claim/lease、持久化 TaskEvent、Worker 和 SSE 重放；SQLite 与真实 PostgreSQL 的迁移、并发、重启和租约恢复已验证。Milvus、Neo4j、MinIO、Taskiq/RabbitMQ 仍待环境 | 联调正式消息投递与 Java 回调；随后由独立 Retrieval 接入 Milvus/索引验证 |
| 工程检查扩展 | Ruff、Mypy、Schema 差异检查等列入开发规范 | 锁定工具、选定规则和范围，取得可复现基线后再加入 PR 检查 |

根目录和服务 README 供新成员启动，历史阶段回执保留在[开发日志](../development/project-log.md)和 [Python 进度](../development/python-progress.md)。业务验收仍需对应的脱敏课程样本、教研指标及 Java 消费者验证。
