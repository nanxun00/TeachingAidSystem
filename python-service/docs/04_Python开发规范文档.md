# Python 开发规范文档

> 文档编号：PY-DEV-004 \| 版本：V1.0 \| 状态：团队开发基线

## 1. 开发目标与原则

本规范用于确保四位成员在同一 Python
模块化单体中并行开发，并通过稳定契约集成。

1.  先遵循架构和契约，再实现业务。
2.  业务逻辑与 Agent 编排分离。
3.  确定性规则优先于 LLM。
4.  AI 输出必须可追溯、可评测、可审核。
5.  公共基础设施统一维护，模块内部实现由模块负责人负责。
6.  每个功能必须有可运行测试；不能以"代码生成完成"作为交付。
7.  原始需求与扩展功能分开管理，避免无边界增加工作量。

## 2. Python 版本、依赖与环境

-   当前工程使用 Python 3.12（`>=3.12,<3.13`）、uv 和已跟踪的 `uv.lock`。在服务目录执行 `uv sync --locked`。新增中间件的版本兼容性随接入批次验证。
-   生产依赖必须锁定版本；禁止生产环境无约束安装 `latest`。
-   开发、测试、生产配置分离。
-   本地推荐 Docker Compose 启动 PostgreSQL、RabbitMQ、Milvus、Neo4j
    等依赖；MinIO 开发实例/团队实例由技术负责人指定。
-   `.env`、API Key、JWT 私钥、数据库密码和 MinIO 凭据不得提交 Git。

## 3. 代码风格与类型规范

### 3.1 工具

  工具             用途
  ---------------- --------------------------------------
  Ruff             Lint 与 Format
  Mypy             静态类型检查
  Pytest           单元/集成/契约测试
  HTTPX            HTTP Client 测试与 Mock
  GitHub Actions   CI
  Pre-commit       可选提交前检查，由技术负责人统一配置

### 3.2 命名

-   模块/包/函数/变量：`snake_case`。
-   类：`PascalCase`。
-   常量：`UPPER_SNAKE_CASE`。
-   Pydantic Schema 使用明确后缀 `Request/Response/Command/Result`。
-   ORM Model 表示数据库实体，禁止与 API Schema 混用。
-   公共 Service 方法使用动词表达行为，如
    `search`、`submit_ingestion`、`generate_draft`。

### 3.3 类型与文档

-   公共函数、Service 方法和 Tool 必须有参数/返回类型。
-   公共接口使用 Pydantic Schema，不用裸 `dict` 作为长期契约；受控
    metadata 扩展除外。
-   关键类、算法、复杂流程写 Docstring，说明输入、输出、异常和副作用。
-   复杂算法说明时间/空间复杂度、约束和边界。
-   禁止用 `Any` 隐藏核心类型问题；确需使用时说明原因。

## 4. 目录和文件所有权

### 4.1 公共区域：技术负责人维护

-   `app/core/`
-   `app/contracts/`
-   `app/api/` 公共路由装配、Middleware、依赖
-   `app/integrations/` 公共客户端和连接生命周期
-   `app/platform/` Agent Runtime、Model Gateway、Task
    Runtime、Memory、Tool Registry、Skill Loader
-   `app/persistence/` 公共数据库连接和迁移基础
-   `tests/contract/` 公共契约测试
-   `AGENTS.md`、`pyproject.toml`、Docker Compose、CI 配置

成员未经 PR
审核不得直接修改公共契约、认证、数据库连接、日志、模型网关和任务基础设施。

### 4.2 业务模块区域

  ------------------------------------------------------------------------------------------------
  路径                                负责人                  允许修改范围
  ----------------------------------- ----------------------- ------------------------------------
  `app/modules/knowledge_engine/`     A                       Document/Retrieval 算法、模块内
                                                              Schema、Service、测试

  `app/modules/knowledge_graph/`      B                       抽取、对齐、图查询、Neo4j
                                                              Repository、测试

  `app/modules/question_ai/`          C                       生成、知识点匹配、查重、质量评估

  `app/modules/grading_ai/`           C                       Rubric、评分建议、评语、一致性检查

  `app/modules/paper_generation/`     D                       约束建模、候选筛选、求解器、诊断

  `app/modules/learning_analytics/`   D                       掌握度、诊断、先修归因、推荐
  ------------------------------------------------------------------------------------------------

