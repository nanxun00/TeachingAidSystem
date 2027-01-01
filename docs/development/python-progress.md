# Python AI 服务进度

> 状态：历史回执与现行交接 ｜ 更新：2026-12-09 ｜ 对象：Python 开发者和审核者

各回执保留记录时的实现状态、提交基线和文件路径。现行布局见[文档索引](../README.md)。

现行 Document 状态：多格式解析、保守清洗、公共 bbox、SQLite Repository、
Task/Outbox、原子 claim/lease、Worker、HTTP 202/状态/SSE、合成 Markdown
E2E 和资源版本生效/撤权/删除生命周期已有本地验证；真实 PostgreSQL 的
迁移、并发、重启和租约恢复也已验证。Java/MinIO 联调、真实脱敏 CI 夹具
和 B 模块消费仍未完成。Retrieval 作为独立模块另行开发。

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

## 2026-12-06 · Document 解析边界修正（未提交）

在 `feature/python-document-rag` 工作树继续修正内部 Document 切片，未修改公共 Schema，未提交或推送。本轮仅处理任务书和公共契约可以直接支持的范围：

- Markdown 按行识别标题，支持标题后无空行、缩进围栏、不同 marker、不同长度关闭线和未关闭围栏；围栏内 `#` 不进入章节结构。
- DOCX 表格行和 PPTX 文本框多段落使用文档级递增 `paragraphIndex`；表格、形状和框内段落索引写入现有 `Chunk.metadata`。
- DOCX 合并单元格按底层单元格身份去重；PPTX 递归读取组合形状文本，无备注文本框时安全跳过。
- 直接字节写入和资源读取入口都必须携带已验证身份并通过资源授权；查询分页非法时抛公共 `ValidationError`。
- TEXT、DOCX、PPTX 的 `DocumentChunk` JSON 往返继续保留版本、章节和来源字段。
- 新增保守清洗：移除不可见控制字符、规范普通正文空白和 NBSP，代码围栏空白保持不变，重复段落暂不自动删除。
- 代码审查补齐围栏内空行、Markdown 列表前导缩进和组合形状完整 `shapePath`，避免代码块拆分及组内文本框来源冲突。
- 增加可注入的旧格式转换协议和 Service 转换流程；转换器不能替换 Java 资源 ID、版本、课程或章节。当前没有真实转换工具，旧格式仍未支持。
- 将空文档、编码、格式、旧格式、MIME 冲突和损坏包等内部处理失败统一映射为公共 `ValidationError`。
- 补充 Document 使用/错误/Mock 边界说明和脱敏样例清单。
- 锁定 `mineru==4.3.0`，新增受校验的 MinerU Settings、SecretStr Key、`MinerUCloudClient`、`MinerUAdapter` 和只含 MinerU 的 ParserRegistry 装配入口。
- MinerU 原始 Middle JSON 从解析到 `DocumentProcessingResult` 和内存 Repository 保持不丢失；页码、block 序号和 bbox 写入 Chunk metadata。
- 合成两页 PDF 已完成真实云端端到端冒烟：2 页、4 个 Chunk、页码和 bbox 正确、原始 JSON 2,446 字符。Word、PPT、图片和扫描 PDF 尚未实测。
- 修正旧 `.doc/.ppt` 路由：默认原生 Registry 仍返回需要转换，注入 MinerU Registry 时由 MinerU 直接处理。
- 合成 DOCX、PPTX 和 PNG 已完成 MinerU 云端多格式冒烟：DOCX 保留标题层级和表格，PPTX 保留幻灯片编号和演讲备注，PNG 完成 OCR 并保留页码与 bbox。
- 7 份本地脱敏样例全部通过：JPG、扫描 PDF、含公式 PDF、DOCX、PPTX、旧 `.doc` 和旧 `.ppt`。真实旧 Office 由 MinerU 直接解析，当前无需 LibreOffice。
- 真实样例任务记录云端生产者版本 4.1.7；解析文档和 Chunk 现在记录实际生产者版本、MinerU tier 与 parse mode。PPTX 的演讲备注在 MinerU 中表现为 `page_footnote`，Adapter 对演示文稿映射为 `notes`。

Document 仍未完成 PDF、进一步重复内容/页眉页脚清洗、旧格式真实转换、正式持久化与版本失效、公开任务/Worker/HTTP，以及真实样例和 B 模块联调。切分配置的版本语义、checksum 算法和默认大小上限仍待负责人确认。

## 2026-12-07 · Document 清洗与 Chunk Set 多版本（未提交）

在 `feature/python-document-rag` 继续完成用户确认的第一版保守清洗和 Chunk 版本管理。公共 Schema 新增 `DocumentChunkSet`，并为 `DocumentChunk` 增加 `chunkSetId`、`chunkConfigHash`。代码、文档和测试均未提交、未推送、未创建 PR。

- 同页完全重复文本只有在双方源位置重叠时才去重；有 bbox 时使用 IoU ≥ 0.8，无 bbox 时要求同一页面/幻灯片和同一受控来源位置。保留首次，删除项写入内部清洗报告。
- 跨页完全重复、近似重复、无页面位置的普通文本重复均保留。
- 页眉页脚按总页数重复比例识别；至少 3 页且重复达到 60% 才自动移除。显式 `page_number` 块从正文排除，报告保留页码、段落序号、block 元数据和原文本。
- PDF/图片首次解析含 `U+FFFD` 时，以 MinerU `ocr_mode="ocr"` 重试一次；仍异常则保留原文，在标题、章节和段落上标记人工检查。没有编码猜测或 LLM 改写。
- `clean_parsed_content_with_report` 返回清洗内容与审计报告；原始 MinerU Middle JSON 继续原样保存在 `DocumentProcessingResult.raw_artifact_json`。
- Chunk Set 支持 `BUILDING/INDEXING/READY/ACTIVE/SUPERSEDED/FAILED`。配置变化生成新的 `chunkSetId`、`chunkConfigHash` 和 Chunk ID，`documentId` 保持稳定。
- `chunkerVersion` 只表示算法版本；`chunkConfigHash` 表示规范化配置指纹。内存 Repository 保留全部 Set。该历史批次曾让首次 Set 自动 Active；本日后续批次已改为所有 Set 先保持 READY 并显式激活。
- 激活新 Set 会把旧 Active 标为 `SUPERSEDED`；回滚复用同一原子切换语义。`list_chunks` 默认只返回当前 Active Set，也可在 Repository 内按指定 Set 查询历史 Chunk。

