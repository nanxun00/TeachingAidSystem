# Python 工程架构文档

> 文档编号：PY-ARCH-001 ｜ 版本：V1.0 ｜ 状态：PLATFORM-001 架构基线 ｜ 整理：2026-12-02

基线适用于 Python 侧工程设计。当前实现和双端共同确认的契约分别见[运行现状](python-runtime.md)与[契约索引](../README.md#contracts)。

## 1. 目的、依据与标记

本文档统一 Python
工程的目录结构、模块职责、依赖关系、运行方式和开发边界，供 Python
技术负责人、成员 A/B/C/D、Java/前端协作方及 Codex 使用。

**依据资料：**《教学辅助系统需求文档》《明确分工讨论》《完善Python架构分工》《团队分工模式》《Agent
Skills 设计想法》及当前对话确认的 ADR-001～ADR-022。

标记约定： - `[需求]`：原始需求文档明确提出。 - `[已确认]`：团队已确认的
ADR 决策。 - `[建议]`：工程实现建议，不自动成为业务规则。 -
`[TBD]`：需要 Java、前端、教研或团队进一步确认。

## 2. 系统定位与总体架构

### 2.1 系统定位

系统覆盖"内容接入---知识图谱---智能题库---智能组卷---在线测评---自动阅卷---学情分析---个性化指导"链路。

Python 是 **AI 智能服务与算法中心**，负责文档解析、RAG、知识图谱、AI
出题、主观题评阅建议、智能组卷、学情分析、模型接入和 Agent 编排。

Python 不替代 Java
的权威业务管理，也不承担在线考试客观题的实时核心判分。

### 2.2 系统边界

下图保留 PLATFORM-001 的原始示意。当前[系统拓扑](system.md)和[团队分工 V1.1](../team/responsibilities.md)均以 Web 经 Java 访问为设计入口。图中 Web 直连 Python 的边仅供架构讨论，实际公网上游、鉴权和 SSE 转发方式待 Java、前端与 Python 共同确认。存储、消息和 Worker 表示目标部署。

``` mermaid
flowchart TB
  U[教师 / 学生 / 管理员] --> FE[Vue 前端]
  FE --> JAVA[Java 业务服务]
  FE --> API[Python FastAPI]
  JAVA <-->|REST / JSON| API
  API --> PG[(Python PostgreSQL)]
  API --> MQ[(RabbitMQ)]
  MQ --> W[Taskiq Worker]
  W --> LG[LangGraph Workflow]
  LG --> MOD[六大业务模块]
  MOD --> MIL[(Milvus)]
  MOD --> NEO[(Neo4j)]
  JAVA --> OBJ[(共享 MinIO)]
  API --> OBJ
```

-   Java 与 Python 独立部署。\[已确认\]
-   Java
    管理用户、角色、课程、班级、资源元数据、正式题库、正式试卷、考试、作答记录、正式成绩和正式学情档案。\[已确认\]
-   Python 管理 AI
    任务、解析产物、Chunks、向量索引、知识图谱技术数据、AI 草稿、Agent
    会话状态和模型调用记录。\[已确认\]
-   双方通过 HTTP REST + JSON
    交换数据，不跨服务直接访问对方数据库。\[已确认\]
-   双方共用 MinIO，但 Bucket/前缀、凭据和权限隔离。\[已确认；具体命名
    TBD\]

### 2.3 五层逻辑架构

1.  **API 接入层：** FastAPI Router、Middleware、JWT
    验证、参数校验、统一响应、SSE。
2.  **AI 公共平台层：** Main Agent、Skills Loader、Tool
    Registry、LangGraph Workflow、Memory、Task Runtime、Model
    Gateway、Evaluation。
3.  **业务能力层：** 六大业务模块，由成员 A/B/C/D 负责。
4.  **公共基础设施层：**
    Config、Logging、Exceptions、DI、Security、PostgreSQL、连接生命周期。
5.  **外部集成层：** Java Client、MinIO、Milvus、Neo4j、RabbitMQ、LLM
    Provider Adapter。

以上是逻辑分层，不意味着每层独立部署。Python 初期采用模块化单体；API
Server 与 Worker 是同一代码库中的不同运行进程。

## 3. 六大业务模块与职责

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------
  模块              负责人            职责                                                                   主要输出
  ----------------- ----------------- ---------------------------------------------------------------------- ------------------------------------------------------------
  Knowledge Engine  A                 文档解析、清洗、结构化、分块、Embedding、混合检索、RRF、Rerank、溯源   ParsedDocument、DocumentChunkSet、DocumentChunk、RetrievalEvidence

  Knowledge Graph   B                 知识点/实体/关系抽取、对齐、图谱存储查询、版本维护                     KnowledgePoint、KnowledgeRelation、GraphEvidence

  Question AI       C                 AI 出题、知识点匹配、语义查重、质量评估                                QuestionDraft、DuplicateCheckResult、QuestionQualityReport

  Grading AI        C                 主观题评分建议、评分点达成分析、评语、一致性检查                       GradingSuggestion

  Paper Generation  D                 约束建模、候选题选择、组卷优化、可行性诊断                             PaperDraft、ConstraintDiagnostic

  Learning          D                 掌握度计算、薄弱点诊断、先修归因、学习路径和资源/练习推荐              LearningAnalysis、LearningPlan
  Analytics                                                                                                  
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

### 3.1 Knowledge Engine 内部边界

Knowledge Engine 对外作为一个业务模块，内部拆成两个独立子模块，由成员 A
统一负责：

-   `document`：PDF/Word/PPT/TXT
    等解析，文本清洗，标题层级/页码/幻灯片/视频时间戳提取，文档切分和
    Chunk 管理。
-   `retrieval`：Embedding、稠密检索、关键词检索、混合检索、RRF、Rerank、证据引用与溯源。

`document` 不负责检索算法；`retrieval` 不负责原始文档解析。两者通过
`DocumentChunkSet` 和 `DocumentChunk` 关联。一个文档可保留多个配置版本，
但检索默认只使用当前 `ACTIVE` Set；清洗报告和原始解析产物独立保留。
正式持久化使用 SQLAlchemy async + PostgreSQL，tenant 贯穿仓储复合键；
Chunk Set 的配置唯一性和单 Active 由数据库约束保证。

### 3.2 Knowledge Graph（B）

消费标准化
DocumentChunk；抽取知识点、实体、关系；支持先修/后继、包含/从属、相关、并列等关系；执行对齐、去重、合并候选和置信度评估；使用
Neo4j 存储与查询；保留来源 Chunk、图谱版本和待确认状态。

知识点 ID 生成/维护策略需与 Java 确认后冻结
`[TBD]`。教师身份、课程权限和审核流程由 Java 负责，Python
负责图谱技术数据和服务。

### 3.3 Question AI（C）

基于课程知识证据生成结构化试题草稿、答案和解析；完成题型校验、知识点匹配、难度/质量评估和语义查重。原始需求默认疑似重复阈值为
`similarity >= 0.85`，且应可配置。

正式题库、题目状态、审核和发布由 Java 管理。Python 不直接发布正式试题。

### 3.4 Grading AI（C）

只对简答、论述等主观题生成评分建议、评分点达成情况和评语；评阅差异或低置信度时提示人工复核。

**红线：客观题由 Java 确定性规则引擎判分，准确率目标 100%；不得用 LLM
做概率性判分。** 主观题建议分不等于正式分，教师终审和成绩保存由 Java
管理。

### 3.5 Paper Generation（D）

接收总分、题量、题型配比、知识点覆盖、难度分布、近期试卷重复率等约束和候选题；生成一套或多套
PaperDraft；返回硬约束是否满足、冲突、题量缺口和放宽建议。

首版优先确定性约束求解；OR-Tools 是候选方案，需 PoC
后确认。硬约束不可满足时必须返回诊断，不得静默放宽。原始需求目标：500
道候选题规模下单套试卷生成 ≤10 秒。

正式试卷、模板、发布和考试管理由 Java 负责。

### 3.6 Learning Analytics（D）

从 Java
获取授权范围内的作答数据；计算正确率、难度加权指标、趋势和知识点掌握度；结合知识图谱先修关系分析连带失分；生成个人/班级诊断、资源推荐、专项练习建议和学习计划。

采用"规则计算 + LLM 文案表达"：规则保证数值一致，LLM
负责表达。掌握度公式、难度权重和阈值由教研确认 `[TBD]`。正式学情档案由
Java 管理。

## 4. 模块依赖和调用规则

``` mermaid
flowchart TD
  J[Java 课程/资源/业务数据] --> D[Document]
  D --> R[Retrieval]
  D --> K[Knowledge Graph]
  R --> Q[Question AI]
  K --> Q
  Q --> J2[Java 审核/正式题库]
  J2 --> P[Paper Generation]
  J3[Java 作答/成绩 API] --> L[Learning Analytics]
  K --> L
  R --> L
  A[Main Agent / Workflow] --> R
  A --> K
  A --> Q
  A --> G[Grading AI]
  A --> P
  A --> L
```

规则： 1. 模块之间只能通过对方公开 Service/Contract 调用。 2.
禁止直接导入其他模块的 Repository、ORM Model 或私有实现。 3.
禁止跨模块直接读写数据库。 4. 禁止循环依赖。 5. 简单确定性调用公开
Service；长耗时任务交给 Task Runtime；复杂固定流程使用 LangGraph
Workflow；需要动态决策时由 Main Agent 调用 Tool。 6. Agent
是业务能力的消费者和协调者，不承载底层业务算法。 7. 页面和 Agent
必须调用同一套业务 Service，不得维护两套组卷、检索、出题逻辑。

允许的依赖：`question_ai -> knowledge_engine/knowledge_graph public service`；`learning_analytics -> knowledge_graph/knowledge_engine public service`；`agents/tools/workflows -> 各模块公开 Service`。

禁止反向依赖，例如 Knowledge Graph 依赖 Question AI。

## 5. 推荐工程目录

``` text
python-service/
├── app/
│   ├── main.py
│   ├── api/v1/                 # routers、health、dependencies
│   ├── core/                   # config、logging、security、exceptions、DI
│   ├── contracts/              # 跨模块公共 Schema
│   ├── integrations/           # java_client、minio、milvus、neo4j、rabbitmq、llm
│   ├── modules/
│   │   ├── knowledge_engine/
│   │   │   ├── document/
│   │   │   └── retrieval/
│   │   ├── knowledge_graph/
│   │   ├── question_ai/
│   │   ├── grading_ai/
│   │   ├── paper_generation/
│   │   └── learning_analytics/
│   ├── platform/
│   │   ├── model_gateway/
│   │   ├── agents/
│   │   ├── skills/
│   │   ├── tools/
│   │   ├── workflows/
│   │   ├── memory/
│   │   ├── tasks/
│   │   └── evaluation/
│   ├── persistence/
│   └── workers/
├── migrations/
├── tests/{unit,contract,integration,evaluation}/
├── docs/
├── scripts/
├── .env.example
├── AGENTS.md
├── Dockerfile
├── compose.yaml
├── pyproject.toml
└── README.md
```

目录是 V1 建议，不要求一次性创建所有空目录。

## 6. 运行架构：同步、SSE、异步任务

  ----------------------------------------------------------------------------------------
  模式                    场景                                     机制
  ----------------------- ---------------------------------------- -----------------------
  同步 REST               健康检查、轻量查询、简单校验             JSON

  SSE                     AI 对话增量文本、短流程进度              持续事件流

  异步任务                文档解析、批量                           202 +
                          Embedding、图谱构建、批量出题/阅卷、长   taskId，随后查询/SSE
                          Agent                                    
  ----------------------------------------------------------------------------------------

组件职责： - API Server：认证、校验、任务创建、状态查询、SSE。 -
Taskiq：Python 任务调度。 - RabbitMQ：消息代理与任务分发。 -
Worker：执行耗时任务和 LangGraph Workflow。 -
PostgreSQL：任务权威状态、事件/outbox 元数据。 - LangGraph
Checkpointer：保存 Graph 执行状态，与 AI Task 表职责分离。

可靠性规则： - 按至少一次投递设计，Worker 必须幂等。 - 任务创建与 Outbox
记录在同一 PostgreSQL 事务提交，再由 Dispatcher 投递。 -
重试有上限和退避；具体次数/间隔 TBD。 - 不可重试消息进入死信处理流程。 -
Worker 重启后依据任务记录与 Checkpoint 恢复；重新投递消息不等于恢复
Graph 状态。 - 不得持有数据库事务等待 LLM/ASR/长 HTTP。 - taskId
引用业务数据，不把完整业务对象塞进队列消息。

建议状态：`PENDING -> QUEUED -> RUNNING -> SUCCEEDED/FAILED/CANCELLED`；运行中可转
`WAITING_APPROVAL`。Document 当前用 `QUEUED + attempt` 表达可重试失败，退避间隔和死信策略 TBD。

## 7. Agent / Skills / Tools / Workflow

首版采用一个统一 Main Agent + 多 Skills + Tools + LangGraph Workflows。

-   Main Agent：理解意图、选择能力、协调执行。
-   Skill：描述任务适用条件、输入输出、步骤、约束和参考资源。
-   Tool：执行具体且可校验的操作。
-   Workflow：控制多步骤状态、路由、重试、人工审核和恢复。
-   Memory：按用户、会话和授权范围隔离。
-   Model Gateway：统一提供模型能力。

Skill 目录示例：

``` text
skills/
└── performance-analysis/
    ├── SKILL.md
    ├── references/
    └── assets/
```

采用渐进式披露：先读取 Skill 名称/描述，命中后再加载完整说明。Skill
文件不是安全边界，不得执行未经审核的任意脚本或动态代码。

每个 Tool 必须声明名称、用途、输入/输出
Schema、权限、资源范围、副作用等级、超时、幂等策略和错误类型。

长 Agent 纠偏建议：Plan → Execute → Verify → Reflect → Correct →
Checkpoint。设置最大步骤数、模型调用数、超时和成本预算；关键步骤验证
Schema、业务约束和证据；达到预算或多次失败后停止；高风险动作等待人工确认。不得向用户暴露模型隐藏推理，只展示必要进度、依据和结论。

Memory 分为 Conversation Memory、Agent Memory、Learning
Profile。正式学情数据由 Java 管理，Agent Memory 不得替代正式档案。

## 8. 数据所有权与基础设施

  数据                                             权威方
  ------------------------------------------------ --------
  用户、角色、学生、班级、课程、章节、资源元数据   Java
  正式试题、试卷、考试、作答记录、正式成绩         Java
  正式学情档案、正式审核记录                       Java
  解析产物、DocumentChunk、向量索引                Python
  知识图谱技术数据                                 Python
  AI 任务、Agent 状态/记忆、模型调用记录           Python

  技术                                 用途                                  状态
  ------------------------------------ ------------------------------------- ------------
  PostgreSQL                           Python 结构化数据、任务状态、元数据   已确认
  SQLAlchemy 2.x + asyncpg + Alembic   ORM、异步驱动、迁移                   已确认
  Milvus                               向量检索                              已确认
  Neo4j                                知识图谱                              已确认
  MinIO                                原始文件和 AI 产物，共享且权限隔离    已确认
  Taskiq + RabbitMQ                    后台任务                              已确认
  Redis                                缓存/协调                             首版不强制
  MongoDB                              非必要文档存储                        首版不引入

## 9. 安全、模型与可观测性

-   Java 是唯一用户身份中心；Python 验证 JWT，不签发用户 Token。
-   Python 从已验证 Claims 构建用户上下文，不信任请求 Body 自报
    userId/role。
-   JWT 签名算法、issuer/audience、JWKS 地址和密钥轮换由 Java 负责人确认
    `[TBD]`。
-   采用 RBAC + 资源级权限；Tool 执行前再次校验。
-   服务间身份与用户身份分离。
-   MinIO 使用最小权限和短时预签名 URL。
-   学生作答/学情数据按敏感个人信息处理，最小必要、授权、脱敏、审计。
-   Model Gateway 统一 Provider Adapter、Model
    Registry、Router、Capability
    Registry、密钥管理、重试/降级、Token/成本统计。
-   平台统一配置模型，预留租户级配置；不实现用户自带 Key。
-   Embedding 模型/版本/维度与向量索引绑定，切换模型需评估重建索引。
-   结构化日志 + OpenTelemetry + Prometheus + Grafana +
    LangSmith；生产追踪数据必须脱敏并评估合规。

## 10. 性能和可靠性目标

以下是原始需求的系统级目标，不代表 Python 单服务已达标：

  指标             需求
  ---------------- ------------------------------
  在线作答并发     ≥2000 人不降级
  客观题判分       100 题规模，交卷后 ≤3 秒
  题库检索         百万级题量常规检索 ≤2 秒
  学生作答首屏     常规网络 ≤3 秒
  单套组卷         500 候选题规模 ≤10 秒
  客观题准确率     100%，由确定性规则引擎完成
  核心服务可用性   ≥99.9%；考试关键链路 ≥99.99%
  作答数据 RPO     ≤1 分钟

## 11. 部署与工程质量

-   首版 Docker Compose，不引入 Kubernetes。
-   API Server 与 Worker 分开运行，共用 Python 代码/镜像。
-   PostgreSQL、RabbitMQ、Milvus、Neo4j、MinIO 数据持久化并制定备份。
-   开发/测试/生产配置隔离；`.env` 不提交 Git。
-   Ruff + Mypy + Pytest + GitHub Actions + PR 审核。
-   精确 Python/依赖版本、镜像版本、端口和资源规格 TBD。

## 12. ADR 决策目录

  ------------------------------------------------------------------------
  ADR                                 决策
  ----------------------------------- ------------------------------------
  001                                 Java/Python 独立部署；Python
                                      模块化单体

  002                                 双方独立管理数据，通过 API 交换

  003                                 共用 MinIO，权限隔离

  004                                 AI 高风险结果需审核，不绕过业务发布

  005                                 六大业务模块 + AI 公共平台

  006                                 Main Agent + Skills + Tools +
                                      LangGraph Workflow

  007                                 Java 统一认证，JWT，Python 验证

  008                                 PostgreSQL + Milvus + Neo4j +
                                      MinIO；Redis 非强制，MongoDB
                                      首版不引入

  009                                 同步 API、SSE、异步任务和独立 Worker

  010                                 Java/Python REST + JSON

  011                                 公开 Service
                                      调用，禁止跨模块直接写库和循环依赖

  012                                 公共基础设施统一维护

  013                                 SQLAlchemy 2.x + asyncpg + Alembic

  014                                 Taskiq + RabbitMQ

  015                                 平台统一模型配置，预留租户级配置

  016                                 Model Gateway + Provider Adapter +
                                      Model Router

  017                                 结构化日志 + OpenTelemetry +
                                      Prometheus + Grafana + LangSmith

  018                                 Pytest + Ragas + Agent/业务评测

  019                                 JWT + RBAC + 资源权限 + 审计 +
                                      数据保护

  020                                 Docker Compose，API/Worker 分开部署

  021                                 Ruff + Mypy + Pytest + GitHub
                                      Actions + PR 审核

  022                                 REST/JSON + OpenAPI + Pydantic +
                                      统一 SSE/Task 契约
  ------------------------------------------------------------------------

## 13. TBD 清单

  -----------------------------------------------------------------------------------
  编号                    内容                                责任方
  ----------------------- ----------------------------------- -----------------------
  TBD-01                  Java 实际框架、数据库、JWT          Java 负责人
                          Claims/JWKS                         

  TBD-02                  Java                                Java + Python
                          课程/资源/题库/考试/作答/草稿接口   

  TBD-03                  全局 ID 格式、知识点 ID 生成/维护权 Java + Python

  TBD-04                  MinIO                               双方
                          Bucket/前缀、服务账号和预签名策略   

  TBD-05                  Milvus/Neo4j                        Python 负责人
                          部署模式、版本和索引/图谱命名       

  TBD-06                  LLM Provider、模型名、Embedding     Python 负责人
                          维度、Reranker                      

  TBD-07                  Taskiq/RabbitMQ                     Python 负责人
                          版本、重试和死信策略                

  TBD-08                  LangGraph Checkpointer              Python 负责人
                          适配器/版本兼容                     

  TBD-09                  租户模型配置和密钥管理              后续阶段

  TBD-10                  生产 Trace 脱敏和 LangSmith 策略    运维/技术负责人

  TBD-11                  Python 版本、依赖精确版本、资源规格 Python 负责人

  TBD-12                  掌握度公式、难度系数和阈值          教研 + D

  TBD-13                  组卷硬/软约束优先级、权重和求解器   教研 + D
  -----------------------------------------------------------------------------------

TBD
不是遗漏，而是刻意保留的跨团队/实现决策。关闭时更新文档、Schema、OpenAPI
和测试，并通过 PR 留痕。

## 14. 架构变更流程

提出变更 → 评估模块/契约/数据/安全/部署影响 → 新增或更新 ADR →
更新文档和 Schema → PR 审核 → 更新版本。

ADR-001～ADR-022 是当前架构基线；冻结不代表所有 TBD 已解决。