模块负责人可维护本模块内部 Schema、Repository 和 Workflow；跨模块 Schema
由技术负责人审核。不得修改其他模块私有实现。

## 5. 模块开发边界

1.  只能通过对方公开 Service/Contract 调用。
2.  不得直接导入其他模块的 ORM Model、Repository 或私有文件。
3.  不得跨模块读写数据库。
4.  不得形成循环依赖。
5.  模块对外提供稳定 Service Facade，内部算法可重构。
6.  模块内部 Workflow 由模块负责人维护；跨模块 Workflow
    由技术负责人/Agent Runtime 负责。
7.  API Router 不写复杂业务逻辑；Worker 复用同一
    Service，不复制业务代码。
8.  不为"使用 Agent"而把确定性算法改写成 LLM 调用。

## 6. 异步、数据库和事务规范

-   FastAPI、SQLAlchemy async、HTTPX、Taskiq Worker 的异步边界要清楚。
-   不得在 `async def` 中直接执行长时间阻塞
    I/O；必要时使用异步客户端或线程池。
-   每个请求/任务创建自己的数据库 Session；禁止跨请求/任务共享 Session。
-   事务范围尽量短；不得持有事务等待 LLM、ASR、大文件下载或长 HTTP。
-   ORM Model 与 Pydantic Schema 分离。
-   表结构修改通过 Alembic migration；迁移可审查，并提供回滚或补偿策略。
-   不允许模块私自创建连接池；使用公共数据库生命周期。
-   Task 创建与 Outbox 事件在同一事务；Worker 消费必须幂等。
-   外部请求设置连接/读取超时；具体值由技术负责人配置。
-   重试仅用于可重试错误，必须有限次数并采用退避策略。

## 7. API、Schema 与异常规范

新平台操作显式使用 `app/api/responses.py` 的 `platform_router()` 并声明成功 `response_model=Envelope[结果类型]`。Route 处理 Service 异常、框架参数错误及未预期异常，公开消息取固定摘要。既有系统 GET、未匹配路径和五路 DTO 各沿用已有契约。生产依赖装配禁止导入测试 Fake，公开请求模型不得接收 VerifiedUserContext 充当授权凭据。第一批的接口测试仅在独立应用实例注册测试路由。

-   API 统一 `/api/v1/`。
-   JSON 字段 camelCase，Python 内部 snake_case。
-   时间使用 ISO 8601 UTC。
-   使用公共 Envelope、错误码、分页、Task 和 SSE Schema。
-   Pydantic 校验请求参数；Service 再执行业务规则校验。
-   公共 Schema 变更必须更新数据契约、OpenAPI、契约测试和版本说明。
-   禁止吞掉异常后返回伪成功。
-   异常区分验证、权限、资源不存在、冲突、依赖不可用、模型不可用、约束不可满足和内部错误。
-   客户端只返回安全错误摘要；内部日志保留 trace/request/task ID。

## 8. 日志、Trace 和监控

关键日志尽量包含：
`timestamp`、`level`、`service`、`module`、`request_id`、`trace_id`、`task_id`、受控/脱敏
`user_id`、`event`、`duration_ms`、`error_code`。

要求： 1. 使用结构化日志，禁止用 print 代替生产日志。 2.
不记录密码、JWT、API Key、完整个人敏感信息。 3.
默认不记录完整学生答案和完整 Prompt/Completion。 4. 使用 OpenTelemetry
传播 Trace Context。 5. Prometheus 指标避免 userId/resourceId
等高基数标签。 6. LangSmith 按环境策略启用；生产数据脱敏并评估合规。 7.
任务重试、工具调用、模型调用和 RAG 检索应可由 trace/task ID 关联。

