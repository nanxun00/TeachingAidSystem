# 教学辅助系统文档索引

> 状态：现行入口 ｜ 更新：2026-12-17 ｜ 对象：新成员、各团队维护者、验收人员和 Codex

从[根 README](../README.md)了解项目，在[根 AGENTS.md](../AGENTS.md)核对工程约束，再阅读[团队职责](team/responsibilities.md)、[系统架构](architecture/system.md)和任务对应的专业文档。

## 按角色查阅

| 角色 | 建议顺序 |
| --- | --- |
| 新成员 | 根 README → 根 AGENTS.md → 团队职责 → 系统架构 → 目标模块设计 → 局部 AGENTS.md |
| Java 与前端协作方 | 团队职责 → 系统架构 → 系统 HTTP 或五路契约 → Java 交接快照及待确认差异 |
| Python 成员 A/B/C/D | 团队目录矩阵 → 工程架构的模块职责 → 公共数据契约与对应 Service 章节 → Python 局部 AGENTS.md → 服务接入示例 |
| Python 技术负责人 | 团队职责 → PLATFORM-001 → 工程规范与契约 → 进度、评测、待确认项 |
| 需求与验收人员 | 需求原件与指标 → 用例设计 → 评测账本，跨团队能力按实际联调验收 |

从根目录开始的 Codex 会话应显式打开目标区域的局部指令。新会话也可从目标服务目录启动，由 Codex 按项目根至当前工作目录加载指令链。[Codex AGENTS.md 指南](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

## 需求与权威来源

| 来源 | 用途与边界 |
| --- | --- |
| [需求与 Python 范围](requirements/python-scope.md) · [需求原件](../python-service/docs/教学辅助系统需求文档.docx) | 原件定义产品范围与验收指标；Markdown 提供需求到 Python 的映射。受控版本待确认 |
| [团队职责](team/responsibilities.md) · [团队分工 V1.1 PDF](../python-service/docs/教学辅助系统团队开发分工与技术栈方案_V1.1.pdf) | 确认团队和成员边界，再按现行工程映射定位目录。个人职责优先查最新个人任务书 V2.0，当前仓库缺件 |
| [PLATFORM-001](decisions/python-platform-baseline.md) | 查已评审的 Python 方向和适用范围。跨团队接口仍需共同确认 |
| [当前代码](../python-service/app/) · [测试](../python-service/tests/) | 验证当前实现。正式需求的验收范围以原件为准 |
| [归档](#archive) | 追溯历史上下文。开始任务时按现行指令、职责和专业文档执行 |

## Architecture

| 文档 | 用途 |
| --- | --- |
| [系统整体架构与目录导览](architecture/system.md) | 查看目标调用链、实际目录树、功能实现位置和后续更新方式 |
| [Python 工程架构](architecture/python-platform.md) | 模块化单体、六大模块、平台组件、依赖与技术决策明细 |
| [Python 运行现状](architecture/python-runtime.md) | FastAPI 请求链、追踪、授权与后续运行边界 |
| [模块设计与验收](architecture/python-module-design.md) | 场景、输入输出、依赖和可验证样例 |
| [Python 交付路线图](architecture/python-delivery-roadmap.md) | 平台工程、联调、存储与 CI 阶段验收 |
| [AI 用例路线图](architecture/ai-use-case-roadmap.md) | 用例优先级、业务效果和评测步骤 |

## Contracts

| 文档 | 用途 |
| --- | --- |
| [Python 系统 HTTP](contracts/python-system-http.md) | 已实现的系统 GET、原三字段响应、状态码与请求追踪 |
| [Java → Python 五路契约](contracts/java-python-five-operations.md) | 离线 DTO、顶层业务字段和联调待确认项。五个业务 POST 尚未注册 |
| [Java 交接原稿](contracts/java-handoff-reference.md) | 交接时的 Java 调用点、示例报文及降级描述，待实际消费者复核 |
| [Python 公共数据](contracts/python-data.md) | 资源与证据、委托身份、Envelope、任务事件及后续数据类型 |
| [Python Service](contracts/python-services.md) | 各模块公开接口、公共装配、目标调用流程及候选 REST 路径 |
| [双向业务调用提案](contracts/java-python-bidirectional-proposal.md) | 检索、成绩摘要、长任务及失败响应的候选报文 |
| [D 模块接口清单（跨模块对齐稿）](contracts/python-d-module-contract.md) | 组卷、学情分析的 Schema、Service、样例及 A/B/Java 待确认项 |

## Development 与 Guides

| 文档 | 用途 |
| --- | --- |
| [Vue 构建与持续集成](development/vue-ci.md) | 前端检查、构建产物、基线问题与分支保护 |
| [Vue 持续交付架构设计](development/vue-cd-architecture.md) | 容器入口、生产配置、镜像发布与回滚候选方案 |
| [Vue 本地容器化](development/vue-docker.md) | 开发镜像、Nginx 静态服务、本地启动与验收 |
| [Vue 镜像检查与 GHCR 发布](development/vue-image.md) | PR 镜像冒烟、main 发布条件、SHA 与 Digest 验收 |
| [Vue 生产部署准备与验收](development/vue-server-prep.md) | 远程镜像检查、生产参数、入口及镜像交付清单 |
| [Vue 自动部署与服务器初始化](development/vue-deployment.md) | SSH 交付、权限、审批、部署事务及回滚验收 |
| [Vue ESLint 审计](development/vue-eslint-audit.md) · [基线与评审](development/eslint-baseline.md) | 存量诊断、增量检查、安全登记与基线更新 |
| [Java 构建与持续集成](development/java-ci.md) | Maven Wrapper、本地验证、工作流触发与产物 |
| [Java CD 前置治理](development/java-cd-foundation.md) | 探针、配置、隔离验证与容器化约束 |
| [Java 本地容器化](development/java-docker.md) | Thin JAR 镜像、独立 Compose、启动与验收 |
| [Java 迁移审计](development/java-migration-audit.md) | MySQL 变更逐项分类、风险与审核流程 |
| [Java CD 服务器初始化与独立身份](development/java-server-bootstrap.md) | Python 密钥审计、Java 双密钥、GitHub 环境和 Xshell 权限清单，待评审 |
| [Java CD 架构](development/java-cd-architecture.md) · [签名协议](development/java-cd-protocol.md) · [运行手册](development/java-cd-operations.md) | 离线摘要部署、健康检查、回滚与本地复验 |
| [Java CD 安全](development/java-cd-security.md) · [数据库部署风险](development/java-database-deployment-risk.md) | 权限边界、历史迁移与后台任务上线条件 |
| [Python 启动与接入指南](../python-service/README.md) | 本地安装、运行、日志、依赖注入和 Service 示例 |
| [Python 发布与部署](development/python-deployment.md) | Actions、服务器首次配置、Secrets、健康检查和回滚 |
| [Python 工程规范](development/python-standards.md) | 专项开发规范、测试方法、PR 审核与交付 |
| [Python 进度](development/python-progress.md) · [评测账本](development/python-evaluation.md) | 任务回执、验证命令、实测结果和覆盖范围 |
| [项目开发日志](development/project-log.md) | 跨团队里程碑、工程变化与验证摘要 |
| [文档盘点](development/documentation-audit.md) | 整理前清单、迁移依据、已查到的冲突和待确认项 |

## Team

- [团队职责与目录矩阵](team/responsibilities.md)
- [TASK-000 现状核查](team/tasks/TASK-000.md)、[TASK-001 环境与离线契约](team/tasks/TASK-001.md)、[TASK-002 候选快照校验](team/tasks/TASK-002.md)、[PLATFORM-002-BATCH-1 公共契约](team/tasks/PLATFORM-002-BATCH-1.md)

## Decisions

- [PLATFORM-001 Python 架构基线](decisions/python-platform-baseline.md)
- [渐进集成提案](decisions/java-python-integration-proposal.md)，原单独编号 ADR-001，仍待跨团队确认。

## Archive

- [早期 Python 团队任务草案](archive/python-team-task-draft.md)，当时的技术与职责建议供回溯。
- [项目背景与状态快照](archive/project-context.md)，当前概况见系统架构。
- [Java 与 Python 联合架构 V0.9 评审原件](../python-service/docs/教学辅助系统_Java与Python完整架构设计_推荐评审稿.docx)，早期建议材料，原件原位保留。

## 维护

- 中文正文保留标准英文技术名词。新建普通 Markdown 用小写短横线命名；README.md、AGENTS.md、任务编号和受控原件沿用既有命名。使用一个一级标题，章节按层级递进。
- 核心文档在开头说明目的、对象、状态和有效日期。仅为确有版本含义的基线注明版本。状态采用已确认、进行中、待确认、已归档；涉及实现时另标已实现或已确认待开发。已确认决策写明来源和范围，已实现能力链接代码或验证证据。
- 需求、架构决策、接口字段和团队职责各维护权威来源。其他页面用相对链接引用。历史文件保留正文与原日期，可在文件头加入替代链接，移动后检查所有入链、出链和章节锚点。
- 在同一变更中更新受影响的文档和索引。契约变更由两端确认路径、响应包装、鉴权和降级，附合成样本与验证记录。公共分工、架构与契约变更由相应负责人审核。
