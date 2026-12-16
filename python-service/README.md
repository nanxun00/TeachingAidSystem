# Python AI 服务

本页供 Python 服务开发者在本地启动 FastAPI、检查健康与服务信息接口，以及通过响应头中的 Request ID 查找访问日志。服务使用 Python 3.12、uv、FastAPI、Uvicorn、Pydantic 和 pydantic-settings。pytest、httpx 和 AnyIO 用于测试，具体版本由 uv.lock 固定。

| 设计文档 | 适合查阅的内容 |
| --- | --- |
| [总体架构](../docs/architecture/python-runtime.md) | Java 与 Python 的边界、领域依赖、模型接入、任务状态和评测 |
| [发布与部署](../docs/development/python-deployment.md) | Actions 自动部署、服务器首次配置、手动换版与回滚 |
| [模块设计](../docs/architecture/python-module-design.md) | 六个规划模块的教学场景、输入输出、技术候选与验收样例 |
| [API 设计](../docs/contracts/python-system-http.md) | 现有接口的机器契约、错误响应，以及待协商的双向调用样例 |
| [公共规范索引](../docs/decisions/python-platform-baseline.md) | 已评审的架构方向、当前可导入的类型与待联调清单 |

## 本地运行

从仓库根目录进入 `python-service/`。准备 uv（本轮使用 0.13.1，可用 `uv --version` 核对），在该目录执行下方命令。若已安装 pipx，可先用 `pipx install uv==0.13.1` 安装 uv。

```bash
uv sync --locked
# 可选；默认配置足够运行。如需自定义，复制后编辑本地文件。
test -e .env || cp .env.example .env
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

`.python-version` 指定 3.12；uv 在未安装时可能下载用户级解释器。仓库根目录只维护一个 Git 仓库，不要在服务内 git init。

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/v1/info
curl http://127.0.0.1:8000/openapi.json
uv run --locked pytest -q
# 单独运行五组报文的离线契约测试
uv run --locked pytest -q tests/test_ai_contracts.py
```

启动后在另一终端运行上述检查，结束时回到启动终端按 Ctrl-C。Java 对接说明中的 Python 地址为 `http://127.0.0.1:8001`；复现该监听地址时把启动和检查命令中的 8000 一起换成 8001。两个端口均已本机验证。五个业务接口目前提供可导入的请求/响应模型，HTTP 服务仍只注册两个系统 GET。字段、示例及校验方法见[五路契约](../docs/contracts/java-python-five-operations.md)。

Swagger UI：<http://127.0.0.1:8000/docs>。UI 静态资源默认依赖外部 CDN；OpenAPI JSON 由本地服务提供。

## Docker 本地运行

在 `python-service/` 构建镜像并将容器端口发布到本机回环地址。镜像中 `APP_ENV` 默认为 `production`，可通过 `docker run -e` 或 `--env-file` 在启动时提供环境配置。

```bash
docker build -t teaching-aid-python-service:local .
docker run --rm -d --name teaching-aid-python-service-local \
  -p 127.0.0.1:8000:8000 teaching-aid-python-service:local
docker inspect --format '{{.State.Health.Status}}' teaching-aid-python-service-local
```

健康状态变为 `healthy` 后，检查 HTTP 响应和日志。`docker stop` 正常关闭服务，`--rm` 随后移除容器。

```bash
curl --fail http://localhost:8000/health
curl --fail http://localhost:8000/api/v1/info
curl --fail http://localhost:8000/openapi.json
docker logs teaching-aid-python-service-local
docker stop teaching-aid-python-service-local
```

## GHCR 镜像

[Python image](../.github/workflows/python-image.yml) 在主仓库更新 `main` 后复用 Python CI，再构建 Linux amd64 镜像。工作流进入默认分支后，可在 GitHub Actions 的 **Python image → Run workflow** 选择 `main` 手动发布并触发部署。

镜像使用 `ghcr.io/nanxun00/teaching-aid-python`，以完整提交 SHA 标识源码版本，`latest` 指向最近一次发布的版本。首次运行后在 GitHub Packages 核对两个标签和镜像摘要。如果同名包已存在且发布作业被拒绝，在包的 **Package settings → Manage Actions access** 为 `TeachingAidSystem` 授予 **Write**。

