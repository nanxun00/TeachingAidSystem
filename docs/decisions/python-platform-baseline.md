# PLATFORM-001 Python 架构决策索引

> 版本：V1.0 ｜ 状态：Python 侧架构已评审，实施分批验收 ｜ 整理：2026-12-02 ｜ 对象：技术负责人、模块成员和跨团队协作方

本页用于查阅已经评审的 Python 公共基线和待确认边界。具体 ADR 编号见[工程架构决策表](../architecture/python-platform.md#12-adr-决策目录)，Java/Python 渐进集成提案的独立编号见[集成提案](java-python-integration-proposal.md)。

## 公共规范

| 文档 | 用途 |
| --- | --- |
| [Python 工程架构](../architecture/python-platform.md) | 模块边界、存储与运行方式、依赖方向 |
| [Python 数据契约](../contracts/python-data.md) | 公共 Schema、数据权威、Task/SSE |
| [Python Service 契约](../contracts/python-services.md) | 模块方法、调用、异常和集成范围 |
| [Python 开发规范](../development/python-standards.md) | 工程、测试和 PR 协作 |

## 冻结范围

本文件包依据《教学辅助系统需求文档》《明确分工讨论》《完善Python架构分工》《团队分工模式》《Agent
Skills 设计想法》及当前对话确认的 ADR-001～ADR-022。

已冻结的核心技术基线： - Java/Python 独立部署；Java 管业务事实，Python
管 AI 能力。 - Python 模块化单体：六大业务模块 + AI 公共平台。 - Main
Agent + Skills + Tools + LangGraph Workflows。 - Java 统一认证；Python
验证 JWT 并执行 RBAC/资源级权限。 - PostgreSQL + Milvus + Neo4j +
MinIO；Redis 非强制，MongoDB 首版不引入。 - Taskiq + RabbitMQ + 独立
Worker；PostgreSQL 保存任务状态，LangGraph Checkpointer 保存 Graph
状态。 - SQLAlchemy 2.x + asyncpg + Alembic。 -
REST/JSON、OpenAPI、Pydantic、统一 Task/SSE 契约。 - Model Gateway +
Provider Adapter + Model Router；平台统一模型配置并预留租户级配置。 -
OpenTelemetry、Prometheus、Grafana、LangSmith（生产需脱敏）。 -
Pytest、Ragas、Agent/业务评测；Ruff、Mypy、GitHub Actions、PR 审核。 -
Docker Compose，API 与 Worker 分开部署。

## TBD 管理原则

文档中标记 `[TBD]`
的事项不是遗漏，而是刻意保留的跨团队或实现决策。典型事项： - Java
实际框架、数据库、JWT Claims/JWKS 和 API 路径。 - 全局 ID 格式及知识点
ID 生成权。 - MinIO Bucket/前缀、凭据和预签名策略。 -
依赖精确版本、部署资源规格。 - 难度、掌握度、组卷约束权重等教研参数。 -
Task 重试次数、事件保留、LangGraph Checkpointer 兼容版本。

关闭 TBD 时，更新对应文档、OpenAPI、Schema 和测试，并通过 PR
留痕。不得让 Codex 自行猜测 TBD。

## 可用实现与接入入口

仓库记录显示 PLATFORM-001 已通过架构审核。第一批代码、测试命令及生产接入边界见 [PLATFORM-002-BATCH-1 任务卡](../team/tasks/PLATFORM-002-BATCH-1.md)。

- 新成员从 [Python README](../../python-service/README.md#成员接入) 进入实际工程。ModelGateway、JavaClient 只读接口、Mock、Service 示例与 PR 检查已落地。生产 Provider 与跨团队协议待联调。
- A/B/C/D 从 `app/contracts/` 导入公共类型。Java 五路离线 DTO 与系统 GET 的现行格式分别见 [五路契约](../contracts/java-python-five-operations.md) 和 [系统 API](../contracts/python-system-http.md)。
- 第一批提供离线 Contract、Service 异常、授权检查入口与平台 HTTP 响应适配。身份验证与资源策略的真实实现等待 Java 协议；Task 目前只有数据类型。
- 跨服务 API、身份 Claims、ID 与 MinIO 对象访问待双方确认。后续批次单独排期、实施与验收。

## 来源记录

原基线引用的来源列于下方。需求原件可在仓库核对，所列讨论原稿未见于当前工作区。

- [教学辅助系统需求文档](../../python-service/docs/教学辅助系统需求文档.docx)
-   项目框架搭建建议.txt
-   分支 · 项目框架搭建建议1.txt
-   明确分工讨论.txt
-   Agent Skills 设计想法.txt
-   完善Python架构分工.txt
-   分支 · 完善Python架构分工.txt
-   分析AI时代竞争力.txt
-   团队分工模式.txt

本文件包中的建议字段和接口不等于 Java 端已实现的
API。所有跨服务路径和细节以双方确认后的契约为准。