验证结果：排除已知 Windows Uvicorn 关闭断言的完整回归为 `198 passed`；包含 `test_uvicorn.py` 的全量结果为 `199 passed, 2 failed`，两个失败仍是关闭日志未出现 `Application shutdown complete`。真实向量化和索引验证、PostgreSQL 持久化、Java 授权的激活/回滚 HTTP 路由仍未完成。

## 2026-12-07 · 切分语义与公共 bbox 溯源（未提交）

按既定顺序完成 Document 自身不依赖 Java、数据库和索引的前两项：

- `min_chars` 进入实际切分。末尾窗口不足 `min_chars` 时与前窗合并，允许最终 Chunk 超过 `max_chars`；非末尾窗口在边界搜索前保证不短于 `min_chars`。
- `max_chars` 当前明确为优先上限，只有末段合并才可超过。该业务语义仍需负责人最终复核。
- 非空白文本的 `overlap_chars` 精确成立；遇到安全标点或空白时实际重叠可以减少，不复制空白。
- `.` 边界增加保护：小数 `3.14`、单词内点号及 `e.g.` 等缩写不会被普通句点规则从词元内部切开；无空格公式无安全边界时按字符窗口切分，不丢正文。
- `ParsedParagraph` 新增可选四元 bbox；MinerU Adapter 将合法 bbox 同时保留在原始 metadata 并写入公共 `SourceLocator.boundingBox`。
- TXT、DOCX、PPTX 等没有可靠几何信息时保持 `boundingBox=null`，不伪造坐标。公开 `SourceLocator` 的坐标约定记录为解析器提供的 `[x1,y1,x2,y2]`。

验证结果：排除已知 Windows Uvicorn 关闭断言的完整回归为 `207 passed`；包含 `test_uvicorn.py` 的全量结果为 `208 passed, 2 failed`。切分、bbox 和契约专项为 `43 passed`。PostgreSQL、索引验证/自动激活、版本失效、Java/MinIO 和正式端到端验收仍未完成。

## 2026-12-07 · Document SQLAlchemy 持久化基础（未提交）

新增 `SqlAlchemyDocumentRepository` 和 Alembic 初始迁移，覆盖 Document、Raw Artifact、清洗报告、Chunk Set 与 Chunk。

- 使用 `sqlalchemy[asyncio]`、`asyncpg` 和 `alembic` 作为运行期依赖；`aiosqlite` 只用于无 PostgreSQL 环境的实库契约测试。
- tenant 从 `VerifiedUserContext` 传入 Repository，SQL 表使用 `(tenantId, documentId/chunkSetId/chunkId)` 复合主键隔离，避免不同租户相同业务 ID 覆盖。
- 保存、文档读取、当前 Active Chunk 查询、Chunk Set 列表、激活和回滚均在数据库事务内执行。
- 资源版本、Chunk Set 配置和 Chunk 顺序使用数据库唯一约束；部分唯一索引保证一个文档最多一个 `ACTIVE` Set。
- SQLite 文件库已验证重启后读取、Raw Artifact/清洗报告保留、tenant 隔离、同版本冲突、多版本并存和回滚。
- Alembic 在 SQLite 完成升级/降级往返和 `alembic check`；PostgreSQL 方言离线 DDL 已成功生成 JSONB、复合外键和部分唯一索引。
- PostgreSQL 集成测试已实现，但当前环境没有 PostgreSQL；“真实 PG 读写”仍通过 `TEST_DATABASE_URL` 门控。

验证结果：排除 Uvicorn 的回归为 `214 passed, 1 skipped`；全量为 `215 passed, 1 skipped, 2 failed`。跳过项为 PostgreSQL 集成，两个失败仍是既有 Windows Uvicorn 关闭日志断言。旧资源版本失效、撤权、索引验证/自动激活、公开 Service/Worker/HTTP 仍未完成。

## 2026-12-07 · Retrieval BM25 最小闭环（未提交）

新增 `app/modules/knowledge_engine/retrieval/`：

- `RetrievalConfig` 管理默认、最小、最大 Top-K 和授权过滤前候选倍数。
- `InMemoryBM25Index` 使用中文 unigram/bigram 与英文数字词元，支持 build/update/rebuild/delete/validate。
- 索引描述绑定 `chunkSetId`、`chunkConfigHash`、`indexVersion` 和可空 Embedding 模型版本。
- `RetrievalApplicationService.search` 先做课程级授权，再按资源权限过滤候选后裁剪 Top-K。
- 返回公共 `RetrievalResult/RetrievalEvidence`，保留资源版本、Chunk、来源定位、检索分数、排名和 trace。
- 当前实现使用合成 Chunk 与内存索引，不调用外部模型、向量库或 Milvus。

验证结果：Retrieval 专项 `7 passed`；排除 Uvicorn 的回归为 `221 passed, 1 skipped`；全量为 `222 passed, 1 skipped, 2 failed`。Dense Embedding、混合检索、RRF、Rerank、Milvus 和检索评测集尚未实现。

## 2026-12-07 · Document 任务入口与资源版本失效（未提交）

继续完成 Document 自身缺口，不将 Retrieval 草稿算作完成：

