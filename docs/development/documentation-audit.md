# Markdown 文档盘点与迁移记录

> 盘点日期：2026-12-02 ｜ 状态：盘点完成，跨团队待确认项见下文 ｜ 对象：项目维护者和各服务负责人

盘点基线为 `dev/python-request-tracing` 的 `1d81126`，本地相对已记录的上游领先 6 个提交。暂存区为空，唯一未跟踪的项目 Markdown 是 Python 服务目录里的本地开发指南。下表路径为整理前路径，相对仓库根目录。共 28 份已跟踪 Markdown、1 份未跟踪指南、4 份 Git 忽略的本地 Markdown；另有 15 份虚拟环境或缓存中的 Markdown，属于依赖或工具产物。

## 逐文件盘点

| 文件路径 | 文档类型 | 核心内容 | 当前状态 | 建议处理方式 |
| --- | --- | --- | --- | --- |
| `AGENTS.md` | 根指令 | 团队范围、依赖取舍、Git 与验证约束 | 生效，入口分散 | 保留根位置，补架构与导航，统一公共规则 |
| `README.md` | 项目入口 | 双后端角色、uv 启动、系统 GET 和 PR | 可用 | 补目录、技术栈和统一索引 |
| `other/docs/ARCHITECTURE.md` | 系统架构 | Web → Java → Python、数据所有权、跨服务接入状态 | 有效 | 迁入 architecture，吸收背景页的项目概况与选型依据。现位于 [docs/architecture/system.md](../architecture/system.md) |
| `other/docs/PROJECT_CONTEXT.md` | 项目背景 | 六领域、技术选择理由、当前能力与待确认事项 | 与系统架构、根 README、需求摘要部分重复 | 合并仍有效信息，保留原快照于 archive。现位于 [docs/archive/project-context.md](../archive/project-context.md) |
| `other/docs/DEVELOPMENT_LOG.md` | 跨团队日志 | 初始化、请求追踪、离线契约和平台验证证据 | 历史流水 | 迁入 development，保持日期与历史结果。现位于 [docs/development/project-log.md](../development/project-log.md) |
| `other/docs/PYTHON_ROADMAP.md` | 共享路线图 | 公共底座、模块开发、Java/模型联调、存储与 CI | 有效，里程碑非部署声明 | 迁入 architecture。现位于 [docs/architecture/python-delivery-roadmap.md](../architecture/python-delivery-roadmap.md) |
| `python-service/AGENTS.md` | Python 局部指令 | 服务目录、测试、授权校验与交接 | 生效，测试命令和工作区核对重复 | 保留局部范围，明确唯一测试命令与按任务查阅 |
| `python-service/README.md` | Python 运行指南 | 环境、配置、日志、系统探针、四人离线示例 | 有效 | 保留运行教程，将分工矩阵移到 team |
| `python-service/docs/01_Python工程架构文档.md` | Python 规范 | 模块依赖、技术基线、ADR 编号和 TBD | PLATFORM-001 基线，含直连示意冲突 | 迁入 architecture，保留决策表并提示跨团队边界。现位于 [docs/architecture/python-platform.md](../architecture/python-platform.md) |
| `python-service/docs/02_Python数据契约文档.md` | 平台数据契约 | 资源来源、身份、Envelope、模块 DTO、Task/SSE | 部分类型已实现，部分是目标契约 | 迁入 contracts，标明系统 GET 与五路适用边界。现位于 [docs/contracts/python-data.md](../contracts/python-data.md) |
| `python-service/docs/03_Python_Service接口文档.md` | Python Service 契约 | A–D Service 签名、装配、REST 提案及调用流程 | 平台部分可用；外部路径待确认 | 迁入 contracts，保留目标签名和示例。现位于 [docs/contracts/python-services.md](../contracts/python-services.md) |
| `python-service/docs/04_Python开发规范文档.md` | Python 工程规范 | 模块规则、日志安全、测试、并行流程和专项细节 | 有效，公共 Git/指令与局部 AGENTS 重复 | 迁入 development，公共规则链接主指令。现位于 [docs/development/python-standards.md](../development/python-standards.md) |
| `python-service/docs/AI_ROADMAP.md` | Python 用例路线 | 检索、学情、评阅、知识关系和验收顺序 | 用例计划；与共享路线图层级不同 | 迁入 architecture，区分业务路线与工程里程碑。现位于 [docs/architecture/ai-use-case-roadmap.md](../architecture/ai-use-case-roadmap.md) |
| `python-service/docs/AI接口与Python对接说明.md` | Java 交接参考 | 五路 Controller/Service、JSON、前端降级、测试数据示例 | 交接快照，当前分支无 Java 源码可独立核验 | 原文迁入 contracts，标记待调用方复核。现位于 [docs/contracts/java-handoff-reference.md](../contracts/java-handoff-reference.md) |
| `python-service/docs/API_DESIGN.md` | HTTP 契约与提案 | 两个系统 GET、错误、追踪；检索、成绩和长任务样例 | 系统契约已实现，其余为候选 | 拆分现行系统契约与完整双向候选方案。现位于 [docs/contracts/python-system-http.md](../contracts/python-system-http.md) |
| `python-service/docs/ARCHITECTURE.md` | Python 现状说明 | FastAPI 请求路径、追踪与旧领域示意、五路范围 | 运行说明有效；早期领域名只供理解 | 迁入 architecture，链接现行模块和目标基线。现位于 [docs/architecture/python-runtime.md](../architecture/python-runtime.md) |
| `python-service/docs/MODULE_PLAN.md` | 模块用例设计 | 文档、检索、评阅、学情、Agent 的场景和验收 | 有独立验收细节；命名与技术选型有较早口径 | 迁入 architecture，保留原验收细节并标记边界。现位于 [docs/architecture/python-module-design.md](../architecture/python-module-design.md) |
| `python-service/docs/README_文档索引.md` | Python 平台基线索引 | 四份规范、已审定组件、TBD 和 source 清单 | 有效，导航与新总站重叠 | 迁入 decisions，保留为 PLATFORM-001 决策入口。现位于 [docs/decisions/python-platform-baseline.md](../decisions/python-platform-baseline.md) |
| `python-service/docs/TEAM_TASKS.md` | 早期任务草案 | A–D 的首批设想与 C-01～05 待评审选项 | 已标记历史草案 | 迁入 archive，保留正文与历史验收指标。现位于 [docs/archive/python-team-task-draft.md](../archive/python-team-task-draft.md) |
| `python-service/docs/api-contracts.md` | 五路草案 | 五条 POST 的 DTO、顶层字段、缺省/null 与失败语义 | DTO 已测，业务路由及 Java 联调待完成 | 迁入 contracts，关联交接原稿及 fixture。现位于 [docs/contracts/java-python-five-operations.md](../contracts/java-python-five-operations.md) |
| `python-service/docs/decisions/ADR-001.md` | 集成提案 | 渐进建设、先保五路、URL 和包装差异 | 提议；编号与 PLATFORM-001 决策表的 001 重名 | 用描述性文件名保留，明确两个编号体系。现位于 [docs/decisions/java-python-integration-proposal.md](../decisions/java-python-integration-proposal.md) |
| `python-service/docs/requirements.md` | 需求映射 | FR/NFR、验收数字、拟议 Python 范围 | 原件已核对；受控版本待确认 | 迁入 requirements，原件保持原位置和内容。现位于 [docs/requirements/python-scope.md](../requirements/python-scope.md) |
| `python-service/docs/evaluation.md` | 验收账本 | 19/36/45/71/84 项阶段测试与 HTTP/OpenAPI 证据 | 有效历史证据 | 迁入 development，保留结果和覆盖边界。现位于 [docs/development/python-evaluation.md](../development/python-evaluation.md) |
| `python-service/docs/progress.md` | Python 交接 | 五路 404、DTO、候选校验、平台一期与底座交付 | 有效历史回执 | 迁入 development，与全项目日志各保留其粒度。现位于 [docs/development/python-progress.md](../development/python-progress.md) |
| `python-service/docs/tasks/TASK-000.md` | 任务回执 | 五路与现状核查、第一阶段前置 | 已完成本地核查 | 迁入 team/tasks，保留当时约束。现位于 [docs/team/tasks/TASK-000.md](../team/tasks/TASK-000.md) |
| `python-service/docs/tasks/TASK-001.md` | 任务回执 | 锁定环境、启动、五路离线模型、联调门槛 | 离线验收，真实调用待验证 | 迁入 team/tasks。现位于 [docs/team/tasks/TASK-001.md](../team/tasks/TASK-001.md) |
| `python-service/docs/tasks/TASK-002.md` | 任务回执 | 候选快照、重复和冲突诊断、输出 ID 验收 | 本地已验证，历史记录标为待审核 | 迁入 team/tasks。现位于 [docs/team/tasks/TASK-002.md](../team/tasks/TASK-002.md) |
| `python-service/docs/tasks/PLATFORM-002-BATCH-1.md` | 任务回执 | 公共身份、资源、Task 与 HTTP 适配，本地测试边界 | 第一期已实现，生产鉴权和任务运行待接入 | 迁入 team/tasks。现位于 [docs/team/tasks/PLATFORM-002-BATCH-1.md](../team/tasks/PLATFORM-002-BATCH-1.md) |
| `python-service/docs/教学辅助系统开发流程与技术攻坚指南.md` | 未跟踪本地参考 | 分块、RAG、图谱、组卷、Agent 方案及个人部分 | 草案；存在用户未提交内容 | 原位原样保留，排除在共享权威体系外 |
| `.codex-local/README.md` | 本地说明 | 忽略目录用途及使用方式 | 私有 | 原位保留 |
| `.codex-local/PERSONAL_CONTEXT.md` | 本地上下文 | 个人上下文 | 私有 | 原位保留 |
| `.codex-local/AI_IDEAS_AND_LEARNING.md` | 本地笔记 | 学习和探索记录 | 私有 | 原位保留 |
| `.codex-local/TASK_LOG.md` | 本地日志 | 本地任务记录 | 私有 | 原位保留 |

