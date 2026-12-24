# Python AI 服务进度

> 状态：历史回执与现行交接 ｜ 更新：2026-12-09 ｜ 对象：Python 开发者和审核者

各回执保留记录时的实现状态、提交基线和文件路径。现行布局见[文档索引](../README.md)。

## 2026-11-30 · TASK-000 现状核查

当前分支提供两个系统 GET。启动包描述的五条业务 POST 在此分支均未注册。五份合成请求均得到 HTTP 404，Java 调用行为待核实。TASK-000 已完成当前仓库与资料核查，TASK-001 待启动。

### 仓库与运行基线

| 项目 | 核查记录 |
| --- | --- |
| Git | 根目录 `/home/ava/workspace/TeachingAidSystem`，分支 `dev/python-request-tracing`，基线与回执时 HEAD 均为 `c71bf7a8d33908ab3fc63e8d8c6e29caf19c7128`。本地跟踪引用同指该提交；相对本地 main 领先 2 个提交。没有切分支、暂存、提交或推送 |
| 工作区起点 | 已跟踪文件无改动。python-service/docs/ 原有五份未跟踪资料：TEAM_TASKS.md、架构设计评审稿 DOCX、分工与技术栈 V1.1 PDF、开发流程与技术攻坚指南 MD、需求文档 DOCX。保留原件 |
| 团队结构 | frontend/、java-backend/ 在工作树中各只有 .gitkeep；other/docs/ 为团队共享文档。当前可见本地及远程跟踪引用的 java-backend/ 均只有占位文件。远程实时分支未知：git ls-remote --heads origin 需认证，GitHub 连接器返回 Repository not found |
| Python | python-service/ 使用 .python-version（3.12）、pyproject.toml、uv.lock 和现有 .venv。实测 Python 3.12.15、uv 0.13.1；环境中 FastAPI 0.165.0、Uvicorn 0.54.0、Pydantic 2.14.4、pydantic-settings 2.16.3；pytest、httpx、AnyIO 用于测试 |
| 配置与入口 | app/main.py 的 create_app 装配 app/api/routes.py；app/core/config.py 的 Settings 从环境变量、服务目录 .env 及默认值读取配置。APP_NAME、APP_ENV、LOG_LEVEL、JAVA_SERVICE_URL 见 .env.example。最后一项默认 http://localhost:8080，是 Python 预留的 Java 地址。README 本地启动命令为 `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log`；8001 仅是启动包示例 |
| 需求 | 已核对本地 2026-11-12 需求原件的 FR-KG/QB/PG/EX/GD/LA 和 NFR-01～04。此任务属于接口对齐与工程基线；各项业务及性能验收另行执行。受控需求版本待确认。启动包所引《AI接口与Python对接说明(2).md》原件未随包提供 |

### 五路逐项对照

Java 一栏的路径与类名均引自[启动包契约草案](../contracts/java-python-five-operations.md)。本分支缺 Controller、EduAiService、HTTP 客户端及配置。Python 证据为 `app/main.py:create_app` 注册的 `app/api/routes.py:router`，仅含 `health` 和 `service_info`。下表每一行都使用[合成样例](../../python-service/docs/fixtures/contracts.json)向应用实际发送过请求。

| Java 入口／调用位置（待源码核对） | Python POST 与实测 | 草案中的请求 → 顶层响应 | 仍需调用方核实 |
| --- | --- | --- | --- |
| POST /edu/ai/analysis · StudentAnalysisController | /analysis · 404 | paperScope、paperIds、testRecords 等 → report.full | 本人范围过滤、ts 单位与 accuracy 取值，空记录、纯文本及空报告回退 |
| POST /edu/paper/generate · StudentPaperGenController | /paper/generate · 404 | requirement、counts、points、total、questionBank 等 → questionIds | counts 键、total 可空及精度、空题库是否跳过、兼容 ID 形状与题量不足处理；学生练习与教师正式组卷范围 |
| POST /edu/paper/parse · TeacherQuestionController | /paper/parse · 404 | text、defaultPoint、inferMeta → questions、confidences、warnings、rawText | 题型与答案类型、可缺省字段、数组对齐、无法解析时的警告 |
| POST /edu/materials/ai-upload · TeacherKnowledgeController | /material/parse · 404 | content → title、category、summary、keyPoints | 是否仅转发正文、Java 的字段映射与保存时序、超时是否保留原文 |
| POST /edu/graph/generate · 图谱生成调用点（类名待提供） | /graph/summarize · 404 | nodes → summaries（以输入节点 ID 为键）、overview | 各节点类型可缺字段、空摘要的合并逻辑；按草案 GET /edu/graph 只取结构 |