- `DocumentApplicationService` 新增 `submit_ingestion` 和 `execute_ingestion`。
- 支持同一 owner/tenant 的幂等键复用；同键请求不同资源返回冲突。
- 任务状态覆盖 `QUEUED → RUNNING → SUCCEEDED/FAILED`，执行前通过注入 resolver 获取当前 principal，并校验 tenant/user 与任务一致。
- 已完成任务重复执行时直接返回已保存 Document，不再次读取或解析文件。
- 新增 `InMemoryDocumentTaskStore`；Task/Outbox 持久化、Dispatcher、Worker、HTTP/SSE 仍未接公共运行时。
- 内存和 SQL Repository 新增资源版本生命周期状态；`SUPERSEDED/REVOKED/DELETED` 版本停止 Document、Chunk Set 和 Chunk 查询。
- Java 生命周期事件传输、重试、对账和真实权限数据源仍未接入。

验证结果：Document 任务专项 `6 passed`；失效与迁移专项 `3 passed`；排除 Uvicorn 的回归为 `229 passed, 1 skipped`；全量为 `230 passed, 1 skipped, 2 failed`。跳过项仍为 PostgreSQL，两个失败仍为既有 Windows Uvicorn 关闭日志断言。

## 2026-12-07 · Document SQL Task/Outbox（未提交）

- 新增 `document_ingestion_tasks` 持久化表，保存任务状态、owner/tenant、resource、幂等键、进度、结果引用和错误。
- 新增 `document_task_outbox`，任务创建事件与 Task 在同一事务写入。
- 新增 `SqlAlchemyDocumentTaskStore`，支持 create/get/update、幂等查找、待发送 Outbox 列表和发布标记。
- Alembic 增量迁移 `0002_document_tasks` 已覆盖新表、唯一约束和状态索引。
- Outbox Dispatcher、Worker 消费、HTTP 202、任务状态 HTTP 查询和 SSE 尚未实现。

验证结果：SQL Task/Outbox 专项 `4 passed`；排除 Uvicorn 的回归为 `233 passed, 1 skipped`；全量为 `234 passed, 1 skipped, 2 failed`。

## 2026-12-07 · Document Outbox Dispatcher（未提交）

- Outbox 增加 claim token、claimedAt、leaseExpiresAt 和 lastError。
- `claim_outbox` 使用带条件的事务内 UPDATE，同一消息在租约有效期内只能被一个 worker 领取。
- 租约过期后允许新 worker 恢复，尝试次数递增；进程重启后仍可从数据库继续。
- 新增可注入 `DocumentTaskPublisher` 和 `DocumentOutboxDispatcher`。
- 投递成功清除 claim 并标记 published；投递失败释放 claim、保存错误，消息保持待发送。
- Alembic 增量迁移 `0003_document_outbox_leases` 已加入。

验证结果：Outbox Dispatcher 专项 `8 passed`；排除 Uvicorn 的回归为 `237 passed, 1 skipped`；全量为 `238 passed, 1 skipped, 2 failed`。

## 2026-12-07 · Document Worker、任务事件、HTTP/SSE 与 E2E（未提交）

继续完成 Document 的任务运行边界和可查询闭环，Retrieval 仍不视为完成：

- `document_ingestion_tasks` 增加内部 claim token、claimedAt 和 leaseExpiresAt；`claim_task` 使用单条条件 UPDATE 原子领取，租约过期后可恢复，旧 Worker 不能覆盖新领取者。长任务执行期间自动按租约三分之一周期续租。
- `DocumentApplicationService.execute_ingestion` 不再先读后写任务状态。成功后仅持有当前 claim 的 Worker 可完成任务；可重试依赖故障回到 `QUEUED` 并递增 attempt，永久故障或尝试耗尽进入 `FAILED`。
- 相同幂等键并发提交会复用同一个 Task；任务完成后重复投递仍重新解析 principal 和资源授权，撤权后不会直接返回缓存结果。
- 新增 `DocumentTaskWorker.run_once`。SQLite 实库覆盖重复投递、并发消息只解析一次、临时失败重投、永久失败不重试和 Worker 重启恢复。
- 新增 `document_task_events`，`TASK_CREATED`、重试 `PROGRESS`、`FINAL`/`ERROR` 与任务状态在同一事务持久化，sequence 按任务递增。
- 新增 opt-in Document HTTP 路由：`POST .../ingestion-tasks` 返回 202，`GET .../tasks/{taskId}` 返回任务状态，`GET .../tasks/{taskId}/events` 支持 `Last-Event-ID` 重放并在终态关闭。
- HTTP 身份仍通过可注入 `get_document_principal` 提供；默认未装配时返回 401，服务未装配时返回 503。正式 Java 凭据、Header、授权和对账仍待联调。
- `DocumentApplicationService` 新增公开 `list_chunk_sets`、`activate_chunk_set` 和 `rollback_chunk_set`；读取与管理分别经过 `ensure_can_read` 和 `ensure_can_manage_chunk_sets`。
- 新增 HTTP→Outbox→Worker→状态查询→SSE→SQLite Repository→Document/Chunk 查询端到端测试，使用可重复的 Markdown 合成夹具。

验证结果：Document Task/Worker/HTTP/SSE 与应用专项 `58 passed`；Chunk Set 管理与查询权限专项 `4 passed`；Document 端到端专项 `1 passed`；临时 SQLite 的 Alembic 升级、`check`、降级和再升级通过；PostgreSQL 方言离线 DDL 成功生成到 `0005_document_task_events`；排除 Uvicorn 的最新回归为 `267 passed, 1 skipped`；包含 `test_uvicorn.py` 的全量为 `268 passed, 1 skipped, 2 failed`。两个失败仍是既有 Windows Uvicorn 关闭日志缺少 `Application shutdown complete`。

仍未完成：真实 PostgreSQL 集成、Java 生命周期同步与撤权联调、MinIO 正式读取、正式认证 Header/路径确认、真实脱敏文件 CI 夹具、B 模块消费 `DocumentChunk` 和最终业务验收。Retrieval 不属于本轮 Document 验收。

## 2026-12-08 · Document 资源版本生命周期（未提交）

