# 测试与评测账本

> 状态：历史测试账本，真实 Java 调用待联调 ｜ 更新：2026-12-09 ｜ 对象：Python 开发与验收人员

本文按批次保存实测结果、测试范围及未验证项。对应交付见[进度](python-progress.md)。

| 编号 | 测试目标 | 期望 | 实际/证据 |
|---|---|---|---|
| T-ENV-01 | Python 依赖从锁文件安装 | 可复现 | 项目 .venv 锁定同步通过；全新临时环境从本机 uv 缓存离线安装 24 个包并通过全量测试 |
| T-HEALTH-01 | 服务本地启动与健康检查 | 无模型依赖，返回健康 | 现有 tests/test_uvicorn.py 启动独立进程，以本机回环 HTTP 验证健康接口及 OpenAPI，通过 |
| T-API-01 | analysis 业务快照输入输出 | 正确字段与 report.full | 原文及合成请求/响应往返，空记录通过 |
| T-API-02 | paper/generate 输出 IDs | 唯一、候选内 | 候选内 ID 通过；重复/越界 ID 拒绝 |
| T-API-03 | paper/parse 候选、警告 | 字段对齐、非法答案不发布 | 题目、警告、原文及置信度往返；数组错位拒绝 |
| T-API-04 | material/parse | title/category/summary/keyPoints | 原文及合成快照往返；正文缺失、null 拒绝 |
| T-API-05 | graph/summarize | 只使用节点 ID | 节点 ID 归属及根节点可缺字段通过 |
| T-API-06 | 空值、错误输入及模型不可用 | 与实际合同兼容、诚实降级 | 缺省/null、空集合、畸形类型通过；模型不可用时的真实 Java 降级待联调 |
| T-INTEG-01 | Java 本地调用 Python | 端点请求与前端可见结果一致 | 待执行/需 Java 环境 |

说明：契约验证用合成数据，fake adapter 测试不能证明真实 LLM 效果；真实模型评测、500 候选组卷耗时、引用支持度、任务恢复与正式系统并发指标将在对应 TASK 中增加。

记录格式：日期｜commit｜环境｜测试数据/固定种子｜命令｜退出码｜通过/失败/跳过｜耗时｜证据与局限。

## TASK-000 · 2026-11-30 · c71bf7a

在已有 Python 3.12.15 环境运行 `uv run --locked pytest -q`，退出 0，19 通过、0 失败、0 跳过，1.66 秒。覆盖系统端点、配置、日志、异常、请求追踪和独立 Uvicorn 进程。另用 FastAPI TestClient 启动应用生命周期，读取五份合成请求逐一 POST，五次均为 404 / HTTP_ERROR；两个系统 GET 和 OpenAPI 均为 200。探针退出 0，TestClient 提示当前 httpx 后端将弃用。此项证明路由缺失。T-API-01 至 06 的业务契约及 T-INTEG-01 仍待验证。

## TASK-001 · 2026-11-30 · c71bf7a 工作树

| 验证对象 | 实际执行 | 结果 |
| --- | --- | --- |
| 项目环境 | 在 python-service/ 执行 `uv sync --locked`；核对解释器 sys.prefix 与 .venv 一致 | Python 3.12.15，uv 0.13.1，同步退出 0 |
| 干净环境 | UV_PROJECT_ENVIRONMENT 指向新建的临时目录，在本机缓存上执行 `uv sync --locked --offline`、`uv run --locked --offline pytest -q` | 安装 24 个包，36 通过、0 失败、0 跳过，1.88 秒，退出 0 |
| 对接说明原文 | 使用服务解释器读取第二节五个发往 8001 的 POST JSON 代码块及各自的下一个首选响应代码块，调用对应模型的 model_validate_json 与 model_dump_json 并比较解码后的 JSON | 5 个请求和 5 个响应往返一致；组卷、摘要引用范围校验通过，退出 0。只使用报文段落 |
| 服务内回归 | `uv run --locked pytest -q tests/test_ai_contracts.py`；`uv run --locked pytest -q` | 契约 17 项通过（0.03 秒），全量 36 项通过（1.61 秒），均 0 失败、0 跳过，退出 0 |
| 真实本机 HTTP | 分别以 8000 和 8001 运行 README 中的 Uvicorn 命令。用 httpx 请求 /health、/api/v1/info、/openapi.json、/docs，逐路 POST 合成请求 | 各端口四次 GET 均为 200，响应含 X-Request-ID；OpenAPI 只列两个系统 GET。各端口五次 POST 均为 404 / HTTP_ERROR。两进程均经 Ctrl-C 正常退出 |
| Java 端到端 | 当前分支 java-backend/ 只有占位文件，未取得可运行调用方与环境 | 未执行。HTTP 错误映射、超时、降级与业务输出质量均未验收 |

## TASK-002 · 2026-12-01 · c71bf7a 工作树

Python 3.12.15、uv 0.13.1。使用固定合成题库，在服务目录执行以下命令，退出码均为 0，测试均无失败或跳过。

| 验证命令 | 实测结果 |
|---|---|
| `uv run --locked --offline --no-sync pytest -q` | 开发前 36 项通过（1.47 秒），开发后 45 项通过（1.45 秒） |
| `uv run --locked --offline --no-sync pytest -q tests/test_candidate_validation.py` | 9 项通过（0.03 秒）。覆盖顺序与深拷贝隔离、空库、空 ID、同 ID 重复与冲突、诊断可复现及输出 ID 范围 |
| `uv run --locked --offline --no-sync pytest -q tests/test_ai_contracts.py` | 17 项通过（0.02 秒），覆盖全部五路 DTO |

开发前后完整 OpenAPI 的 SHA-256 一致，仅含两个系统 GET。用例、比较方法与摘要见 [TASK-002 回执](../team/tasks/TASK-002.md)。此次验收范围为本地输入校验，Java HTTP 联调和实际组卷约束、性能各待后续验证。

## PLATFORM-002-BATCH-1 · 2026-12-01 · c71bf7a 工作树

在 `python-service/` 使用 Python 3.12.15、uv 0.13.1、合成资源和测试专用身份替身。以下命令退出码均为 0。