五次 404 均为 `{"code":"HTTP_ERROR","message":"Request failed","data":null}`。请求未进入业务校验，无法据此断定任何字段合法、必填或可空。OpenAPI 的 paths 与系统接口文档一致，只有 GET /health、GET /api/v1/info。现有系统响应使用 code/message/data，草案五路读顶层业务字段，直接套用系统包装可能导致 Java 取不到结果。

### 待确认及所需材料

1. Java 团队提供对应仓库/分支与提交、五处调用及 HTTP client 配置，或提供含状态码的脱敏成功、空输入、异常及超时报文。确认入站地址、Content-Type、权限过滤、鉴权、超时/重试和请求体上限。
2. 双方逐路确定 camelCase、缺失与 null、数值精度、响应外层及失败解析。图谱 ID/边、正式组卷、判分与写库归属仍需评审；工作分界为 Java 管权限与业务事务，Python 按已授权快照计算和给建议。
3. 团队检索路线、/api/v1 与 /ai/ 前缀提案、启动包无前缀同步五路的适用范围与优先级见 [ADR-001](../decisions/java-python-integration-proposal.md)。本轮无模型、数据库或部署决策。

### 合并与验证

- 以 python-service/docs/ 为任务文档目录。新增 requirements.md、api-contracts.md、fixtures/contracts.json、decisions/ADR-001.md、tasks/TASK-000.md、tasks/TASK-001.md、evaluation.md 及本账本。启动包架构内容并入现有 ARCHITECTURE.md，避免大小写同名；协作补充追加到 python-service/AGENTS.md。
- 同步根 README.md 的需求状态及 other/docs/ 下的 PROJECT_CONTEXT.md、PYTHON_ROADMAP.md、DEVELOPMENT_LOG.md。根 AGENTS.md 延续团队原规则。启动包的操作说明和提示词仅供执行时参考。
- 在 python-service/ 执行 `uv run --locked pytest -q`，退出 0，19 通过、0 失败、0 跳过。tests/test_uvicorn.py 包含本机回环 HTTP 与独立进程探活。另在已有 .venv 使用 TestClient 对 create_app() 发送三个 GET 和五个 POST，探针退出 0。详见[评测账本](python-evaluation.md)。未运行 Java 联调。
- 后续按 [TASK-001 实施计划](../team/tasks/TASK-001.md)复现锁定环境和配置、按已核实报文建立 DTO 与离线测试，再做实际 HTTP 和可用范围内的 Java 联调。获取 Java 证据之前可先验证 Python 基础工程。

交接要点：OpenAPI 表示当前应用注册的操作；合成样例用于表达预期字段；双端兼容需要 Java 实际解析成功与失败响应的证据。后续任务按日期追加回执，保留本次核查基线。

## 2026-11-30 · TASK-001 Python 工程与五路数据契约

分支 dev/python-request-tracing，基线与回执时 HEAD 均为 c71bf7a。覆盖 FR-LA（学情）、FR-PG（选题）、FR-QB（解析）、FR-KG（资料与图谱）及 NFR-04 的接口可维护性。本轮完成 Python 本地工程与文档报文覆盖，实际 Java 服务联调待执行。