- `DocumentApplicationService` 新增公开 `set_resource_version_status`，调用前重新校验资源授权和 tenant。
- 新版本标记 `ACTIVE` 时，同 tenant、同资源旧 `ACTIVE` 版本原子转为 `SUPERSEDED`。
- `REVOKED` 或 `DELETED` 后，Document、Chunk Set 和 Chunk 查询立即停止返回该版本。
- 内存 Repository 与 SQLite 实库均覆盖新版本生效、旧版本失效和授权拒绝。
- Java 生命周期事件传输、回调重试、定时对账和正式权限数据仍未接入。

验证结果：资源生命周期与新旧版本专项 `6 passed`；排除 Uvicorn 的完整回归为 `273 passed, 1 skipped`；全量为 `274 passed, 1 skipped, 2 failed`。两个失败仍是既有 Windows Uvicorn 关闭日志断言。

同时新增 [Document 验收矩阵](../../python-service/docs/features/document-retrieval/document-acceptance-matrix.md) 和更新后的 [脱敏样例清单](../../python-service/tests/fixtures/documents/README.md)，逐项对应任务书、实现和测试，并明确 Retrieval 不属于 Document 验收范围。

- 新增 [Document 独立运行示例](../../python-service/docs/features/document-retrieval/example_document_ingestion.py)，使用合成 Markdown、内存 Repository 和可注入授权/读取替身，不依赖 Retrieval。
- 新增进程级示例测试，验证脚本输出 Document、Chunk Set、Chunk 数量、章节和来源定位。

验证结果：独立示例专项 `1 passed`；排除 Uvicorn 的完整回归为 `274 passed, 1 skipped`；全量为 `275 passed, 1 skipped, 2 failed`。两个失败仍是既有 Windows Uvicorn 关闭日志断言。

## 2026-12-08 · 真实 PostgreSQL 集成验收（未提交）

使用本地隔离 PostgreSQL 16 测试库完成实库验收，连接只保存在 Git 忽略的 `.codex-local/test-database-url.txt`：

- Alembic `downgrade base → upgrade head → check` 全部通过，真实 PostgreSQL 模型无漂移。
- Document、Raw Artifact、Chunk Set、Chunk 完成保存、重启读取和内容一致性验证。
- 两个事务并发保存完全相同结果时均幂等返回同一 Document/Chunk Set；修复了原实现唯一约束冲突直接返回 `ConflictError` 的问题。
- 新资源版本 `ACTIVE` 后旧版本停止查询。
- 同业务 ID 在不同 tenant 下完全隔离，一个 tenant 撤权不影响另一个。
- Task Store 的并发 claim 只允许一个 Worker 成功；进程重启并等待租约过期后可恢复，attempt 正确递增。

验证结果：真实 PostgreSQL 集成专项 `6 passed`；排除 Uvicorn 的带测试库回归为 `280 passed, 0 skipped`；全量为 `281 passed, 2 failed`，两个失败仍是既有 Windows Uvicorn 关闭日志断言。

## 2026-12-08 · Document 固定合成二进制夹具（未提交）

- 新增固定 Base64 合成载荷：单页 PDF、2×2 PNG 和损坏 PDF。
- `fixture_manifest.json` 记录文件长度、SHA-256、MIME、来源和用途。
- 测试验证 Base64 严格解码、哈希、PDF 页数、PNG 尺寸、损坏 PDF 错误路径，以及 MinerU 临时文件扩展和原始字节一致性。
- 所有载荷均为合成数据，不包含真实课程资料、个人信息或密钥。
- 同步修复 Document 访问审计缺口：principal 缺少 tenant 时，直接字节和资源读取入口会在授权/读取前返回 `AuthorizationError`。

验证结果：固定夹具专项 `3 passed`；Document access `6 passed`；排除 Uvicorn 的完整回归为 `285 passed`；全量为 `286 passed, 2 failed`，两个失败仍是既有 Windows Uvicorn 关闭日志断言。

## 2026-12-08 · Document Mock Resource Provider（未提交）

- 新增 `MockResourceContentReader`，按资源 ID、版本类型、版本值和课程 ID 返回注册的合成字节。
- 未知资源返回 `ResourceNotFoundError`；不接受文件系统路径，也不访问 MinIO。
- 资源授权仍在 Reader 调用前执行；拒绝时 Mock Reader 的读取次数保持为 0。
- 测试覆盖 Markdown 入库、固定 PDF/PNG 载荷复用、未知资源和授权顺序。
- Document 独立运行示例已改用共享 Mock Reader，删除示例内重复实现。

验证结果：Mock Reader 专项 `4 passed`；独立示例与 Mock 联合 `5 passed`；排除 Uvicorn 的完整回归为 `289 passed`；全量为 `290 passed, 2 failed`，两个失败仍是既有 Windows Uvicorn 关闭日志断言。

## 2026-12-08 · Document 计划与验收状态同步（未提交）

- 实施计划中已完成且有测试证据的 Task 2、4、8、11 等步骤改为已完成。
- 保留 checksum、大小限制、真实脱敏二进制夹具、B 实际接入和最终交付等未完成项。
- 明确标注原 `pypdf` PDF 路线和 LibreOffice 转换路线已被负责人 MinerU 决策替代，不作为待开发功能。
- 验收矩阵补充真实 PostgreSQL 的版本隔离、幂等和生命周期证据。
- Document 使用说明改用共享 `MockResourceContentReader`，并更新当前状态和固定合成夹具说明。

本次仅同步文档，没有修改功能代码或测试结果。

## 2026-12-08 · Document Task Store 一致性与 PostgreSQL 冲突补强（未提交）

- 统一内存 Task Store 与 SQL 实现的输入契约：tenant 必填、任务 ID/幂等键唯一、claim token 非空、租约必须为正、result_ref 非空。
- 内存实现现在与 SQL 实现一致抛出 `ValueError` 或 `ConflictError`，不再静默创建重复任务。
- 真实 PostgreSQL 新增同一资源版本、不同内容并发保存测试：只能有一个成功，另一个返回 `ConflictError`。
- 真实 PostgreSQL 新增整数版本 `3` 与字符串版本 `"03"` 的隔离测试，读取后保留各自原类型与值。