| 实际命令或方法 | 结果与覆盖 |
|---|---|
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider` | 前 45 passed（1.59 秒），后 71 passed（1.72 秒），均 0 失败、0 跳过 |
| `PYTHONDONTWRITEBYTECODE=1 uv run --locked --offline --no-sync pytest -q -p no:cacheprovider` | 71 passed（1.61 秒），复核相同锁定环境 |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_ai_contracts.py tests/test_candidate_validation.py` | 28 passed（0.04 秒），其中五路 DTO 17 项，候选快照 11 项 |
| 新增测试分组（计入全量） | Contract 11 项覆盖分页、错误结构、必填/可空、别名、UTC、证据溯源及八类事件；身份 3 项覆盖不可变字段、过期/伪造、委托范围与当前授权；响应 10 项覆盖服务异常分类、安全错误、头体 ID 及新旧渲染；快照新增 2 项 |
| 生产入口与 OpenAPI | 使用 `hashlib.sha256(json.dumps(create_app().openapi(), sort_keys=True).encode()).hexdigest()`，前后同为 `658ea7ce80a119605383d829bc210878f2c792c2d02fab717b41563cabe16e87`。路径仅 `GET /health`、`GET /api/v1/info`。全量套件的独立 Uvicorn 进程实际验证两路 GET、OpenAPI 与 Swagger UI，含脱敏和配置错误回归 |

新平台操作仅在独立测试应用内装配。Java 认证与资源策略尚无生产实现，未执行双端联调；TaskEvent 覆盖数据，不含 SSE 投递与恢复验证。完整文件清单见[本批任务卡](../team/tasks/PLATFORM-002-BATCH-1.md)。

2026-12-01 中文注释补充后，14 个 Python 文件在编辑前后按路径排序所得的 AST 摘要一致。在服务目录执行 `PYTHONDONTWRITEBYTECODE=1 uv run --locked --offline --no-sync pytest -q -p no:cacheprovider`，退出码 0，71 项通过（1.86 秒）。

## 2026-12-02 公共工程底座交付验收

基线为本地 `dev/python-request-tracing` 的 `e6e598a`。修改前在服务目录执行 `uv run --locked pytest -q`，71 项通过。最终将当前服务的可交付文件复制到临时目录，排除已有虚拟环境、真实配置、缓存和原有未跟踪指南。使用新建虚拟环境和空的 uv 包缓存，从锁文件重新下载安装，在同一副本中验收。以下分组是全量测试的子集。

| 实际执行 | 结果 |
| --- | --- |
| `uv --version`、`uv python install`、`uv sync --locked` | uv 0.13.1，选择本机已有 CPython 3.12.15，新环境安装 24 个锁定包 |
| `uv run --locked pytest -q` | 84 passed，1.93 秒 |
| `uv run --locked pytest -q tests/contract tests/test_ai_contracts.py` | 41 passed，覆盖公共数据、授权、平台响应、五路报文 |
| `uv run --locked pytest -q tests/test_service_integration.py` | 13 passed，覆盖纯 Service 与 HTTP 注入、上下文关联、模型超时取消、错误分类、异常输出、Java 快照作用域与复制 |
| `uv run --locked pytest -q tests/test_uvicorn.py` | 3 passed，含两种真实服务启动方式、HTTP 请求、日志脱敏和非法配置退出 |
| `uv run --locked pytest -q tests/test_app.py` | 16 passed，含并发追踪、异常、公共错误契约与配置优先级 |
| 独立运行 `python -m uvicorn app.main:app --host 127.0.0.1 --port 0 --no-access-log`，用 httpx 发送四次 GET | `/health`、`/api/v1/info`、`/openapi.json`、`/docs` 均为 200，响应回传同一指定 ID。验证健康值、版本、Swagger HTML 与 OpenAPI 的两个系统操作，随后正常关停 |
| 对实际 HTTP 返回的完整 OpenAPI 排序编码后计算 SHA-256 | `658ea7ce80a119605383d829bc210878f2c792c2d02fab717b41563cabe16e87`，与第一批验收记录一致 |
| `actionlint .github/workflows/python-service.yml` | actionlint 1.7.7，本地退出 0；未触发远端 GitHub Actions |
| `git check-ignore` 与 `git ls-files` | 个人目录、.env、.env.local、虚拟环境、示例私钥路径被忽略；.env.example 已跟踪 |

测试使用合成数据，无模型 Key、数据库或 Java 服务。当前证据覆盖 Python 本地开发与真实进程 HTTP，远端 CI、Java 消费者、真实模型输出质量及生产运行待各自联调。

## 2026-12-06 · Document 边界修正（未提交）

工作树为 `feature/python-document-rag`，基线提交 `a9f672e`，代码尚未提交。测试使用合成 TXT、Markdown、DOCX、PPTX 数据，不包含真实教学文件、PDF、数据库或 Java 服务。