## 冲突与证据

| 主题 | 来源差异 | 处理与待确认 |
| --- | --- | --- |
| 职责与目录 | 团队分工 V1.1 PDF 的 A 使用 document/retrieval、D 使用 learning；PLATFORM-001 和已有接入说明用 knowledge_engine 与 learning_analytics | 保持 PDF 的人员职责，工程目录采用当前公共规范。个人技术负责人 V2.0 在工作树与本地 Git 引用中未找到，需补可授权查阅的副本 |
| 异步与存储 | 早期任务卡建议 asyncio + SSE、Celery/Redis 按需、MySQL 先存图；V1.1 PDF 也建议 Celery + Redis 分阶段。PLATFORM-001 冻结 Python 方向为 Taskiq/RabbitMQ、PostgreSQL/Milvus/Neo4j/MinIO | 早期技术建议留作背景。新方向仍待首次实现和验收，当前 Task/SSE 仅有数据类型 |
| 调用拓扑 | 团队分工 PDF 和系统架构给出前端经 Java；工程架构图额外画了前端直连 Python | 文档注明图中直连未批准，走两端确认。部署网关、浏览器直连及 SSE 转发方式待团队核实 |
| HTTP 路径和响应 | 交接原稿五条无前缀 POST 期望顶层业务字段；历史任务草案建议 /ai/；API_DESIGN 候选用 /api/v1/knowledge/search 等；Service 设计提出 /api/v1/internal/ 与公共 Envelope | 已实现系统 GET、测试装配的新平台 Envelope、五路离线 DTO 各有独立范围。外部 URL、响应、缺省/null、超时和失败降级由 Java 消费者验证。8000/8001 是示例 |
| 图谱权威与组卷验收 | 五路仅摘要 Java 提供的节点、仅返回候选题 ID；Python 目标设计还含关系抽取和组卷草稿，原需求还有教师发卷 | 保留需求和目标能力。正式知识点/关系 ID、写入归属和教师组卷接口待双方确认；客观题规则判分及正式成绩边界沿团队分工 |
| 决策编号 | 单独 ADR-001 是对接提案；公共规范也把独立部署列为 001 | 文件改名避免歧义，引用时指明 PLATFORM-001 决策表或五路集成提案。评审原始记录若需逐项核验，补来源 |
| AGENTS.md | 根与 Python 重复开工核对；Python 同时有 `uv run pytest` 与 `uv run --locked pytest -q`；详细开发规范重复 Git 和 Codex 准入 | 公共规则集中于根文件，Python 测试锁定命令集中在服务文件。服务规范仅保留专项解释，根目录启动时显式读取目标路径指令 |