## 9. 安全规范

-   Java 是用户身份中心；Python 只验证 JWT，不签发用户 Token。
-   验证签名、issuer、audience、exp 等；算法/JWKS 由 Java 确认。
-   用户身份从验证后的 Claims 构造，不信任请求 Body 自报身份。
-   Java/Python 服务身份与用户身份分离。
-   RBAC 之外检查课程、班级、学生、资源、考试等资源级权限。
-   Tool 执行前后检查权限和资源范围；有副作用的 Tool
    标记风险等级并要求必要的人工确认。
-   Skill 文档只提供操作规范，不是授权边界。
-   防范 Prompt Injection、检索内容中的恶意指令和越权 Tool 调用。
-   MinIO 使用最小权限、隔离前缀和短时预签名 URL。
-   学生作答/学情数据按敏感个人信息处理；查询、导出和重要修改留审计。
-   Agent 不得直接执行任意 SQL；智能问数须经只读受控查询层，首版是否实现
    TBD。

## 10. 模型调用规范

-   业务模块不得直接依赖具体供应商 SDK；统一通过 Model Gateway。
-   Provider Adapter 处理供应商差异；业务层只使用统一能力接口。
-   按任务类型配置模型 Profile；能力不兼容时不得盲目降级。
-   结构化输出必须进行 Schema 校验和业务校验。
-   Tool Calling 校验工具名、参数和用户权限。
-   记录
    Provider、Model、Capability、Token、Latency、Status、Cost（可用时）和
    Trace ID。
-   API Key 通过安全配置注入，禁止硬编码。
-   Embedding
    模型/版本/维度绑定向量集合元数据；切换模型需评估重建索引，不得混用不同模型向量。
-   Prompt 版本可追踪；Prompt 变更需回归评测。

## 11. Knowledge Engine 专项规范（A）

### 11.1 分块设计

每个 Chunk 至少保留： - 原始
`resourceId`、`resourceVersion`、`documentId`。 -
`chunkId`、`chunkIndex`、`parentChunkId`（如适用）。 -
`sectionPath`、页码/幻灯片/视频时间戳等 SourceLocator。 -
`contentHash`、`chunkerName`、`chunkerVersion`。 -
解析器版本及必要的版面/多模态引用。

切分应保留标题层级和语义边界，不能只按固定字符数切割。不同策略用评测集比较。Chunk
长度、Overlap、父子块策略、语义阈值由 A
实验提出，技术负责人审核后配置化；本文档不擅自规定数值。

### 11.2 溯源与检索

-   RetrievalEvidence 必须回溯原始资源、版本和精确位置。
-   保留 dense/sparse/rerank 分数、排序和索引版本（可用时）。
-   RRF、Rerank 策略应有可复现配置。
-   无证据时明确返回证据不足，不伪造引用。
-   文档更新/删除需定义索引失效和重建流程。

## 12. Knowledge Graph 专项规范（B）

-   每个知识点/关系保留来源 Chunk、抽取模型/Prompt
    版本、置信度和图谱版本。
-   低置信度候选进入待确认队列。
-   关系类型使用统一枚举，方向语义明确。
-   合并、拆分、删除和人工校准保留版本/审计信息。
-   图谱发布状态由业务审核流程控制；Python 不自行替教师确认。
-   图谱查询结果尽量返回路径及证据，供 GraphRAG/学情诊断使用。

## 13. Question AI 与 Grading AI 专项规范（C）

### 13.1 智能出题

-   生成题目绑定课程和至少一个知识点。
-   输出结构化题干、选项、标准答案、解析、分值、难度和来源证据。
-   先做题型/字段/答案结构确定性校验，再做 LLM 质量评估。
-   查重默认阈值 0.85（原始需求），必须可配置并返回疑似源题。
-   证据不足或答案无法验证时标记人工复核，不得直接入正式题库。
-   题目版本、Prompt、模型和检索证据可追踪。

### 13.2 主观题评阅