| 实际命令 | 结果与覆盖 |
| --- | --- |
| `python -m uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | 183 passed，1.40 秒，0 失败；排除已知 Windows Uvicorn 关闭断言 |
| Markdown 围栏与处理链路测试 | 24 passed；覆盖嵌套、不同 marker、短关闭线、缩进、未关闭围栏和围栏内空行 |
| DOCX/PPTX/契约测试 | 12 passed；覆盖递增来源序号、表格/形状 metadata、合并单元格去重、组合形状 `shapePath` 和空备注框 |
| Service/授权测试 | 15 passed；覆盖直接字节和资源读取授权、非法分页公共异常 |
| 保守文本清洗测试 | 6 passed；覆盖控制字符、NBSP、零宽空格、普通空白、列表缩进和围栏代码保持，并证明重复段落不会被擅自删除 |
| 转换适配器测试 | 4 passed；覆盖注入转换器、缺失转换器公共错误、依赖失败透传和转换器业务标识保护 |
| 公共错误映射测试 | 5 passed；覆盖空文档、编码错误、不支持格式、旧格式待转换和损坏 DOCX，均映射为 `ValidationError` |
| MinerU Settings 与 Registry | 4 passed；覆盖 Key 脱敏、非法档位、PDF/PPTX/图片格式选择和缺少 Key 的装配失败 |
| MinerUCloudClient | 6 passed；覆盖临时文件、官方 Parser 参数、空文件、API 认证、限流/依赖错误和文档错误归一化 |
| MinerUAdapter | 9 passed；覆盖 PDF、DOCX、PPTX、图片、标题、InlineSpan、表格、演讲备注、页码、bbox、原始 JSON 保留、Service 注入和旧版 Office 路由 |
| MinerU 真实云端冒烟 | PDF、DOCX、PPTX、PNG 均成功。PDF：2 页/4 Chunk；DOCX：标题层级和表格；PPTX：单页/3 Chunk，演讲备注保留；PNG：OCR 两段文本并保留 bbox。未提交 Key，真实教学文件仍未验证 |
| 本地脱敏真实样例 | 7/7 成功：JPG 1 页/14 Chunk；扫描 PDF 2 页/24 Chunk；普通 PDF 15 页/54 Chunk 且含 10 个公式块；旧 DOC 1 页/2 Chunk；旧 PPT 2 页/3 Chunk；DOCX 23 Chunk；PPTX 12 页/147 Chunk 且 36 个备注块。原始 JSON 与 summary 仅保存在 `.codex-local`，未进入 Git |

本轮没有真实文件解析成功率、PDF 页码、正式存储、版本失效、Task/Worker/HTTP 或检索效果证据。Ruff 当前不在锁定运行环境中，未执行静态检查；不得据此宣称静态检查通过。

## 2026-12-07 · Document 清洗与 Chunk Set 多版本（未提交）

工作树为 `feature/python-document-rag`，HEAD 仍为 `a9f672e`。本轮新增测试覆盖清洗决策、OCR 重试、标题/章节人工检查、Chunk Set 公共契约、多版本并存、单 Active、激活、回滚和幂等。

| 实际命令 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `198 passed in 2.15s`，0 失败 |
| `uv run --locked pytest -q` | `199 passed, 2 failed in 4.84s`；失败均在既有 `test_uvicorn.py` 的 Windows 关闭日志断言 |
| 清洗专项测试 | 22 passed；覆盖控制字符、NBSP、零宽字符、代码围栏、列表缩进、同页 bbox 去重、跨页/近似重复保留、页眉页脚 60%/3 页阈值、页码审计、OCR 重试和乱码人工检查 |
| Chunk Set/契约专项测试 | 30 passed；覆盖配置变化产生新 Set/Chunk ID、文档 ID 稳定、`chunkerVersion` 与 `chunkConfigHash` 分离、同配置幂等、单 Active、激活、回滚和历史查询 |

密钥与仓库边界复核：`python-service/.env` 由 `.gitignore` 忽略且未被 Git 跟踪；`MINERU_API_KEY` 和 `MINERU_API_URL` 已在本地 `.env` 配置。仓库候选扫描只命中 `.env.example` 与人读文档中的变量名/说明，未发现真实 Key 进入可提交文件。值为检查输出经脱敏，未打印真实 Key。

本轮没有执行真实向量化、Milvus/其它索引验证、PostgreSQL 事务、Java 管理接口或正式 HTTP 验收。Ruff 仍不在锁定环境中，未宣称静态检查通过。

## 2026-12-07 · 切分语义与公共 bbox 溯源（未提交）

| 实际命令 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `207 passed in 1.57s`，0 失败 |
| `uv run --locked pytest -q` | `208 passed, 2 failed in 3.66s`；失败仍为既有 Windows Uvicorn 关闭日志断言 |
| 切分/bbox/契约专项 | 43 passed；覆盖精确 overlap、短尾合并、`min_chars`、小数、缩写、无空格公式、无损字符切分、MinerU bbox 写入 `SourceLocator`、非有限坐标丢弃、Office bbox 为 null 和 JSON 往返 |

`max_chars` 的“优先上限，仅末段合并可超限”已由实现和测试固定；本日后续批次已将其冻结为 A 侧实现基线。当前没有新增依赖、数据库或外部调用。

## 2026-12-07 · SQLAlchemy Document 持久化（未提交）

新增依赖：`sqlalchemy[asyncio]`、`asyncpg`、`alembic`；测试组仅新增 `aiosqlite`。业务问题是 Document 重启后仍须保留解析产物、Raw Artifact、清洗报告、多版本 Chunk Set 和 Active 指针；直接手写 SQL 仍需迁移框架且更易漏掉复合约束，因此采用 SQLAlchemy + Alembic。

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `214 passed, 1 skipped`，0 失败 |
| `uv run --locked pytest -q` | `215 passed, 1 skipped, 2 failed`；失败仍为既有 Windows Uvicorn 关闭断言 |
| SQL 仓储/迁移专项 | 文件 SQLite 重启读取、Raw Artifact 与清洗报告、tenant 隔离、同版本冲突、多 Set、单 Active、激活和回滚通过 |
| `alembic upgrade head`（临时 SQLite） | 执行成功，创建四张 Document 表 |
| `alembic downgrade base` + 再次升级 | 由迁移测试验证通过 |
| `alembic check` | `No new upgrade operations detected` |
| `alembic upgrade head --sql`（PostgreSQL 方言） | 成功生成含 JSONB、复合外键和 `WHERE status = 'ACTIVE'` 部分唯一索引的 DDL |
| PostgreSQL 集成测试 | 当前 1 skipped；设置 `TEST_DATABASE_URL` 后执行保存和读取 |

当前没有 PostgreSQL 客户端或容器运行时，`127.0.0.1:5432` 未监听，因此不能宣称真实 PostgreSQL 读写通过。`DATABASE_URL` 与 `TEST_DATABASE_URL` 都应由本地环境提供，真实值不进入 Git。

## 2026-12-07 · Retrieval BM25 最小闭环（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_retrieval_service.py` | 7 passed；覆盖中文 BM25、Top-K、资源授权过滤、课程拒绝、来源证据和索引删除/重建 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `221 passed, 1 skipped` |
| `uv run --locked pytest -q` | `222 passed, 1 skipped, 2 failed`；失败仍为既有 Windows Uvicorn 关闭断言 |

当前 Retrieval 只验证确定性 BM25 基线和公共证据契约，没有 Embedding、Milvus、混合召回、RRF、Rerank 或检索质量评测结论。

## 2026-12-07 · Document 任务入口与资源版本失效（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_ingestion_tasks.py` | 6 passed；覆盖提交、执行、幂等冲突、完成后复用、撤权失败和跨 tenant principal 拒绝 |
| 资源版本失效与迁移专项 | 3 passed；覆盖内存/SQL 失效过滤和 SQLite 迁移往返 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `229 passed, 1 skipped` |
| `uv run --locked pytest -q` | `230 passed, 1 skipped, 2 failed`；失败仍为既有 Windows Uvicorn 关闭断言 |