验证结果：Task Store 契约与相关任务测试 `19 passed`；真实 PostgreSQL 集成专项由 6 项扩展为 8 项并全部通过；排除 Uvicorn 的完整回归为 `294 passed`；全量为 `295 passed, 2 failed`，两个失败仍是既有 Windows Uvicorn 关闭日志断言。

## 2026-12-08 · SourceReference 公共契约（未提交，待负责人审核）

按任务书要求补齐独立 `SourceReference`，不再仅依赖分散字段组合：

- `SourceReference` 包含 `resourceId`、`resourceVersion`、`courseId`、`chapterId` 和 `sourceLocator`。
- `DocumentChunk` 与 `RetrievalEvidence` 均输出 `sourceReference`。
- 现有资源、版本和 sourceLocator 字段保留，兼容已有消费者。
- `sourceReference` 由现有字段自动派生；手填值不一致时拒绝。
- `RetrievalEvidence` 补充 `courseId` 和 `chapterId`，满足每条证据可回到课程/章节来源。
- 公共数据契约、Service 文档和 B/C/D 消费契约已同步。

验证结果：`tests/test_source_reference_contract.py` `3 passed`；公共契约与检索消费专项 `51 passed`；排除 Uvicorn 的完整回归为 `319 passed`；全量为 `320 passed, 2 failed`。新增公共字段仍需负责人最终审核。

## 2026-12-08 · Chunk Set 显式激活与指定版本读取（未提交）

收紧 Document 的版本生效边界，避免新切分结果在任何索引流程执行前自动进入检索范围：

- 新保存的 Chunk Set 统一保持 `READY`，包括文档的首个 Set；保存动作不再自动产生 Active Set。
- 默认 Chunk 查询仍只读取当前 Active Set；没有 Active 时明确返回不可用。
- `DocumentApplicationService.list_chunks` 新增可选 `chunk_set_id`，用于按授权读取同文档的指定 `READY` 或历史 Set。
- 激活和回滚仍要求重新校验资源管理权限；激活时旧 Active 原子转为 `SUPERSEDED`，同一文档最多一个 Active。
- `max_chars` 的 A 侧语义冻结为优先上限，仅末段不足 `min_chars` 时与前窗合并并允许超限。
- `SourceReference`、`chunkSetId` 和 `chunkConfigHash` 继续作为待负责人审核的公共契约候选；不修改 B/C/D 或 Java。

验证结果：生命周期、Service、SQLite/PostgreSQL 与 E2E 定向测试通过；接入真实 PostgreSQL 后排除 Uvicorn 的完整回归为 `319 passed`，全量为 `320 passed, 2 failed`，两个失败仍为既有 Windows Uvicorn 关闭日志断言。本轮只处理 A 的 Document；B/C 适配、Java/MinIO、Taskiq/RabbitMQ 和正式联合验收不在修改范围。

## 2026-12-08 · Document A 模块组合入口（未提交）

- 新增 `build_document_runtime`，在不修改全局 FastAPI 装配的前提下统一构造 `DocumentApplicationService`。
- 调用方可注入内存 Repository、Task Store、ParserRegistry、Reader 和 AccessPolicy，用于测试、示例和 Mock 联调。
- 注入 SQLAlchemy engine 时自动创建 SQL Document Repository 与 SQL Task Store。
- 未注入 ParserRegistry 时从 `Settings` 构造 MinerU Registry；缺失所需配置时由现有配置校验明确失败。
- 组合结果保留 engine 所有权标记，只有由组合入口创建的 engine 会在 `aclose` 中释放。
- 未修改全局 Router、JWT、Java/MinIO、Taskiq/RabbitMQ、B/C/D 或正式认证。

验证结果：组合入口专项 `2 passed`；排除 Uvicorn 的完整回归为 `321 passed`，全量为 `322 passed, 2 failed`，两个失败仍为既有 Windows Uvicorn 关闭日志断言。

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

## 2026-12-15 · A 模块契约内部化

按负责人要求保持公共契约不变，将 A 的扩展数据迁入
`app/modules/knowledge_engine/schemas.py`：

- `app/contracts/resources.py`、`docs/contracts/python-data.md`、
  `docs/contracts/python-services.md` 和公共契约测试恢复为 `main` 原样。
- A 模块拥有 `SourceReference`、`DocumentChunkSet`、扩展
  `DocumentChunk`、扩展 `RetrievalEvidence`、`DetailedRetrievalResult`、
  `RetrievalChannelHit` 和 `RetrievalFilters`。
- `DocumentApplicationService.list_chunks` 继续返回公共 `DocumentChunk`；
  新增 `list_chunk_details` 返回 A 扩展 Chunk。
- `RetrievalApplicationService.search` 继续返回公共 `RetrievalResult`；
  新增 `search_detailed` 返回通道命中、Chunk 版本和来源扩展，并支持类型化过滤。
- B/C/D 原代码、测试和 fixture 未修改。

全量验证为 `611 passed, 8 skipped`；跳过项为未提供 PostgreSQL
`TEST_DATABASE_URL` 的集成测试。

## 2026-12-15 · C 模块接入平台模型网关

分支 `feature/python-model-gateway`，基线 `ca68bd8`。把出题与评语的注入点接到平台 `ModelGateway`，替换 Mock，Service 契约不变。