- 用户补充了 python-service/docs/AI接口与Python对接说明.md。按第二节建立五组请求/首选响应模型，在 app/schemas/ai_contracts.py 独立使用；tests/test_ai_contracts.py 用合成 fixture 验证大小写、空值、错型、题目/置信度对齐和两类 ID 范围。原件中的 10 个请求/期望响应对象另行逐一校验通过。详见[五路模型及方法映射](../contracts/java-python-five-operations.md)。
- 复用项目 .venv、Python 3.12、uv.lock、FastAPI 入口、健康探针、Settings、请求 ID 和日志配置。git check-ignore 验证 .env、.env.local、.venv 与缓存被忽略，.env.example 由 Git 跟踪。此次明确模板中 Java 地址的用途，运行手册补充锁定命令、两种端口与停服方式。
- 在项目环境执行 uv sync --locked、uv run --locked pytest -q，36 项全过，其中契约 17 项。另在新临时环境从锁文件离线安装并复验 36 项。Uvicorn 在两个文档端口分别启动并关闭；健康、服务信息、OpenAPI 和 Swagger 页面均为 200。完整命令、退出码与边界见[评测账本](python-evaluation.md)。
- 本轮新增模型与测试文件。更新 .env.example、README.md、docs/api-contracts.md、docs/ARCHITECTURE.md、docs/tasks/TASK-001.md、docs/evaluation.md 和本账本，另同步共享开发日志与路线图。Java、前端、运行时路由及依赖没有改动，未暂存、提交或推送。
- 后续联调需运行对应版本的 Java 调用方，核对地址、认证、缺字段、非单选答案、HTTP 错误状态与超时降级，再按确认范围实现首个业务处理。TASK-002 候选范围为题库输入与独立规则验证，具体排期由团队确认。

交接要点：8000 用于仓库本地运行，8001 对应 Java 说明的 Python 地址；DTO 验证可独立于 HTTP 路由；结果引用了哪些题目和节点，必须拿同一次请求的快照校验。

## 2026-12-01 · TASK-002 候选题库快照与确定性输入校验

在 `dev/python-request-tracing` 的 `c71bf7a` 工作树复用既有五路 DTO、锁定环境和测试。针对 FR-QB/FR-PG 的题库输入，新增 `app/modules/paper_generation/candidate_validation.py`、`tests/test_candidate_validation.py` 和任务卡，追加本进度与评测账本。

领域函数保留候选行的原始顺序，返回是否可继续、总行数、有效行数和按索引排列的全部问题。同 ID 组计入问题时可以回溯首行。新能力供 Python 内部调用，公共报文和 HTTP 操作沿用 TASK-001 基线。

服务目录执行 `uv run --locked --offline --no-sync pytest -q`，开发前 36 项通过，开发后 45 项通过。单跑新增规则 9 项、五路离线契约 17 项均通过。实施前后完整 OpenAPI 摘要相同。命令和耗时见[评测账本](python-evaluation.md)。

本轮实现待审核。下一候选为 TASK-003 组卷蓝图与独立约束验证器；题型数量口径、总分精度和失败响应待 Java 对接确认。规则、测试样例及文件范围见 [TASK-002](../team/tasks/TASK-002.md)。

## 2026-12-01 · PLATFORM-002-BATCH-1 公共契约与安全边界

PLATFORM-001 架构方向已通过审核。本批在 `dev/python-request-tracing`、HEAD `c71bf7a` 的现有工作树上完成，待负责人审核。既有工作及五路 DTO 保留，依赖与锁文件沿用项目版本。

- 实现公共响应、身份/委托、资源/证据与任务数据模型，提供 Service 异常、异步认证/授权接口、默认拒绝的受保护操作入口，以及可单独装配的平台 HTTP 渲染。A/B/C/D 通过公共类型共享来源和资源版本。
- TASK-002 的当前领域调用改用快照自有 ID 集校验输出，原始请求和读取副本可独立改变。TASK-002 回执中使用原始请求的方法保留为历史报文校验记录。
- 指定 pytest 命令前 45 项通过、后 71 项通过；应用工厂完整 OpenAPI 摘要前后一致。实际范围、命令与结果见[本批任务卡](../team/tasks/PLATFORM-002-BATCH-1.md)和[评测账本](python-evaluation.md)。
- 生产认证、委托和资源权限数据待 Java 确认，当前只有接口与合成替身。任务执行和 SSE 留至后续批次。下一候选为第二批 JavaClient 与 Model Gateway 接口和 Mock，依审核排期。