当前任务存储仍为进程内实现，真实 Task/Outbox、Worker、HTTP 202、SSE、Java 生命周期通知和对账尚未完成。

## 2026-12-07 · Document SQL Task/Outbox（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_sqlalchemy_task_store.py` | 4 passed；覆盖重启恢复、幂等唯一约束、状态更新和 Outbox 发布 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `233 passed, 1 skipped` |
| `uv run --locked pytest -q` | `234 passed, 1 skipped, 2 failed`；失败仍为既有 Windows Uvicorn 关闭断言 |

Outbox Dispatcher、Worker 消费、HTTP 202、任务查询和 SSE 尚未实现。

## 2026-12-07 · Document Outbox Dispatcher（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_sqlalchemy_task_store.py` | 8 passed；覆盖任务/Outbox 持久化、原子领取、租约过期、重启恢复、成功发布和失败释放 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `237 passed, 1 skipped` |
| `uv run --locked pytest -q` | `238 passed, 1 skipped, 2 failed`；失败仍为既有 Windows Uvicorn 关闭断言 |

Dispatcher 当前使用可注入 Publisher；Worker 消费、HTTP 202、状态查询和 SSE 尚未实现。

## 2026-12-07 · Document Worker、HTTP/SSE 与 E2E（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_sqlalchemy_task_store.py tests/test_document_ingestion_tasks.py tests/test_document_worker.py tests/test_document_http.py tests/test_app.py` | `58 passed`；覆盖原子任务领取、长任务续租、租约恢复、旧 claim 拒绝、重复/并发消息、并发幂等、完成后再撤权、临时/永久失败、202、状态查询、SSE 重放和 opt-in 路由 |
| `uv run --locked pytest -q tests/test_document_chunk_set_service.py tests/test_document_query_access.py` | `4 passed`；覆盖 Chunk Set 列表、激活、回滚及读/管理权限拒绝 |
| `uv run --locked pytest -q tests/e2e/test_document_ingestion.py` | `1 passed`；HTTP 202 → Outbox Dispatcher → Worker → 状态 → SSE → SQLite Document/Chunk |
| 临时 SQLite `alembic upgrade head` → `alembic check` → `downgrade base` → `upgrade head` | 全部成功；迁移链到 `0005_document_task_events`，无漂移，临时库已清理 |
| PostgreSQL 方言 `alembic upgrade head --sql` | 成功生成包含任务 claim/lease 与 `document_task_events` 的离线 DDL |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `267 passed, 1 skipped`，0 失败 |
| `uv run --locked pytest -q` | `268 passed, 1 skipped, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

跳过项仍为需要 `TEST_DATABASE_URL` 的真实 PostgreSQL 集成。任务重试当前采用“回到 QUEUED + attempt 上限”，退避间隔、死信和 Taskiq/RabbitMQ 投递仍待确定。SSE 从数据库事件表轮询重放，不代表 RabbitMQ、Taskiq 或正式 Java 流式转发已经接通。

## 2026-12-08 · Document 资源版本生命周期（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_lifecycle_service.py tests/test_document_repository.py tests/test_document_sqlalchemy_repository.py -k 'lifecycle or resource_version'` | `6 passed`；覆盖授权、新版本生效、旧版本 SUPERSEDED、REVOKED/DELETED 停止查询 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `273 passed, 1 skipped`，0 失败 |
| `uv run --locked pytest -q` | `274 passed, 1 skipped, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

当前只验证 Python 侧生命周期接口和状态过滤。Java 事件协议、通知重试、撤权同步和定时对账仍未联调。

## 2026-12-08 · Document 独立运行示例（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_example.py` | `1 passed`；通过子进程运行 Document-only 示例并校验输出 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | `274 passed, 1 skipped`，0 失败 |
| `uv run --locked pytest -q` | `275 passed, 1 skipped, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

## 2026-12-08 · 真实 PostgreSQL 集成验收（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/integration/test_document_repository_postgres.py` | `6 passed`；覆盖迁移后保存/重启读取、并发幂等、版本失效、tenant 隔离、Task claim 重启恢复 |
| PostgreSQL `alembic downgrade base` → `upgrade head` → `check` | 全部成功；无模型漂移 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `280 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `281 passed, 2 failed`；无跳过，两个失败仍为既有 Windows Uvicorn 关闭断言 |

真实 PostgreSQL 验收发现并修复了并发相同保存的幂等问题：唯一约束冲突后现会重新读取已有结果，确认内容一致后幂等返回，不再误报 `CONFLICT`。测试库连接和密码仅保存在本地忽略文件。

## 2026-12-08 · Document 固定合成二进制夹具（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_fixture_manifest.py` | `3 passed`；覆盖固定 PDF/PNG/损坏 PDF、哈希、签名、页数、PNG 尺寸和 MinerU 边界 |
| `uv run --locked pytest -q tests/test_document_access.py` | `6 passed`；包含 tenant 缺失时在读取/解析前拒绝 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `285 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `286 passed, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

固定二进制以 Base64 保存，源文件、长度和 SHA-256 都可由清单复核；真实脱敏二进制夹具仍需负责人确认来源与授权。

## 2026-12-08 · Document Mock Resource Provider（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_mock_source.py` | `4 passed`；覆盖注册资源、固定 PDF/PNG、未知资源和授权拒绝时零读取 |
| `uv run --locked pytest -q tests/test_document_example.py tests/test_document_mock_source.py` | `5 passed`；独立示例使用共享 Mock Reader |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `289 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `290 passed, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

## 2026-12-08 · Document 计划与验收状态同步（未提交）

本批仅修改实施计划、验收矩阵和模块使用说明：

- 已完成步骤按现有代码和测试证据勾选。
- 未完成项继续保持未完成。
- 原 pypdf 与 LibreOffice 路线标注为被负责人 MinerU 决策替代。
- 功能代码、依赖和测试数量未变化。