- 新增 `app/modules/question_ai/llm_generation.py`：`LLMQuestionGenerator` 与 `MockQuestionGenerator` 同一可调用协议；提示词只带本次请求的知识点与证据（证据截断 600 字）；输出必须是 JSON，只接受 7 个字段，`draftId`、知识点、证据、生成元数据由 C 赋值，模型无法伪造。
- 新增 `app/modules/grading_ai/llm_feedback.py`：`LLMFeedbackWriter` 生成评语；提示词只带评分点判定结果，**不含学生作答原文**；失败回退到 `default_feedback` 确定性模板（从 `GradingAIService` 抽成模块级函数）。
- 超时由平台网关控制；重试次数默认 2，仅针对可重试错误与输出不合格；出题重试耗尽抛 `ModelUnavailableError`，不悄悄回退 Mock。
- 异步适配：两个适配器同时提供 `agenerate()` / `awrite()`（事件循环内 await）与同步 `__call__`（事件循环内调用会显式报错），由调用方按上下文选择。
- 测试：新增 `tests/test_question_ai_llm.py` 9 项、`tests/test_grading_ai_llm.py` 6 项，全部用替身，不访问网络。全量 `uv run --locked pytest -q` 为 345 passed；`test_app`、`test_uvicorn` 共 3 项因 Windows 上 pytest 临时目录权限报错，与本次改动无关。
- 文档：`CONTRACTS.md` 新增 §10 模型接入（超时、重试、输出校验、失败处理、数据最小化、同步/异步）。
- 负责人确认（2026-12-15）：① 正式出题失败**不回退 Mock**，有限重试后仍失败就提示教师「本次出题失败，请重试或手动出题」，不返回看着成功、实际未按本次要求生成的题；Mock 只用于测试与明确标注的演示。② 评语可回退规则模板：分数本就由评分规则算出，模型只润色评语，模型挂了分数不变。③ 评语提示词是否带作答原文仍待确认（当前不带）。

## 2026-12-19 · A 模块真实 Milvus 适配

分支 `feature/python-milvus-adapter`，基线 `4776d74`，公共契约未修改：

- 对齐服务端锁定 `pymilvus==2.4.15`；Python 3.12 下补充兼容约束
  `setuptools>=70,<81` 以提供 `pkg_resources`。
- 新增 `PyMilvusClient`：通过官方 SDK 创建 Schema/HNSW collection、
  upsert、分页读取、统计、alias 管理和按课程过滤的向量搜索，异常映射为
  `DependencyUnavailableError`。
- 新增 `MilvusVectorIndex`，实现 `RetrievalIndex` 的
  build/update/rebuild/delete/validate/search。
- 保留 `MilvusIndexPublisher` 的 staging、校验、alias 切换、回滚和删除保护。
- `pymilvus` 受控延迟导入，阻止 SDK 自动调用 `dotenv.load_dotenv()` 污染
  应用环境。
- 新增真实集成测试和可选 `tests/integration/compose.milvus.yaml`；测试从
  `python-service/.env` 读取 `MILVUS_URI/USER/PASSWORD/DATABASE`，
  也支持 `TEST_MILVUS_*` 覆盖；密码不回显且不进入仓库。
- 已连接教学辅助系统外部 Milvus 2.4.15 完成真实验证：staging、写入、alias
  切换、回滚、向量搜索、删除和清理均通过。

验证：Milvus 单元测试 `9 passed`；真实 Milvus 集成 `2 passed`；
全量 `633 passed, 8 skipped`（8 项 PostgreSQL 未配置 `TEST_DATABASE_URL`）。

## 2026-12-16 · B 模块接口契约对齐

分支 `docs/python-knowledge-graph-interfaces`，基线 `f93c153`（`main`）。响应团队"接口契约对齐"要求，交付 B 模块的接口清单、Mock 样例与跨模块契约测试；未修改任何公共 Schema 或 A/C/D 代码。

- 新增 `python-service/docs/features/knowledge-graph/INTERFACES.md`：核心 Schema 与枚举、`KnowledgeGraphService` 全部公开方法的入参/必填/默认/返回、字段语义与 ID 来源、图谱版本与空值规则、异常与权限边界、A/B/C/D/Java/Agent 连接关系与映射、12 段 JSON 样例索引、12 项公共契约新增/调整提案（含兼容方案）、待确认清单。
- 新增 `python-service/docs/fixtures/knowledge-graph.json`：由真实 Service 生成（非手写），含 `aToB_documentChunk`、`bSourceReference`、`bToC_knowledgePoint`、`bToC_knowledgeRelation`、`bToC_matchResult`、`bToD_pathReport`、`bToD_subgraph`、`bToAgent_graphEvidence`、`bToFrontend_knowledgeGraphView`、`javaToB_updatePointCommand`、`bToJava_graphRevision` 共 11 段样例；生成器 `python-service/tests/knowledge_graph/interface_fixture.py` 可用 `python -m tests.knowledge_graph.interface_fixture` 重新生成。
- 新增 `python-service/tests/contract/test_knowledge_graph_interfaces.py`：27 项跨模块契约测试，覆盖样例与生成器一致性、A 公开/模块扩展 Chunk 被 B 消费、A 的 `RetrievalEvidence` 原样透传、B→C 字段与状态映射、B→D 关系投影/方向/先修归因链路、`CONTAINS` 缺口固定、Java 六类命令 JSON 形状、修订前后快照、Agent 方法与默认安全、前端视图字段、常见异常类型。
- `README.md`、`CONTRACTS.md` 增加指向 INTERFACES 的入口并更新测试状态说明；无功能代码改动。
- 对齐发现的差异（均未擅自改公共契约，建议见 INTERFACES.md §8）：① C 用 `kpId`/`chapterPath` 与另一套状态枚举，需映射（C 侧已实现，B 侧契约测试同步固定）；② D 的 `KnowledgeRelationInput.relationType` 只接受 `PREREQUISITE/RELATED/PARALLEL`，不接受 B 的 `CONTAINS`；③ D 的输入是 5 字段投影，B 的完整关系对象需投影后传入（`extra=forbid`）；④ 已用真实链路验证 B 的先修关系方向与 D 的 `LearningService` 先修归因一致（`possibleUpstreamCause=true`）；⑤ A 的扩展 Chunk 可直接交给 B，B 只读取公共字段；⑥ B 的 `find_evidence(retrieval_evidences=...)` 原样透传 A 的公开 `RetrievalEvidence`。
- 验证（本地 Python 3.14 + 同版本约束依赖，无 uv/3.12）：`tests/knowledge_graph` + 两个图谱契约测试文件共 214 项通过（本次新增 27 项）；全仓未跑（本机缺少 A 模块新依赖），以 CI 为准。
- 待负责人确认：知识点/关系 ID 规则冻结、B↔C 字段与状态枚举是否统一、D 是否消费 `CONTAINS` 及由谁做投影、公共 `python-data.md` 是否补充 B 扩展字段与 `GraphEvidence`/`KnowledgeGraphView`、HTTP 路由与异步任务归属、Neo4j 依赖与实例。

