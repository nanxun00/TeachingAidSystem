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

## 2026-12-24 · C 模块批量出题

验证 `QuestionAIService.generate_many()` 的行为；全部使用合成数据和确定性生成器。

| 验证 | 结果 |
| --- | --- |
| 批量测试 | `uv run --locked python -m pytest tests/test_question_ai_batch.py -q` 5 项通过：count=3 返回 3 条且 `draftId` 唯一、批内重复被标注、生成器每次收到 `count=1`、`count>1` 调 `generate()` 抛 `ValueError`、与既有草稿重复被标注 |
| C 模块与契约 | `tests/test_question_ai_batch.py tests/test_question_ai_draft.py tests/test_question_ai_generation.py tests/test_grading_ai.py tests/test_question_ai_llm.py tests/test_grading_ai_llm.py tests/contract/test_question_grading_contracts.py ...` 93 passed |
| 全量 | `uv run --locked pytest -q` 351 passed；`test_app`、`test_uvicorn` 3 项 Windows 临时目录权限 error，与改动无关 |
| 覆盖边界 | 不调用模型；LLM 批量 = 循环 N 次单条调用，真实耗时与成本未测；某条生成失败时整批抛错，不返回部分结果 |