生产部署按完整 SHA 选择镜像。Actions Runner 从 GHCR 导出归档，经 SSH/SCP 交给服务器导入，Compose 根据容器健康和 `/health` HTTP 200 判定是否完成换版。首次配置和回滚见[部署手册](../docs/development/python-deployment.md)。

## 配置

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| APP_NAME | TeachingAidSystem Python AI Service | 服务显示名 |
| APP_ENV | development | development / test / production |
| LOG_LEVEL | INFO | DEBUG / INFO / WARNING / ERROR / CRITICAL |
| JAVA_SERVICE_URL | http://localhost:8080 | 预留 Java HTTP 地址，离线替身直接读取合成快照 |
| CHAT_MODEL | local-chat | 传给文本 Provider 的模型标识 |
| EMBEDDING_MODEL | local-embedding | 传给向量 Provider 的模型标识；测试可指定 fixture 版本 |
| MODEL_TIMEOUT_SECONDS | 15 | 单次模型调用的正有限秒数，超时取消调用并映射到 503 |
| MINERU_API_URL | https://mineru.net/api | MinerU 官方云端 API 基地址 |
| MINERU_API_KEY | 无 | 本地 MinerU API Key；只放环境变量或未提交的 `.env` |
| MINERU_TIER | standard | PDF/图片云端解析档位；Office 由 MinerU 固定使用 flash 原生路径 |
| MINERU_OCR_MODE | auto | auto / txt / ocr |
| MINERU_INCLUDE_IMAGES | false | 是否下载解析后的图片素材 |
| MINERU_POLL_TIMEOUT_SECONDS | 600 | MinerU 云端任务轮询超时的正有限秒数 |
| DATABASE_URL | 无 | 正式 Document Repository 的 PostgreSQL async URL；使用 SecretStr，只放本地 `.env`/环境变量 |

配置优先级：显式 Settings 参数 > 环境变量 > 服务目录 .env > 默认值。配置不合法会阻止启动。真实 .env 被 Git 忽略；.env.example 只含安全示例。MinerU Key 使用 `SecretStr` 并在序列化中隐藏。无论命令工作目录如何，.env 都从服务根目录读取。

Document 已完成 SQLAlchemy async Repository 和 Alembic 初始迁移。配置 `DATABASE_URL` 后执行：

```bash
uv run --locked alembic upgrade head
uv run --locked alembic check
```

PostgreSQL 集成测试需显式提供 `TEST_DATABASE_URL`，避免误用开发库。当前已使用本地隔离 PostgreSQL 16 验证迁移往返、并发保存、重启读取、tenant 隔离和任务租约恢复。

## 请求追踪与日志

Uvicorn 启动命令使用 `--no-access-log`。应用在生命周期启动时也会关闭 `uvicorn.access`，由 `teaching_aid.access` 统一向标准错误流写入 INFO 级访问事件。需要本地热重载时可在上述命令末尾追加 `--reload`。部署时启用默认应用生命周期，使用正常的 Uvicorn 日志级别；协议级 TRACE 调试和外部代理有各自的日志配置。

`X-Request-ID` 接受单个 1 至 64 位 ASCII 标识，首字符为字母或数字，其余字符还可使用点、下划线和连字符。调用方应为每次请求提供不含业务数据的随机标识。缺失、重复或格式无效时，服务生成 32 位小写十六进制 UUIDv4。调用方从响应头取得最终 ID。应用日志的 `request_id` 字段在请求外显示为 `-`。

访问事件保留方法、路由模板、状态码、耗时（毫秒）和关联 ID。未匹配路径显示为 `<unmatched>`，扩展 HTTP 方法显示为 `OTHER`。查询串、动态路径实参、正文、Authorization 和其他原始请求头均不写入访问日志。例如：

```text
INFO teaching_aid.access request_id=sample-01 HTTP method=GET path=/health status=200 duration_ms=1.42
```

配置校验失败时，启动进程报告字段和校验原因并退出，文本错误信息隐藏输入值。

