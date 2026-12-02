# Python AI 服务

本页供 Python 服务开发者在本地启动 FastAPI、检查健康与服务信息接口，以及通过响应头中的 Request ID 查找访问日志。服务使用 Python 3.12、uv、FastAPI、Uvicorn、Pydantic 和 pydantic-settings。pytest、httpx 和 AnyIO 用于测试，具体版本由 uv.lock 固定。

| 设计文档 | 适合查阅的内容 |
| --- | --- |
| [总体架构](docs/ARCHITECTURE.md) | Java 与 Python 的边界、领域依赖、模型接入、任务状态和评测 |
| [模块设计](docs/MODULE_PLAN.md) | 六个规划模块的教学场景、输入输出、技术候选与验收样例 |
| [API 设计](docs/API_DESIGN.md) | 现有接口的机器契约、错误响应，以及待协商的双向调用样例 |
| [AI 路线图](docs/AI_ROADMAP.md) | 先验证带出处的课件检索，再按业务收益引入模型与工作流 |

## 本地运行

在本目录执行：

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

启动后在另一终端运行上述检查，结束时回到启动终端按 Ctrl-C。Java 对接说明中的 Python 地址为 `http://127.0.0.1:8001`；复现该监听地址时把启动和检查命令中的 8000 一起换成 8001。两个端口均已本机验证。五个业务接口目前提供可导入的请求/响应模型，HTTP 服务仍只注册两个系统 GET。字段、示例及校验方法见[五路契约](docs/api-contracts.md)。

Swagger UI：<http://127.0.0.1:8000/docs>。UI 静态资源默认依赖外部 CDN；OpenAPI JSON 由本地服务提供。

## 配置

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| APP_NAME | TeachingAidSystem Python AI Service | 服务显示名 |
| APP_ENV | development | development / test / production |
| LOG_LEVEL | INFO | DEBUG / INFO / WARNING / ERROR / CRITICAL |
| JAVA_SERVICE_URL | http://localhost:8080 | 预留 Java 地址，尚未调用 |

配置优先级：显式 Settings 参数 > 环境变量 > 服务目录 .env > 默认值。配置不合法会阻止启动。真实 .env 被 Git 忽略；.env.example 只含安全示例。无论命令工作目录如何，.env 都从服务根目录读取。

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

`app/main.py` 提供应用工厂和 ASGI 入口，`api/` 放系统路由，`core/` 放配置和日志，`schemas/` 放公共响应模型。首个业务用例落地时再创建对应领域目录。

pytest 在收集用例前屏蔽宿主服务配置和本地 `.env`。配置优先级用测试临时文件验证。HTTP 测试使用独立应用实例和测试专用路由，核对响应体、协议头、OpenAPI 模型及实际异常日志。服务版本与项目元数据由测试交叉核对。
