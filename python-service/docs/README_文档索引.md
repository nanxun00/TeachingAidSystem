# 教学辅助系统 Python 公共规范文档索引

> 版本：V1.0 \| 状态：架构基线文档包\
> 适用范围：Python 技术负责人、成员 A/B/C/D、Java/前端协作方及 Codex

## 1. 本文档包包含什么

本包对应已确认的四份 Python
团队公共规范。它们是全体成员共同遵循的工程规则，不等同于后续四份成员专项开发文档。

  -------------------------------------------------------------------------------------------------------
  顺序                    文档                             主要回答的问题
  ----------------------- -------------------------------- ----------------------------------------------
  01                      `01_Python工程架构文档.md`       工程怎么组织？模块负责什么？谁可以调用谁？

  02                      `02_Python数据契约文档.md`       模块之间传什么数据？字段、类型和来源是什么？

  03                      `03_Python_Service接口文档.md`   模块提供什么
                                                           Service？参数、返回、异常和调用方式是什么？

  04                      `04_Python开发规范文档.md`       团队如何写代码、测试、分支协作和提交 PR？
  -------------------------------------------------------------------------------------------------------

## 2. 推荐阅读顺序

1.  全员先读 01，理解架构、数据所有权和模块边界。
2.  全员再读 02，理解公共 Schema 和跨模块数据。
3.  模块负责人重点读 03，按 Service 契约实现。
4.  全员遵守 04，尤其是目录权限、测试、Git 和 PR 规则。

## 3. 冻结范围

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

## 4. TBD 管理原则

文档中标记 `[TBD]`
的事项不是遗漏，而是刻意保留的跨团队或实现决策。典型事项： - Java
实际框架、数据库、JWT Claims/JWKS 和 API 路径。 - 全局 ID 格式及知识点
ID 生成权。 - MinIO Bucket/前缀、凭据和预签名策略。 -
依赖精确版本、部署资源规格。 - 难度、掌握度、组卷约束权重等教研参数。 -
Task 重试次数、事件保留、LangGraph Checkpointer 兼容版本。

关闭 TBD 时，更新对应文档、OpenAPI、Schema 和测试，并通过 PR
留痕。不得让 Codex 自行猜测 TBD。

## 5. 可用实现与接入入口

四份规范已落入本目录。PLATFORM-001 已完成架构审核。第一批代码、测试命令及生产接入边界见 [PLATFORM-002-BATCH-1 任务卡](tasks/PLATFORM-002-BATCH-1.md)。

- 新成员从 [Python README](../README.md#成员接入) 进入实际工程。ModelGateway、JavaClient 只读接口、Mock、Service 示例与 PR 检查已落地。生产 Provider 与跨团队协议待联调。
- A/B/C/D 从 `app/contracts/` 导入公共类型。Java 五路离线 DTO 与系统 GET 的现行格式分别见 [五路契约](api-contracts.md) 和 [系统 API](API_DESIGN.md)。
- 第一批提供离线 Contract、Service 异常、授权检查入口与平台 HTTP 响应适配。身份验证与资源策略的真实实现等待 Java 协议；Task 目前只有数据类型。
- 跨服务 API、身份 Claims、ID 与 MinIO 对象访问待双方确认。后续批次单独排期、实施与验收。

## 6. 源资料

-   教学辅助系统需求文档.docx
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