## 2026-12-08 · Document Task Store 一致性与 PostgreSQL 冲突补强（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_task_store_contract.py tests/test_document_ingestion_tasks.py tests/test_document_worker.py` | `19 passed`；统一 tenant、幂等键、claim token、租约和 result_ref 输入契约 |
| `uv run --locked pytest -q tests/integration/test_document_repository_postgres.py` | `8 passed`；新增同版本不同内容并发冲突和字符串/整数版本隔离 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `294 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `295 passed, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

## 2026-12-08 · SourceReference 公共契约（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_source_reference_contract.py` | `3 passed`；覆盖 DocumentChunk/RetrievalEvidence 自动派生、序列化和不一致拒绝 |
| `uv run --locked pytest -q tests/contract tests/test_document_contract.py tests/test_retrieval_service.py tests/test_retrieval_hybrid.py tests/test_retrieval_activation.py tests/test_retrieval_source.py tests/evaluation/test_retrieval_evaluation.py` | `51 passed`；B/C/D 相关消费者契约继续通过 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `319 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `320 passed, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

## 2026-12-08 · Chunk Set 显式激活与指定版本读取（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_repository.py tests/test_document_sqlalchemy_repository.py tests/test_document_chunk_set_service.py tests/test_document_query_access.py tests/e2e/test_document_ingestion.py` | `21 passed`；覆盖保存后保持 `READY`、无 Active 默认查询失败、按指定 `chunkSetId` 读取、显式激活和回滚 |
| `uv run --locked pytest -q tests/integration/test_document_repository_postgres.py tests/test_document_example.py tests/test_document_service.py tests/test_document_service_formats.py` | `17 passed`；真实 PostgreSQL、独立示例和格式服务均显式激活后查询 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `319 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `320 passed, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

`maxChars` 的 A 侧实现语义已冻结为“优先上限，仅末段为满足 `minChars` 可超限”。公共 `SourceReference`、`chunkSetId` 和 `chunkConfigHash` 仍待负责人最终审核；本轮未修改 B/C/D、Java 或正式索引实现。

## 2026-12-08 · Document A 模块组合入口（未提交）