## 2026-12-14 · D 模块跨模块接口清单

- 新增[D 模块接口清单](../contracts/python-d-module-contract.md)，按接口对齐通知整理核心 Schema、两个 Service 的入参/返回、关键字段来源与空值规则、异常/权限边界、A/B/Java/Agent 连接关系和待确认项。明确它是现有实现的对齐稿，不是已冻结的公共 API。
- 将现有组卷与学情合成输入分别交给 D Service 实际执行，新增对应 JSON 输出样例；已在文档索引和 D 模块说明中建立入口。
- 当前工作仍在 `feature/python-paper-learning`；Java 正式候选题/作答字段、A 检索和 B 图谱公开 Service、教研阈值以及共同契约测试仍待各方确认。本轮未运行完整 pytest、未提交、未推送。

## 2026-12-21 · D 课程分析与知识点分值组卷

基于 e2fd60b 的 feature/python-paper-learning-contracts，覆盖 FR-PG 和 FR-LA。D 内部增加 Java 快照转换、A 检索与 B 先修查询编排、知识点分值与比例约束、独立复核和样例。未更改公共 Schema 或 HTTP 路由。教师端字段、作答补充信息与真实授权仍待确认。详见[D 接口清单](../contracts/python-d-module-contract.md)。

## 2026-12-21 · D 模块返回适配与异常处理

D 模块补充组卷 questionIds 和个人学情 report.full 返回转换，增加无解、空记录、数据越界和图谱变化验证。先修成环时整份报告暂停因果推断。详见[D 接口清单](../contracts/python-d-module-contract.md)。未新增公共路由，正式学生授权及教师约束仍待对接。


## D 模块 · 新版学生学情样例 · 2026-12-21

新增 D 内部学生学情读取入口，支持同卷多次考试、逐题得分与耗时、得分率和正确率分开显示。仅本地样例验证，未改公共接口或接入线上 Java。


## D 模块 · 新版个人学情与课程资料
基于 e2fd60b 本地工作区，java_analysis.py 增加 analyze_with_resources，使用已有课程工作流串联 B 图谱和 A 检索。补充多次考试、判分缺失、汇总不一致和权限测试，新增合成 JSON 与公共模型兼容审核稿。未变更公共接口。等待平台审核和真实联调。

## 2026-12-21 · D 教师智能组卷