## 整理方案

1. 建立根文档索引，按系统架构、契约、工程、团队、决策、需求和归档分类。保留根与 Python 服务的 README 和 AGENTS.md。
2. 移动已跟踪 Markdown，调整相对链接。原始需求、评审稿、团队 PDF 与测试读取的 JSON fixture 继续放在原位置。
3. 分离现行系统 API 与双向通信候选。将现行成员矩阵提取到团队页。归档已明确为历史的任务草案和被整合的项目概况，保留原正文。
4. 对技术权威性未明的内容标注候选或待确认。所有本地私人文件和未跟踪指南保持原状。

## 迁移结果

- 28 份原有共享 Markdown 全部可追溯。24 份迁入根目录 `docs/`，其中 2 份归档。根 README、两个 AGENTS.md 与 Python README 保留原位。
- 新增 [文档索引](../README.md)、[团队职责](../team/responsibilities.md)、[双向接口提案](../contracts/java-python-bidirectional-proposal.md)与本盘点记录。共享 Markdown 增至 32 份。
- 系统架构吸收项目背景与技术选型依据，历史快照保留。成员目录和公共文件维护权集中在团队职责页。系统 HTTP、离线 DTO 和候选业务通信按各自适用范围查阅。
- 原始需求、团队 PDF、架构评审原件和测试读取的 fixture 原位保留。本地未跟踪指南及忽略目录原样保留。
- 本轮执行 `uv run --locked pytest -q`，84 项通过，含真实 Uvicorn 进程、系统接口和 OpenAPI 检查。文档迁移与历史范围不改变这些工程验收结果。

## 需团队核实

1. 提供受控需求版本与个人职责 V2.0 原件的授权路径。若交接说明的 `(2).md` 版本与仓库快照有差异，请提供适用版本。
2. Java 与 Python 用当前调用代码和脱敏样例确认五路真实地址、字段大小写、缺省/null、错误响应、超时降级和委托凭据。前端与后端三方确认网关、浏览器访问与 SSE 转发。
3. 确认图谱正式节点与边的 ID、写入与审核归属，以及教师组卷和学生练习组卷的服务边界。
4. 如需核对 PLATFORM-001 各条的审批记录，补原决议或受控来源，引用时使用相应决议名称和编号。