-   评分依据来自教师 Rubric/参考答案和分值权重。
-   返回建议分、评分点达成情况、评语、置信度和复核原因。
-   低置信度或重复评阅分差过大时提示教师复核。
-   不得把 LLM 建议分写为正式成绩。
-   客观题不得交给 LLM 判分。

## 14. Paper Generation 与 Learning Analytics 专项规范（D）

### 14.1 组卷算法

-   输入约束结构化：总分、题量、题型配比、知识点覆盖、难度分布、重复率。
-   硬约束与软约束分开；硬约束不可满足时返回诊断，不能静默放宽。
-   生成后复核总分、题型、知识点覆盖、难度和重复率。
-   保存候选集版本、算法版本、随机种子（如适用），支持复现。
-   原始需求性能目标：500 题候选规模单套组卷 ≤10 秒。
-   首版优先确定性约束求解；OR-Tools 是候选技术，需 PoC 后确认。

### 14.2 学情分析

-   作答数据由 Java 提供；Python 不直接修改作答记录。
-   掌握度结合正确率、难度权重、趋势变化；公式由教研确认。
-   先修归因给出关联知识点和依据，避免将相关性表述为确定因果。
-   样本不足时显式标记，不输出过度确定结论。
-   推荐资源带资源版本和页码/视频时间戳；推荐练习引用正式题目 ID。
-   规则引擎保证数值一致，LLM 仅负责解释和表达。

## 15. Agent、Tools、Skills 与长任务规范

### 15.1 Tool

每个 Tool 定义名称、描述、输入/输出
Schema、所需权限、资源范围、副作用等级、超时、幂等策略、错误定义和审计要求。禁止直接访问任意数据库或任意文件路径。

### 15.2 Skill

每个 Skill 使用独立目录和
`SKILL.md`，说明适用场景、输入输出、执行步骤、可调用
Tools、权限/人工审核约束、失败处理和参考资料。

支持渐进式披露；Skill 文本不具备代码级授权能力。

### 15.3 长 Agent 纠偏

统一采用 Plan → Execute → Verify → Reflect → Correct → Checkpoint： -
设置最大步骤数、模型调用数、超时和成本预算。 - 关键步骤验证
Schema、业务约束和证据。 - 重试前判断错误是否可重试。 -
避免重复副作用；写操作使用幂等键。 -
达到预算或多次失败后停止并返回可解释错误。 - 人工审核期间状态为
`WAITING_APPROVAL`。 - 恢复时重新校验身份、资源权限和数据版本。

## 16. 测试规范

  --------------------------------------------------------------------------------------------
  类型                    目标                    示例
  ----------------------- ----------------------- --------------------------------------------
  Unit                    单函数/算法             Chunker、RRF、组卷约束

  Contract                Schema/API 一致性       DocumentChunk、TaskEvent、OpenAPI

  Integration             外部组件协作            PostgreSQL、Milvus、Neo4j、RabbitMQ、MinIO

  Workflow                多节点工作流            出题、组卷、长任务恢复

  Evaluation              AI 质量                 RAG、出题质量、评分一致性

  E2E                     业务链路                上传→解析→检索/图谱→出题草稿
  --------------------------------------------------------------------------------------------

最低要求： - 新 Service 有正常路径和异常路径测试。 - 公共 Schema
有合法/非法数据测试。 - 数据库迁移在空库和已有库测试。 - Worker
测试重复投递、失败重试和幂等。 - Tool 测试权限拒绝和参数越权。 - RAG
有固定问题集和来源核对。 - 组卷覆盖可行、不可行、边界和重复率场景。 -
Grading AI 与人工标注样本比较；模型建议不能替代人工金标准。 -
评测集学生数据需脱敏或使用合成数据。

CI Gate： 1. Ruff format/check。 2. Mypy（按项目配置）。 3. Pytest
unit/contract。 4. 关键集成测试（CI 环境可用时）。 5. Schema/OpenAPI
差异检查。 6. 依赖和密钥扫描（工具 TBD）。

## 17. Git 分支、提交与 PR