| 实际命令/验证 | 结果与覆盖 |
| --- | --- |
| `uv run --locked pytest -q tests/test_document_composition.py` | `2 passed`；覆盖内存依赖装配、SQL Repository/Task Store 自动装配和实际服务调用 |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py`（配置 `TEST_DATABASE_URL`） | `321 passed`；无跳过 |
| `uv run --locked pytest -q`（配置 `TEST_DATABASE_URL`） | `322 passed, 2 failed`；两个失败仍为既有 Windows Uvicorn 关闭断言 |

组合入口仅属于 A 的 Document 模块，不注册全局 FastAPI 路由，不读取 Java/MinIO，不接入正式消息代理。

## D 模块首版 · 2026-12-06 · feature/python-paper-learning

环境：Windows，CPython 3.12.14，uv 0.12.5，仓库 `uv.lock`。使用合成题目、作答、图谱关系和推荐快照；没有连接 Java、A/B 服务或真实学生数据。

| 验证命令 | 结果 |
|---|---|
| `uv run --locked pytest -q tests/test_paper_generation.py tests/test_learning_analytics.py` | 17 passed，0 failed，0.07 秒。覆盖硬约束、缺题/无解/预算诊断、重复 ID、小数分值、套卷差异、500 候选 ≤10 秒、掌握度/趋势/薄弱点溯源、样本缺失、先修关系状态、资源证据溯源及练习范围 |
| `uv run --locked pytest -q` | 303 passed，2 failed，约 6.9 秒。两项均为既有 `tests/test_uvicorn.py`，失败点是 Windows 子进程终止后日志缺少 `Application shutdown complete`；业务模块、公共契约和其他测试通过。需要单独判断该环境下的关闭时序，不将其记作 D 模块回归 |
| `git diff --check` | 通过；最终文件清单与状态待交付前复核 |

性能测试仅在一个固定的 500 候选、20 题、等分值合成场景执行，断言低于 10 秒；有限 DFS 遇到难解场景可耗尽节点预算，并诚实返回“未找到解”而不保证数学不可行。掌握度计算的默认阈值 0.60 和最少 3 个样本是可配置基线，待教研确认；资源与练习建议需由真实上游按知识点提供证据。HTTP/OpenAPI 未变更，Java 双端契约未联调。

## D 模块补充 · 2026-12-07

| 验证命令 | 结果 |
|---|---|
| `uv run --locked pytest -q tests/test_learning_analytics.py tests/test_paper_generation.py` | 17 passed，0 failed，0.07 秒；增加已确认先修顺序进入学习计划的断言 |
| `uv run --locked pytest -q` | 303 passed，2 failed，6.78 秒。失败仍为既有 `tests/test_uvicorn.py` 两个关闭日志断言；LearningPlan 和其他模块测试通过 |

全量测试在补充 LearningPlan 后待再次执行。

2026-12-07 追加边界回归后，在 Python 3.12.14 / uv 0.12.5 环境复跑：`uv run --locked pytest -q tests/test_learning_analytics.py tests/test_paper_generation.py` 为 20 passed（0.10 秒）；`uv run --locked pytest -q` 为 306 passed、2 failed（6.10 秒）。两项失败仍是既有 Uvicorn Windows 子进程退出后缺少 shutdown complete 日志断言。

### 合成夹具与调用准备 · 2026-12-07

新增 `tests/fixtures/paper_learning/paper_generation.json`、`learning_analysis.json`，分别覆盖候选集与组卷约束，以及作答、先修关系、检索证据和练习候选。模块文档增加 Java/前端接入字段映射、调用边界和未冻结契约说明。

| 验证命令 | 结果 |
|---|---|
| `uv run --locked pytest -q --durations=5 tests/test_paper_generation.py tests/test_learning_analytics.py` | 22 passed，0 failed；pytest 显示最慢 5 项均低于 0.005 秒，包含固定 500 候选场景 |
| `uv run --locked pytest -q` | 308 passed，2 failed，6.38 秒；仍为既有 Windows Uvicorn 子进程关闭日志断言 |

### Windows 关闭日志问题复核 · 2026-12-07

定位到 `tests/test_uvicorn.py` 在 Windows 使用 `Popen.terminate()`，会调用强制进程终止，Uvicorn 来不及执行 lifespan shutdown，因此日志缺少 `Application shutdown complete`。测试现改为创建独立进程组并发送 `CTRL_BREAK_EVENT`；非 Windows 仍使用原终止方式。一次受限环境运行无法启动回环服务，改在正常 Windows 权限下验证：`uv run --locked pytest -q tests/test_uvicorn.py` 为 3 passed（2.38 秒），`uv run --locked pytest -q` 为 312 passed（6.21 秒）。因此这两项关闭日志失败已解决；服务生产代码、接口和依赖未改。

组卷另增加 500 道混合候选及双套卷重合率场景。`uv run --locked pytest -q tests/test_learning_analytics.py tests/test_paper_generation.py` 为 24 passed；全量测试 312 passed。测试和性能均使用固定合成输入，不代表与 Java/A/B 的真实联调结果。
## 2026-12-08 · Python 本地镜像 · 9af6e73 工作树

使用 Docker Desktop Linux 引擎 29.9.2 验收。在 WSL 通过 `docker.exe --context desktop-linux` 调用本地引擎。首次获取 Docker Hub 授权超时，从 Google 公共缓存预拉取与 Docker Hub 摘要一致的 Linux/amd64 基础镜像后构建成功。

| 验证 | 实际结果 |
| --- | --- |
| 在 `python-service/` 运行 `docker.exe --context desktop-linux build --progress=plain -t teaching-aid-python-service:local .` | 退出 0。构建阶段以 uv 0.13.1 执行 `uv sync --locked --no-dev --no-cache`，安装 16 个生产包 |
| Docker 构建上下文探针 | 6 个预期文件进入上下文，23 个模拟环境文件、密钥、缓存及开发文件均被排除 |
| `docker create`、`docker start`、`docker inspect`、`docker exec` | 发布 `127.0.0.1:8000:8000`，状态为 `healthy`。容器使用 Python 3.12.16 和 UID/GID `10001:10001`。核实运行镜像中没有 uv、pytest、httpx 或本地配置 |
| `curl --fail` 检查 `/health`、`/api/v1/info`、`/openapi.json`、`/docs` | 全部 HTTP 200。健康值为 `ok`，环境为 `production`，OpenAPI 包含两个系统操作 |
| `docker logs`、`docker stop`、`docker rm` | 捕获启动、关联请求访问和停机日志。退出码 0，测试容器已清理 |
| `uv sync --locked`、`uv run --locked pytest -q` | 宿主 Python 3.12.15、uv 0.13.1，两条命令均退出 0。84 项通过，耗时 1.68 秒 |

## 2026-12-08 · Python 镜像发布工作流 · 5c2862e 工作树

| 验证 | 实际结果 |
| --- | --- |
| `actionlint .github/workflows/python-image.yml .github/workflows/python-service.yml` | actionlint 1.7.12，两份工作流均通过 |
| 工作流静态核对 | 15 个触发场景通过配置核对。4 个 Action 的完整 SHA 均与官方版本标签一致，镜像名、两个标签、GHCR 凭据引用、作业权限和 `type=gha` 缓存配置符合要求 |
| `docker buildx build --load --platform linux/amd64 -f python-service/Dockerfile ./python-service` | 在 Docker Desktop Linux 引擎上成功构建本地验证镜像，核对了源码与提交 OCI 标签 |
| 容器与回归 | 健康状态为 `healthy`，`/health`、`/api/v1/info`、`/openapi.json`、`/docs` 均为 HTTP 200。`uv sync --locked` 与 `uv run --locked pytest -q` 退出 0，全量 288 项通过 |

GitHub Actions 发布尚未执行。包级写权限、GitHub Actions 缓存与远程镜像标签以 `main` 首次运行结果为准。

## 2026-12-09 · Python 服务自动部署

开发分支 `dev/python-request-tracing`，基线 `a55d3f0`。容器测试使用本机 Docker Engine 29.9.2、Compose 2.40.3、临时 Compose 项目、测试镜像和临时 Ed25519 密钥。端口仅绑定本机回环。

| 验证 | 结果 |
| --- | --- |
| 锁定环境与 pytest | `uv sync --locked` 和 `uv run --locked pytest -q` 成功，288 项通过 |
| YAML、Action 配置与 Shell | PyYAML 验证三个 workflow 和 Compose，`bash -n` 与 ShellCheck 通过。actionlint 1.7.12 尚未识别 GitHub 当前文档中的 `concurrency.queue`，定向忽略这一条后通过。sudoers 示例通过 sudo.ws 的 `visudo.ws -c -f` 语法检查 |
| Compose 配置 | 2.40.3 用完整 SHA 正常渲染，容器名、回环端口、restart、init 与 pull policy 符合要求，缺少版本变量时拒绝配置 |
| 安装与失败输入 | 拒绝缺失、短或大写 SHA、无效目录名、缺文件、错误 gzip、篡改校验和、与审核副本不同的脚本、缺失镜像、错误 Compose 项目或服务和工作目录、无效的版本记录和重复部署锁 |
| 本机真实换版 | 成功核验签名、导入归档并更新原 Compose 服务。基础配置的文件摘要与服务环境值保持一致。换版后 `/health`、`/api/v1/info`、`/openapi.json` 和 `/docs` 返回 HTTP 200 |
| 回滚 | 真实候选镜像 `unhealthy`、容器 `healthy` 但宿主收到 HTTP 302，以及注入 Compose 启动错误三种情况均恢复至上一版本。脚本返回非零，回滚后再次校验 Docker 健康、HTTP 与版本记录。另验证管理员按本地 SHA 手动回滚，运行中没有自动清理镜像 |

生产 SSH/SCP、`hit` 的实际 Docker 或 sudo 权限、GitHub Actions 新链路和服务器端真实切换未执行。首次上线步骤见[部署手册](python-deployment.md)。

## 2026-12-10 · Deploy Python 签名失败回归

在 [Deploy Python #1](https://github.com/nanxun00/TeachingAidSystem/actions/runs/48538103861/job/149122787215) 中，签名步骤在发起 SSH 之前退出。用 OpenSSH 10.2p1 和临时密钥验证，`id_deploy` 存在且权限为 `0600` 时，CRLF、BOM、无效内容或没有配套公钥的 RSA PEM 均可复现原错误。生产 Secret 的具体格式未核实。

| 验证 | 结果 |
| --- | --- |
| 部署回归 | `bash .github/scripts/test-deploy-python.sh` 的 10 项用例通过，覆盖换行、BOM、RSA PEM、无效或加密密钥、签名身份、上传与 sudo 参数及临时目录清理 |
| 回环集成 | 隔离容器中通过真实 SSH、SCP/SFTP、现有服务器脚本的验签与哈希校验以及 `sudo -n` 参数规则。错误验签公钥和不匹配的 SSH 主机密钥均被拒绝。镜像导入、Compose 和 HTTP 探活使用替身 |
| Python 测试 | `uv run --locked pytest -q` 通过，299 项 |
| 静态检查 | `bash -n` 和 ShellCheck 通过。actionlint 1.7.12 仅定向忽略已有的 `concurrency.queue` 解析差异，其余检查通过 |

## 2026-12-15 · A 模块契约内部化回归

公共模型恢复为 `main` 原样，A 扩展字段迁入
`app/modules/knowledge_engine/schemas.py`，通过 A 模块的
`list_chunk_details` 和 `search_detailed` 提供。

| 验证 | 结果 |
|---|---|
| `uv run --locked pytest -q` | 611 passed，8 skipped，16.31 秒 |
| A 模块定向测试 | 覆盖公共查询不泄露扩展字段、明细接口、通道命中、类型化过滤及 JSON 往返 |
| B/C/D 测试 | 未修改 B/C/D 代码与测试，原契约测试全部通过 |

## 2026-12-19 · A 模块真实 Milvus 适配回归

公共契约未修改。新增 PyMilvus 2.4.15 客户端、MilvusVectorIndex、真实 Milvus
集成测试和可选测试 Compose 文件。

| 验证 | 结果 |
|---|---|
| Milvus 单元测试 | `9 passed`；真实 SDK Schema/HNSW 参数与防 `.env` 污染回归通过 |
| 真实 Milvus 2.4.15 集成测试 | `2 passed`，18.57 秒；覆盖 staging、alias 切换、回滚、向量搜索、删除和测试数据清理 |
| `uv run --locked pytest -q` | 633 passed，8 skipped，42.44 秒 |
| 跳过原因 | 8 项 PostgreSQL 集成未配置 `TEST_DATABASE_URL`；Milvus 真实测试已执行，不再跳过 |
| 环境安全 | 地址、用户名、密码和数据库名仅从已被 Git 忽略的 `.env` 读取，测试未输出密码 |

## 2026-12-27 · A1 教学资料 AI 整理回归

基线 `3e66073`，使用仓库现有 Python 3.12 虚拟环境；模型使用离线替身，不访问外部服务。

| 验证 | 结果 |
|---|---|
| `pytest -q tests/test_material_parse.py tests/test_material_parse_http.py` | `18 passed`，0.71 秒 |
| A1、五路契约、文档清洗/分块回归 | `75 passed`，0.82 秒 |
| Python 全量 `pytest -q` | `729 passed, 8 skipped`，40.47 秒；真实 Milvus 集成通过 |
| 跳过原因 | 8 项 PostgreSQL 集成未配置 `TEST_DATABASE_URL` |
| 覆盖边界 | 已验证接口字段、多段中文、空白、超长截断、非教学、模型重试/超时/失败和默认未装配；真实模型效果、Java/Vue 页面和教师确认保存未验证 |

## 2026-12-14 · D 模块跨模块样例

| 验证 | 结果 |
| --- | --- |
| 组卷合成输入/输出 | 用 `python-service/.venv/Scripts/python.exe` 载入 `paper_generation.json`，执行 `PaperGenerationService.generate` 并写出输出样例；结果可行，生成 1 套草稿 |
| 学情合成输入/输出 | 同一锁定虚拟环境载入 `learning_analysis.json`，执行 `LearningService.analyze` 并写出输出样例；报告含 2 个掌握度项、1 个薄弱点 |
| 输出 Schema | 使用对应 Pydantic `model_validate_json` 重新解析两份输出文件，均通过 |

本次只核验固定合成样例能被当前模型和 Service 处理，不代表真实 Java/A/B 请求已对齐，也未执行 pytest 或跨模块契约测试。样例位置见[D 模块接口清单](../contracts/python-d-module-contract.md#6-合成-json-样例)。

## 2026-12-21 · D 课程分析和组卷

在 python-service 执行 `uv run --locked --offline --cache-dir .uv-cache-codex pytest -q -rs --tb=short`，656 通过，8 跳过（未配置 TEST_DATABASE_URL 的 PostgreSQL 文档仓库测试）。合成 Java 报文、B 样例图谱和 A 内存 BM25 索引验证先修排序、资料引用、越权、空检索、超时、分值比例及多知识点归属。未连接真实 Java、生产图谱或生产索引。

## 2026-12-21 · D 模块返回适配与异常处理

使用上文相同的锁定环境和命令复跑，663 通过、0 失败、8 跳过（未配置 TEST_DATABASE_URL）。D 与图谱契约专项 60 项通过，命令见[模块说明](../../python-service/docs/features/paper-learning/README.md#验证)。已验证合成输入和 Java 预期 JSON 形状，未连接 Java HTTP 服务。


## D 模块 · 新版学生学情样例 · 2026-12-21

本地新版学生样例读取成功。tests/test_d_java_analysis.py 4 项通过，覆盖不同得分率与正确率、重复试卷、缺失值、重复记录与越权。uv run --locked --offline pytest -q -rs --tb=short 全量 667 项通过，8 项 PostgreSQL 测试因未配置 TEST_DATABASE_URL 跳过。


## D 模块 · 新版个人学情与课程资料
服务目录执行 `uv run --locked --offline pytest -q -rs --tb=short tests/test_d_java_analysis.py tests/test_d_course_workflow.py`，12 项通过。全量同命令去掉文件路径，673 项通过，8 项因 TEST_DATABASE_URL 未配置跳过，16.93 秒。Java 样例直接读取成功，旧 AnalysisRequest 缺少四个逐题 score。跨模块使用合成记录、B 示例图谱和 A 内存索引，未访问线上服务。

## 2026-12-21 · D 教师智能组卷

- 在 python-service 执行 `uv run --locked --offline pytest -q -rs --tb=short tests/test_teacher_paper_http.py tests/test_ai_contracts.py tests/test_paper_generation.py tests/test_d_java_responses.py tests/test_d_course_workflow.py`，66 项通过。全量去掉文件参数，697 项通过，8 项 PostgreSQL 测试因 TEST_DATABASE_URL 未设置跳过，17.61 秒。
- 本机 Uvicorn 独立应用首次启动探测超时，等服务就绪重试后 /health、/api/v1/info、/docs、/openapi.json 均为 200。Java 教师样例通过 HTTP 返回 q1 和 q3，移除唯一简答题后返回空数组，缺少课程时 422，追踪头保留。未连接 Java 进程，未访问正式题库。

## 2026-12-24 · D 统一服务验证

uv sync --locked 后，uv run --locked --offline pytest -q -rs --tb=short tests/test_paper_learning_http.py tests/test_d_java_analysis.py tests/test_teacher_paper_http.py 通过 37 项。全量同命令去掉文件名，705 通过、10 跳过（8 PostgreSQL、2 Milvus）、1 条 pymilvus 弃用警告。Uvicorn 以 ENABLE_PAPER_LEARNING_ROUTES=true 启动 app.main:app，四个系统和文档地址及两个业务 POST 均 200。原临时附件不可用，采用合成样例验证选题 q1、q3、缺题空卷、得分率 25% 与正确率 50%。未连接真实 Java。

## 2026-12-24 · D 与 Java 客户端联调

JDK 25 单独编译仓库 EduAiPythonClient，使用本地测试替身替代 EduConcurrencyGuard，反射注入回环地址、超时及源码默认路径。以合成 JSON 调用 Uvicorn app.main:app，教师选题 q1/q3、55% 取整、空卷、中文报告 25% 得分率与 50% 正确率、错误请求 422 后客户端返回 null、释放计数均通过。未启动完整 Spring 应用，未验证数据库或 Redis。uv run --locked --offline pytest -q -rs --tb=short 全量 709 通过、10 跳过（8 PostgreSQL、2 Milvus）、1 条 pymilvus 弃用警告，20.34 秒。

## 2026-12-24 · C 模块批量出题

验证 `QuestionAIService.generate_many()` 的行为；全部使用合成数据和确定性生成器。

| 验证 | 结果 |
| --- | --- |
| 批量测试 | `uv run --locked python -m pytest tests/test_question_ai_batch.py -q` 5 项通过：count=3 返回 3 条且 `draftId` 唯一、批内重复被标注、生成器每次收到 `count=1`、`count>1` 调 `generate()` 抛 `ValueError`、与既有草稿重复被标注 |
| C 模块与契约 | `tests/test_question_ai_batch.py tests/test_question_ai_draft.py tests/test_question_ai_generation.py tests/test_grading_ai.py tests/test_question_ai_llm.py tests/test_grading_ai_llm.py tests/contract/test_question_grading_contracts.py ...` 93 passed |
| 全量 | `uv run --locked pytest -q` 351 passed；`test_app`、`test_uvicorn` 3 项 Windows 临时目录权限 error，与改动无关 |
| 覆盖边界 | 不调用模型；LLM 批量 = 循环 N 次单条调用，真实耗时与成本未测；某条生成失败时整批抛错，不返回部分结果 |

## 2026-12-30 · C1 `/paper/parse` 规则解析首版

验证 `app/modules/question_ai/text_parsing.py:parse_paper()`；全部为合成文本，不调用模型、网络或数据库。

| 验证 | 结果 |
| --- | --- |
| 解析专项 | `.venv\Scripts\python.exe -m pytest tests/test_question_ai_parse.py -q -p no:cacheprovider`：16 passed；16 组样例见 `python-service/docs/features/question-grading-ai/PARSING.md` §5 |
| C 模块与契约 | 加上 `tests/test_question_ai_batch.py tests/test_question_ai_draft.py tests/test_question_ai_generation.py tests/test_grading_ai.py tests/test_question_ai_llm.py tests/test_grading_ai_llm.py tests/contract/test_question_grading_contracts.py tests/test_ai_contracts.py`：92 passed |
| 覆盖边界 | 只验规则解析；HTTP 路由未接，未跑 Java/Vue 联调，未用真实模型；`inferMeta` 首版不参与推断；20000 字符上限、默认 5 分与置信度阈值为暂定 |
| 环境 | 本地旧 venv 缺 main 新依赖（python-docx 等），全量 pytest 未能跑；以 CI 为准 |

## 2027-01-01 · C1 `/paper/parse` 路由接入 + 多选误判回归

在 `feature/python-parse-route` 上验证 `app/api/paper_parse.py` 与修复后的 `text_parsing.py`。合成文本、无模型。

| 验证 | 结果 |
| --- | --- |
| 解析 + 多选回归 | `tests/test_question_ai_parse.py`：18 passed（新增：无题型 `ABD`→multi、单选标注但答案多字母→multi 并告警） |
| HTTP 契约 | `tests/test_question_ai_parse_http.py` + `tests/contract/test_platform_responses.py`：21 passed。覆盖 200 顶层 ParseResponse、X-Request-ID、missing/null/类型 422（VALIDATION_ERROR，无原文回显）、空文本 200+warning、未知字段沿用现有模型忽略、OpenAPI 含 `/paper/parse` 且默认 app 路径已更新 |
| 合计 | parse + parse_http + question_ai batch/draft/generation、grading_ai、llm 测试、question grading 契约、test_ai_contracts、platform responses：**115 passed** |
| 环境边界 | 本地旧 venv 缺 docx；HTTP/契约测试运行时临时将 DSH 自带 python site-packages 加入 PYTHONPATH（不改 uv.lock / .venv）。全量 pytest 未在本机跑，以 CI 为准 |
| 覆盖边界 | 只验规则解析与路由契约；未与真实 Java/Vue 联调、未调真实模型；`inferMeta` 仍不参与推断；20000 字/默认 5 分/阈值仍为首版暂定 |

PR #52 首轮 CI（`e476aad`）在 `test_uvicorn_access_log` 失败：该测试对真实启动的 Uvicorn `/openapi.json` 路径集合做了精确断言，旧断言没有 `/paper/parse`。已在 `tests/test_uvicorn.py` 中把 `/paper/parse` 加入两种启动方式的期望集合。该测试在本地受 Windows 临时目录 `PermissionError` 影响，不能本地复跑；下一轮 CI 验证。