2026-12-01 按审核反馈为本批 14 个 Python 源码与测试文件补充中文注释，解释候选快照的复制与计数、身份委托与撤权检查、证据定位、事件校验及新旧响应的适用范围。语法树比对与全量回归见[评测账本](python-evaluation.md)。

## 2026-12-02 · 公共工程底座交付报告

**结论**　当前工作树达到 A/B/C/D 首批离线开发条件。复核分支为 `dev/python-request-tracing`，基线提交为 `e6e598a`。审查依据为现有需求、第一批平台回执、五路报文、四份公共规范与成员分工。代码通过干净环境的锁定安装、84 项测试及真实 HTTP 验收。远端交付需通过团队后续的提交和 PR 流程。[完整验证命令与覆盖边界](python-evaluation.md)

### 能力审查与处置

| 能力 | 审查发现 | 当前状态 |
| --- | --- | --- |
| 工程边界、FastAPI 工厂、uv、配置 | 已完成；服务目录为 python-service，依赖和解释器范围有锁定依据 | 完成。模型标识和单次调用预算接入现有 Settings |
| 日志、请求 ID、异常、Git 忽略规则 | 已完成；安全摘要、上下文、回环 HTTP 和配置隔离已有回归 | 完成。模型异常复用既有状态码；新增配置纳入子进程测试环境 |
| 公共 Schema 与五路外部报文 | 已完成基础版本；公共资源、证据、任务与五路 DTO 有测试 | 可离线导入和验证。生产 OpenAPI 仅两个系统 GET；Java 消费兼容待联调 |
| 身份认证与资源授权 | 已完成基础版本；已验证委托、精确目标和当前授权，生产验证器和策略数据有外部依赖 | 基础版。真实受保护路由接入前须取得 Java 协议 |
| Service 装配、模型与 Java 替身 | 缺失，妨碍四人使用同一套依赖独立测试 | 已补齐首批接口。chat/embed 有配置、超时与结果校验，get_resource 返回公共 ResourceRef。可直接构造 Service 或通过 Depends 装配 |
| 业务模块接入范例 | 缺少完整可运行的参考路径 | 已完成。测试专用示例覆盖 Request、Router、注入、Service、Provider、Response 与异常映射 |
| 自动检查与文档入口 | 存在缺陷。PR 缺少统一检查，历史目录与共享路线图容易造成误读 | 工作流和文档已修复，本地 actionlint 通过；实际 PR 的状态回报待核验。Ruff/Mypy 尚待形成规则基线 |
| Task Management、SSE | 已完成基础数据类型，可校验 TaskAccepted、AITask、TaskEvent | 可延期。首批 Service 在本进程直接调用；首次要求跨进程恢复或事件重放时接入持久化、Worker 与传输 |
| 数据库、向量库、对象存储及完整编排 | 首批输入可由合成资源、文档块、候选题、作答与向量提供 | 可延期。各模块接入真实数据规模、索引或对象读取时按既定架构实施 |

### 文件清单

| 范围 | 新增或修改 |
| --- | --- |
| 新增 CI | `.github/workflows/python-service.yml` |
| 服务内新增接口与装配 | `app/api/dependencies.py`、`app/platform/model_gateway.py`、`app/integrations/java_client.py` |
| 服务内新增示例与测试 | `examples/service_integration.py`、`tests/fakes/integrations.py`、`tests/test_service_integration.py` |
| 服务内修改配置与验证 | `.env.example`、`app/core/config.py`、`app/core/exceptions.py`、`tests/test_uvicorn.py` |
| 根目录与共享文档 | `README.md`、`other/docs/{ARCHITECTURE,PROJECT_CONTEXT,PYTHON_ROADMAP,DEVELOPMENT_LOG}.md` |
| 服务入口与开发规范 | `python-service/README.md`、`python-service/AGENTS.md`；服务 docs 下的 `01_Python工程架构文档.md`、`03_Python_Service接口文档.md`、`04_Python开发规范文档.md`、`README_文档索引.md` |
| 服务设计与回执 | 服务 docs 下的 `ARCHITECTURE.md`、`AI_ROADMAP.md`、`MODULE_PLAN.md`、`TEAM_TASKS.md`、`progress.md`、`evaluation.md` |