### 17.1 分支策略

-   `main`：稳定版本。
-   `develop`：集成分支。
-   `feature/python-document-rag`：A。
-   `feature/python-knowledge-graph`：B。
-   `feature/python-question-ai`：C。
-   `feature/python-paper-learning`：D。
-   `feature/python-agent-runtime`：技术负责人。

### 17.2 提交规范

建议采用 Conventional Commits： - `feat(module): add ...` -
`fix(module): correct ...` - `test(module): add ...` -
`docs(module): update ...` - `refactor(module): ...` - `chore: ...`

### 17.3 PR 规则

PR 必须说明需求/Issue、目的、修改文件、模块归属、测试命令和结果、公共
Schema/API
变化、迁移/配置变化、安全/性能/日志影响。不得附带敏感数据。公共契约和集成边界由技术负责人审核；不直接向
`main` 推送。

## 18. Codex 协作规范（AGENTS.md 基线）

所有 Codex/开发 Agent 开始任务前必须： 1. 阅读根目录 `AGENTS.md`
和四份公共规范。 2. 检查当前分支、工作区状态和现有实现。 3.
确认授权修改目录。 4. 先列计划和文件清单，再执行。 5. 不擅自修改公共
Schema、目录边界、依赖版本和 ADR。 6. 不猜测未确认的 Java API。 7.
不伪造测试通过；无法运行测试时说明原因。 8. 修改后运行相关测试、Ruff
和类型检查。 9. 汇报变更、测试结果、风险、TBD 和未完成项。 10.
不提交密钥、个人数据或真实学生答案。

Codex 任务提示词模板：

``` text
你正在开发教学辅助系统 Python 服务。开始前阅读：
- AGENTS.md
- docs/01_Python工程架构文档.md
- docs/02_Python数据契约文档.md
- docs/03_Python_Service接口文档.md
- docs/04_Python开发规范文档.md

本次只负责：<模块/功能>
允许修改目录：<明确列出>
禁止修改：其他模块私有目录、公共契约（未经负责人批准）、认证/数据库/任务公共设施。

执行要求：
1. 检查当前分支、工作区和现有实现。
2. 给出实现计划与文件清单。
3. 按契约实现，不猜测未确认的 Java API。
4. 编写正常、边界、异常和权限测试。
5. 运行 Ruff、Mypy、Pytest；无法运行时说明原因。
6. 不伪造测试结果，不提交密钥/敏感数据。
7. 汇报修改、测试结果、风险和待负责人决策事项。
```

## 19. 模块交付与验收清单

-   [ ] 模块职责和目录符合架构文档。
-   [ ] 对外 Service 与数据契约一致。
-   [ ] 不直接访问其他模块内部 Repository/ORM。
-   [ ] 不存在循环依赖。
-   [ ] 正常、边界、异常测试通过。
-   [ ] 权限校验和数据脱敏符合要求。
-   [ ] 日志包含必要 request/trace/task 标识。
-   [ ] 外部调用有超时、错误分类和重试策略。
-   [ ] AI 结果可追溯并有评测数据。
-   [ ] 文档、配置和迁移同步更新。
-   [ ] PR 审核通过。

## 20. 需求指标与边界

原始需求系统级目标： - ≥2000 人同时在线作答不降级。 - 100
题客观题交卷后判分出分 ≤3 秒。 - 百万级题量常规检索 ≤2 秒。 - 500
题候选规模单套组卷 ≤10 秒。 - 客观题准确率 100%。

这些由系统级性能/验收测试验证。客观题判分由 Java
确定性规则引擎实现，不是 Python AI 模块交付指标。

## 21. 待确认事项

新增依赖的版本兼容性、Ruff/Mypy 具体规则、GitHub Actions
Runner/Secrets、PR 审核人数、生产日志/Trace
保留与脱敏策略、测试环境资源规格、组卷/学情算法教研参数和金标准数据集，均在工程实施前由对应责任人确认。

未确认的参数不得写死在业务逻辑中。