基线 e2fd60b，本地分支 feature/python-paper-learning-contracts。新增 schemas/teacher_paper.py、api/teacher_paper.py、教师快照转换、合成夹具和 HTTP 测试，更新[公共契约](../contracts/java-python-five-operations.md#教师组卷扩展)。默认应用和学生模型未修改。已在本地独立进程验证，实际 Java 地址和服务授权仍需联调。

## 2026-12-24 · D 统一应用

个人分支快进到 3de3a20。按 EduAiPythonClient 配置增加教师组卷和学情分析可选路由、新版学生模型、分课程汇总及 HTTP 测试。默认开关关闭，旧学生组卷路径保留。[公共契约](../contracts/java-python-five-operations.md#教师组卷扩展)记录启动及兼容边界。待真实 Java 进程联调和服务权限配置。

## 2026-12-24 · D 与 Java 客户端联调

使用仓库 3de3a20 的 EduAiPythonClient 对本机统一服务完成 HTTP 验证。教师入口已对齐 EduAiService 整数分折算与零分归属，补充 4 个测试和公共契约。未改动 Java 源码。待测试环境验证真实题库、作答记录、认证与限流。

## 2026-12-27 · A1 教学资料 AI 整理

分支 `feature/material-parse`，基线 `3e66073`。公共 `MaterialRequest` / `MaterialResponse` 保持不变，新增独立路由但未修改默认应用装配：

- 在 `knowledge_engine/document/material.py` 实现教学资料整理服务，复用既有
  `clean_plain_text()` 和 `split_text_windows()` 完成清洗与分块。
- 正文空白、超过绝对上限、非教学资料、模型不可用和限流分别返回确定结果；
  长文本采用“前两个分块 + 中间省略提示 + 最后一个分块”的确定性摘录，不修改调用方原文。
- 通过平台 `ModelGateway` 调用模型，提示版本为 `material-parse-v1`；最多重试 2 次，
  严格校验 JSON、字段长度和 `keyPoints` 原文依据，不生成伪成功摘要。
- 新增 `api/v1/material.py`，直接返回 Java 五路契约字段；默认未装配，待负责人注册
  路由并接入正式模型 Provider。
- 新增[模块说明](../../python-service/docs/features/material-parse/README.md)与
  18 项服务/HTTP 测试，覆盖正常、多段中文、空白、超长、非教学、模型故障/超时和默认 404。

验证：A1 定向测试 `18 passed`；全量 `729 passed, 8 skipped`，
跳过项均为未配置 PostgreSQL 的集成测试；真实 Milvus 集成测试通过。
真实模型质量、Java/Vue 联调和原文成功保存策略仍待联调确认。

## 2026-12-24 · C 模块批量出题

分支 `feature/python-question-batch`，基线 `647bcd6`。补齐 `GenerationRequest.count` 一直未落地的缺口：以前要 5 道题只会静默返回 1 道。

- `app/modules/question_ai/service.py`：新增 `QuestionAIService.generate_many()`，按 `count` 逐条生成、逐条评估，并把同批已生成的草稿作为后续条目的查重候选；`count > 1` 时每条 `draftId` 追加 `-1`/`-2`… 保证唯一。`generate()` 现在只接受 `count == 1`，大于 1 抛 `ValueError`，不再静默只出一条。
- 同批内题干完全相同的情况现在会写入 `warnings`（以前只有语义相似才提示，精确重复没有警告）；`duplicate_check.exact_duplicate` 与 `exact_matched_question_ids` 本来就有。
- 测试：新增 `tests/test_question_ai_batch.py` 5 项。C 模块与契约测试 93 passed；全量 `uv run --locked pytest -q` 为 351 passed（`test_app`、`test_uvicorn` 3 项仍因 Windows 临时目录权限报错）。
- 文档：`CONTRACTS.md` §3.1 补 `generate_many`，§8「批量生成」一行改为“已实现同步批量，是否改由任务系统托管待确认”。
- 说明：本次基于本地分支（`main` 还停在 12-15 的 `ca68bd8`；`ghfast.top` 镜像和 GitHub 直连都失败，未能同步到 12-24 的 `31caa42`）。网络恢复后需再合一次 main。

## 2026-12-30 · C 组新任务：C1 `/paper/parse` 规则解析首版

任务书 `06-Python-C组.md` / `04_Python_C.docx`：C1「AI 读取题目」建议 C 组承接（**归属待负责人确认**）；C2 智能出题、C3 主观题评分建议、C4 联调随后。PR #44 已合并，main 为 `c108db3`。

分支 `feature/python-question-parse`（与 `c108db3` 同树）。先做不依赖确认答复的规则解析器（不接路由、不改公共契约）。

- 新增 `app/modules/question_ai/text_parsing.py`：`parse_paper(ParseRequest) -> ParseResponse`。支持多种题号、题型提示与结构推断（single/judge/short，另支持 multi，blank 暂按 short 并警告）、选项/答案/分值/知识点识别；保留 `rawText` 原文。
- 异常不静默丢题：缺答案、答案歧义/越界、缺选项、多个不一致答案、题号重复/不连续、无题号都会保留题目并写 `warnings`；空文本返回空题并警告；超过 `MAX_TEXT_CHARS=20000` 字符时不截断、返回空题+明确 warning。
- `confidences` 是规则完整度提示（非准确率），与 `questions` 逐题对齐；首版从 0.95 按缺项扣分，详见 PARSING.md。
- 测试：新增 `tests/test_question_ai_parse.py` 16 项，覆盖契约样例、多行单选、判断（含选项字母）、简答、三种题号混排、缺答案、歧义、缺选项、重复/不连续题号、空文本、超长、无题号、无法识别块、多答案冲突、多选、CRLF。parse 16 passed；与既有 C 测试、`test_ai_contracts` 合计 92 passed。
- 文档：新增 `python-service/docs/features/question-grading-ai/PARSING.md`（支持格式、置信度规则、16 组样例、待确认清单）。
- 未做：HTTP 路由 `/paper/parse` 还没注册（等 C1 归属与路由开关确认）；`inferMeta` 首版不参与推断；本地旧 venv 缺 main 新依赖，全量 pytest 尚未跑，以 CI 为准。

## 2027-01-01 · C1 确认归属：接入 `/paper/parse` 路由 + 多选误判修复

梁子豪确认（2026-12-31）：C1 由 C 组补齐 `/paper/parse` 路由和业务实现，按现有 Java 五路契约；`defaultPoint` 默认是 Java 传来的空字符串，`inferMeta` 传 true/false，现有公共模型保持不变、缺字段或 null 按现有校验处理。C2/C3 路径和 202/TaskAccepted 也已给出，但共享任务存储与查询入口由他统一协调，先不重复实现。

分支 `feature/python-parse-route`（接着已合并的 PR #51 的 `04d1c20`）。

- 新增 `app/api/paper_parse.py`：`POST /paper/parse`，顶层直出 `ParseResponse`（不套平台 Envelope），挂在 `platform_router` 上；`app/main.py` 的 `create_app()` 已 include 该 router（默认启用）。公共 Schema 未改。
- 多选误判修复：未标题型但答案含多个选项字母（`ABD`、`A、B、C`）时按 `multi` 而不是 `single`；题干标注“单选题”但答案为多字母时也改按 `multi` 并写 warning“请确认”。`A或B` 这类不确定写法仍按单选歧义交人工复核，不误改 multi。
- 测试：`tests/test_question_ai_parse.py` 16 → **18 项**（新增两个多选误判回归）；新增 `tests/test_question_ai_parse_http.py`（成功、缺失/null/类型 422、空文本 200+warning、未知字段按现有模型忽略、OpenAPI、X-Request-ID）。同步更新 `tests/contract/test_platform_responses.py`：默认 app 的 paths 增加 `/paper/parse`，其余 4 条建议路径仍 404。
- 验证：parse 18 passed；HTTP + platform contract 21 passed；parse + parse_http + C 模块 + 契约 + platform responses 合计 **115 passed**。本地 venv 缺 docx 等新依赖，跑 HTTP 相关测试时临时把 DSH 自带 site-packages 加进 `PYTHONPATH`（未改仓库依赖）；全量 pytest 仍以 CI 为准。
- 文档 `PARSING.md` 同步为路由已接入、18 组样例与已确认/仍假设清单。
- 待同步：main 已有 PR #50（material parse）与 PR #51 合并后的内容，本地分支尚未 fetch/merge；追加的两份 ledger 可能要与 main 解决冲突后再 push。C2/C3 未开始（等共享任务存储/查询入口约定）。
- CI 首跑（PR #52，`e476aad`）失败：`tests/test_uvicorn.py` 的 OpenAPI paths 集合断言仍只期望 `/health`、`/api/v1/info`（以及测试路由）。已同步把 `/paper/parse` 加进该断言；本地该测试受 Windows 临时目录 PermissionError 限制未能复跑，待 CI 验证。