复用标准库 asyncio、现有 Pydantic、FastAPI Depends 和 pytest。模型网关的合成向量用于验证 A/C 的调用形状与批次对应关系；模型文本用于 B/C/D 等调用链的离线验证。Java 接口范围限定在已有公共类型的资源读取，其他数据直接使用现有五路输入快照。成员可按[开发入口与目录映射](../../python-service/README.md#成员接入)并行开工。

### 待办与边界

1. **首次 PR**　核对每个 PR 都产生同名 `Python service tests`，失败可见于 job 日志。工作流无路径过滤。远端必需检查策略由仓库维护者管理。
2. **真实业务联调前**　确认 Java 委托、资源授权、API 与错误/超时样例，以及真实 Provider、固定模型版本和测试数据。A/B 的资源版本与图谱 ID、C 的题型数据及教师终审、D 的正式组卷与成绩数据等随对应业务对齐。
3. **后续工程批次**　Ruff/Mypy 先形成局部可复现基线；任务投递、SSE、存储和多模型调度按首个实际依赖安排。

## 2026-12-06 · C 模块 question_ai 首批交付

分支 `feature/python-question-ai`，基线 `a9f672e`，PR #3。覆盖 FR-QB 的 AI 出题能力，交付可离线验证的草稿闭环。

- 新增 `app/modules/question_ai/`：`schemas.py` 定义 QuestionDraft、KnowledgePointTag、DuplicateCheckResult、QuestionQualityReport 和 GenerationRequest，证据直接复用 `app/contracts/resources.py` 的 RetrievalEvidence；`draft_validation.py` 按题型做确定性校验（题干、选项、答案形状、解析、知识点、证据、分值），ERROR 阻止送审、WARNING 仅提示；`service.py` 提供 QuestionAIService 的生成、评估、状态判定与查重，生成器与相似度函数均为注入点；`mock_generation.py` 为单选、多选、判断、填空四种客观题型提供离线 Mock 草稿。
- 测试：`tests/test_question_ai_draft.py` 10 项、`tests/test_question_ai_generation.py` 7 项，共 17 项全部通过。全量 `uv run --locked pytest -q` 中另有 `test_app`、`test_uvicorn` 的少量失败，来自本机 Windows 上 pytest 临时目录权限与子进程时序，与本次改动无关。CI 结果见 PR #3。
- 边界：AI 输出只是草稿，状态为 PENDING_REVIEW 或 REJECTED；不写正式题库，不决定客观题得分；查重 0.85 是可配置的初始阈值，精确查重与语义查重分开报告。
- 待确认：四种题型的答案结构（choice / choices / value / blanks）需与 Java 正式题型字段对齐；语义查重待接入 A 的向量检索或 Java 授权索引；模型网关可用后替换 MockQuestionGenerator。

## 2026-12-06 · D 模块组卷与学情分析首版

在 `feature/python-paper-learning` 上从 `main` 开始。项目负责人已确认以最新 `main` 为基线，推送自己的 feature 分支，PR base 选 `main`，不直接推送 `main`。按成员矩阵使用 `python-service/` 与 `learning_analytics/`；任务书中的 `python-backend/`、`learning/` 是旧命名。代码尚未提交或推送。

- 新增 `app/modules/paper_generation/schemas.py` 与 `service.py`：确定性、有限搜索组卷；硬约束包含精确总分、题型数量、必考知识点、候选 ID 范围、无重复和显式套卷最大重合率。诊断区分候选不足、知识点缺口、不可行与搜索预算耗尽；软难度偏差单独提示。
- 新增 `app/modules/learning_analytics/`：对合成/授权快照计算正确率、得分率、难度加权得分率、耗时、趋势、样本与缺失字段；薄弱点保留源作答和题目 ID。图谱关系、资源证据和练习题均由调用方传入；待确认关系不作确定归因，推荐只接受明确知识点映射和同课程有效候选。
- 新增 `tests/test_paper_generation.py`、`tests/test_learning_analytics.py` 与模块说明 `python-service/docs/features/paper-learning/README.md`。不改公共 DTO、HTTP 路由、其他成员目录或依赖锁文件。
- Python 3.12.14 / uv 0.12.5 锁定环境下，D 模块测试 17 项通过（0.07 秒）；全量测试 305 项中 303 项通过、2 项在现有 `tests/test_uvicorn.py` Windows 子进程退出时失败，具体见[评测账本](python-evaluation.md)。
- 待完成：负责人确认分值/难度阈值与 Java DTO；对接真实 Java、B 图谱与 A 检索公开 Service；扩展 500 题约束组合性能测量；完善 AB 卷策略、联调说明和 PR。没有使用真实学生数据或密钥。

## 2026-12-07 · D 模块学习计划补充

在昨天的未提交变更上继续，保持 `feature/python-paper-learning`。`LearningAnalysisReport` 新增模块内部 `LearningPlan`，复用薄弱知识点、已确认先修关系、检索证据 ID、练习题 ID 与来源作答记录生成稳定顺序步骤；先修环路不作为因果关系。补充关系环路、无解重复率和相同输入可复现性测试，并增加固定组卷/学情合成夹具及 Java/前端内部 Service 接入说明。专项测试 22 项通过；500 候选场景在本机 pytest 计时低于 0.005 秒；全量测试 308 项通过，2 项既有 Uvicorn 子进程关闭日志断言失败。本批未修改公共契约、路由或依赖。

## 2026-12-07 · D 模块独立工作补充及 Windows 测试修复

- 扩展组卷测试：500 道混合候选覆盖题型、知识点与难度目标，并验证双套卷不超过 20% 重合；搜索中提前剪除违反重合约束的分支，避免先前多套卷场景搜索预算耗尽。D 专项测试 24 项通过。
- 修复 `tests/test_uvicorn.py` 的 Windows 关闭日志失败：Windows `Popen.terminate()` 是强制终止，不能触发 Uvicorn 正常 lifespan shutdown。改为创建独立进程组并发送 `CTRL_BREAK_EVENT`，实际观察到关闭日志；非 Windows 流程不变。Uvicorn 测试 3 项通过，全量 Python 测试 312 项通过。
- 变更仍在 `feature/python-paper-learning`，未提交、未推送。没有改生产 HTTP 路由、公共契约或其他方向目录。需要等待队友的 Java 正式 DTO、B 图谱与 A 检索接口，才能做真实联调；阈值及教研规则也待负责人确认。
## 2026-12-08 · CI/CD 第一阶段任务 02 Python 本地镜像

在 `dev/python-request-tracing` 的 `9af6e73` 工作树新增 [Dockerfile](../../python-service/Dockerfile) 与 [.dockerignore](../../python-service/.dockerignore)。镜像从锁文件安装生产依赖，以 `10001:10001` 启动现有 `app.main:app`，复用系统 HTTP 契约。容器监听 8000，`APP_ENV` 默认为 `production`。

本地 Linux 引擎已验收镜像构建、容器探活、四个系统检查地址、日志和停机清理。宿主 pytest 84 项通过。运行方式、环境限制及实际命令见[本地运行指南](../../python-service/README.md#docker-本地运行)和[评测账本](python-evaluation.md)。

## 2026-12-08 · CI/CD 第一阶段任务 03 Python 镜像发布

[Python image](../../.github/workflows/python-image.yml) 在主仓库 `main` 的构建输入变化时运行，也可在 `main` 手动运行。使用 Buildx、GitHub Actions 缓存和作业的 `GITHUB_TOKEN` 发布完整 SHA 与 `latest` 标签。普通 PR 继续使用独立的 `Python service tests`。

本地 YAML、镜像构建与容器探活已验收，pytest 288 项通过。GHCR 实际发布、缓存读写和包级权限待合并至 `main` 后核验。[评测账本](python-evaluation.md)

## 2026-12-08 · C 模块 grading_ai 首批交付

分支 `feature/python-grading-ai`，基线 `4bb23fb`。覆盖 FR-GD-02 的主观题评分建议，交付可离线验证的建议闭环。

- 新增 `app/modules/grading_ai/`：`schemas.py` 定义 RubricItem（用 `match_mode` 区分同义表达 ANY 与并列要点 ALL）、GradingRequest（校验评分点总分不超过题目满分）、CriterionResult 和 SubjectiveGradingSuggestion；`rubric.py` 按关键词做确定性判定，按命中比例给分并取 0.5 精度；`service.py` 汇总建议分与置信度、标注是否需人工复核，评语由可注入的 feedback_writer 生成，未注入时使用确定性模板，保证离线可运行。
- 测试：`tests/test_grading_ai.py` 11 项全部通过。全量 `uv run --locked pytest -q` 为 296 passed；`test_app`、`test_uvicorn` 共 3 项因 Windows 上 pytest 临时目录权限报错，与本次改动无关。
- 边界：建议分不作为成绩；评分点为空、评分点未配置关键词、学生答案为空、作答过短、置信度偏低均标注需人工复核；日志与异常不输出作答原文。
- 待确认：评分点关键词与 Java 评分标准的字段映射；评语生成接入模型网关后替换默认模板。

## 2026-12-09 · Python 服务自动部署

在 `dev/python-request-tracing` 的 `a55d3f0` 工作树实现 Python CD。开始时工作区位于已发布的 `main` 基线 `cd063ac`，开发分支为其祖先。实际验证在开发分支执行。

- 主仓库 `main` 在镜像发布前复用 Python pytest，Deploy Python 的触发条件限定为同仓库 `main` 上成功发布的 Python image 作业。Runner 按 SHA 导出并签名，服务器离线加载。
- 部署脚本登记现有 Compose 项目和服务，只更新 Python 镜像，使用原子版本记录和容器健康、HTTP 200 双检查。失败时恢复上一经验证的本地镜像并保留失败状态。系统 HTTP 契约沿用现行实现。
- 生产 SSH、`hit` 的 Docker 权限和真实上线仍待管理员验收。服务器安装、Secrets 清单和手动操作见[部署手册](python-deployment.md)，验证记录见[评测账本](python-evaluation.md)。

## 2026-12-13 · C 模块接口契约对齐

分支 `docs/python-question-grading-contracts`，基线 `44e0e4b`（PR #5 合并点）。响应团队"接口契约对齐"，交付 C 模块的契约文档、Mock 样例与跨模块契约测试。

- 新增 `python-service/docs/features/question-grading-ai/CONTRACTS.md`：列出 C 消费的上游契约（A 的 `RetrievalEvidence`、B 的 `KnowledgePoint`/`KnowledgeRelation`）、两个 Service 的入参与返回字段表、ID 来源与空值规则、异常语义，以及 10 项待确认事项。
- 新增 `python-service/docs/fixtures/question-grading.json`：由真实代码生成（非手写），含 `aToC_retrievalEvidence`、`cGenerationRequest`、`cQuestionDraft`、`javaToC_gradingRequest`、`cSubjectiveGradingSuggestion` 五段样例。
- 新增 `python-service/tests/contract/test_question_grading_contracts.py`：10 项契约测试，覆盖 A 的证据被原样消费、B 的字段与状态映射、C 输出 camelCase 序列化、样例文件可回读。
- 测试：全量 `uv run --locked pytest -q` 为 306 passed；`test_app`、`test_uvicorn` 共 3 项因 Windows 上 pytest 临时目录权限报错，与本次改动无关。
- 对齐中发现的两处差异（详见 CONTRACTS.md §2.2 与 §8，均未擅自修改公共契约）：① B 用 `knowledgePointId`/`sectionPath`，C 用 `kpId`/`chapterPath`；② B 的状态枚举为 `PENDING_CONFIRMATION`/`CONFIRMED`/`MERGED`/`DISABLED`，C 为 `CANDIDATE`/`PENDING_CONFIRM`/`CONFIRMED`/`DEPRECATED`。C 侧先在契约测试里固定映射规则，等负责人拍板后再决定是否统一字段名。

## 2026-12-15 · C 模块接入平台模型网关

分支 `feature/python-model-gateway`，基线 `ca68bd8`。把出题与评语的注入点接到平台 `ModelGateway`，替换 Mock，Service 契约不变。

- 新增 `app/modules/question_ai/llm_generation.py`：`LLMQuestionGenerator` 与 `MockQuestionGenerator` 同一可调用协议；提示词只带本次请求的知识点与证据（证据截断 600 字）；输出必须是 JSON，只接受 7 个字段，`draftId`、知识点、证据、生成元数据由 C 赋值，模型无法伪造。
- 新增 `app/modules/grading_ai/llm_feedback.py`：`LLMFeedbackWriter` 生成评语；提示词只带评分点判定结果，**不含学生作答原文**；失败回退到 `default_feedback` 确定性模板（从 `GradingAIService` 抽成模块级函数）。
- 超时由平台网关控制；重试次数默认 2，仅针对可重试错误与输出不合格；出题重试耗尽抛 `ModelUnavailableError`，不悄悄回退 Mock。
- 异步适配：两个适配器同时提供 `agenerate()` / `awrite()`（事件循环内 await）与同步 `__call__`（事件循环内调用会显式报错），由调用方按上下文选择。
- 测试：新增 `tests/test_question_ai_llm.py` 9 项、`tests/test_grading_ai_llm.py` 6 项，全部用替身，不访问网络。全量 `uv run --locked pytest -q` 为 345 passed；`test_app`、`test_uvicorn` 共 3 项因 Windows 上 pytest 临时目录权限报错，与本次改动无关。
- 文档：`CONTRACTS.md` 新增 §10 模型接入（超时、重试、输出校验、失败处理、数据最小化、同步/异步）。
- 负责人确认（2026-12-15）：① 正式出题失败**不回退 Mock**，有限重试后仍失败就提示教师「本次出题失败，请重试或手动出题」，不返回看着成功、实际未按本次要求生成的题；Mock 只用于测试与明确标注的演示。② 评语可回退规则模板：分数本就由评分规则算出，模型只润色评语，模型挂了分数不变。③ 评语提示词是否带作答原文仍待确认（当前不带）。

## 2026-12-24 · C 模块批量出题

分支 `feature/python-question-batch`，基线 `647bcd6`。补齐 `GenerationRequest.count` 一直未落地的缺口：以前要 5 道题只会静默返回 1 道。

- `app/modules/question_ai/service.py`：新增 `QuestionAIService.generate_many()`，按 `count` 逐条生成、逐条评估，并把同批已生成的草稿作为后续条目的查重候选；`count > 1` 时每条 `draftId` 追加 `-1`/`-2`… 保证唯一。`generate()` 现在只接受 `count == 1`，大于 1 抛 `ValueError`，不再静默只出一条。
- 同批内题干完全相同的情况现在会写入 `warnings`（以前只有语义相似才提示，精确重复没有警告）；`duplicate_check.exact_duplicate` 与 `exact_matched_question_ids` 本来就有。
- 测试：新增 `tests/test_question_ai_batch.py` 5 项。C 模块与契约测试 93 passed；全量 `uv run --locked pytest -q` 为 351 passed（`test_app`、`test_uvicorn` 3 项仍因 Windows 临时目录权限报错）。
- 文档：`CONTRACTS.md` §3.1 补 `generate_many`，§8「批量生成」一行改为“已实现同步批量，是否改由任务系统托管待确认”。
- 说明：本次基于本地分支（`main` 还停在 12-15 的 `ca68bd8`；`ghfast.top` 镜像和 GitHub 直连都失败，未能同步到 12-24 的 `31caa42`）。网络恢复后需再合一次 main。