## HTTP 契约（已实现）

`GET /health` 返回 200：

```json
{"code":"OK","message":"success","data":{"status":"ok"}}
```

该接口仅证明进程存活。`GET /api/v1/info` 返回 200：

```json
{"code":"OK","message":"success","data":{"name":"TeachingAidSystem Python AI Service","version":"0.1.0","environment":"development"}}
```

404、405 等 HTTP 错误使用 `HTTP_ERROR`。参数校验失败返回 422 / `VALIDATION_ERROR`，未处理异常返回 500 / `INTERNAL_ERROR`。OpenAPI 的 `4XX` 和 `500` 共用 `ErrorResponse`，字段为 `code`、`message` 和固定为 null 的 `data`。

## 代码结构与验证

`app/main.py` 提供应用工厂和 ASGI 入口，`api/` 放系统路由，`core/` 放配置和日志，`schemas/` 放公共响应模型。公共模型、资源与任务类型见 `app/contracts/`，既有候选快照校验位于 `app/modules/paper_generation/`。

pytest 在收集用例前屏蔽宿主服务配置和本地 `.env`。配置优先级用测试临时文件验证。HTTP 测试使用独立应用实例和测试专用路由，核对响应体、协议头、OpenAPI 模型及实际异常日志。服务版本与项目元数据由测试交叉核对。

## 成员接入

成员 A/B/C/D 按[团队目录与职责矩阵](../docs/team/responsibilities.md#python-成员与目录)确定范围。以下示例适用于在本目录开发和测试离线 Service。

1. 从 [Service 接入示例](examples/service_integration.py) 开始。Router 校验 ExampleRequest，经 `Depends(get_example_service)` 把 ModelGateway 传给普通 Python Service。Service 返回 ExampleResult，平台路由负责响应包装和异常映射。测试应用显式挂载此 Router。生产 OpenAPI 只列两个系统 GET。
2. 业务 Service 通过构造参数接收 `ModelGateway` 或 `JavaClient`。模型网关支持 `chat(messages)`、`embed(texts)`，模型由 Settings 选择。每次调用有总超时，默认一次尝试。文本须非空，向量按输入顺序返回，并校验数量、同批维度和有限数值。保存索引时由模块记录实际模型版本及维度。供应商实现与真实质量评测待接入。
3. JavaClient 当前支持 `await client.get_resource(resource_id, principal)`，返回公共 ResourceRef。受保护的业务应先调用 `require_authorized_user`，从已验证委托取得 principal。合成权限示例见 [授权契约测试](tests/contract/test_platform_security.py)。其他模块可直接使用 [五路报文样本](docs/fixtures/contracts.json) 测试输入快照。
4. [适配器替身](tests/fakes/integrations.py) 提供 `FakeModelProvider(reply=..., vectors=...)` 和 `FakeJavaClient(principal=..., resources=...)`。单元测试直接传入实例；HTTP 测试通过每个 app 的 `dependency_overrides[get_model_provider]` 或 `dependency_overrides[get_java_client]` 返回替身。默认装配报告依赖不可用。业务模块只导入公开类型，测试代码负责选择替身。[完整测试](tests/test_service_integration.py)
5. TaskAccepted、AITask、TaskEvent 可用于本地序列化和事件校验。Document 已提供 Task/Outbox、原子 claim/lease、Worker、opt-in HTTP 202/状态/SSE 和 SQLite 实库 E2E；Embedding、BM25、索引验证和检索属于独立 Retrieval 模块，正式 Java 认证、Taskiq/RabbitMQ 与 MinIO 仍待联调。

```bash
uv run --locked pytest -q tests/test_service_integration.py
uv run --locked pytest -q tests/contract tests/test_ai_contracts.py
uv run --locked pytest -q tests/test_uvicorn.py
uv run --locked pytest -q
```

CI 检查名为 `Python service tests`，每个 PR 都运行。全量测试会启动本机回环 HTTP 子进程，测试数据均可离线构造。Ruff 和 Mypy 的规则与历史代码基线待负责人分批接入。[开发规范](../docs/development/python-standards.md) · [评测账本](../docs/development/python-evaluation.md)
