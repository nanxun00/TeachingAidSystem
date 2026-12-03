# Python 系统 HTTP 契约

> 状态：已实现 ｜ 更新：2026-12-02 ｜ 对象：Java 调用方、Python 维护者和测试人员

本文用于核对当前 Python 系统接口、请求追踪和错误响应。五路业务 DTO 与拟议的双向通信另见[五路离线契约](java-python-five-operations.md)和[双向业务调用提案](java-python-bidirectional-proposal.md)。

## 当前可调用的接口（已实现）

在 `python-service/` 启动 Uvicorn 后，`/openapi.json` 提供机器可读的契约，`/docs` 和 `/redoc` 提供文档页面。两个系统 GET 均无请求参数。下表的 JSON 是默认配置下响应体中的 `data`。

| 请求 | HTTP | data |
| --- | --- | --- |
| `GET /health` | 200 | `{"status":"ok"}`，表示进程可响应 |
| `GET /api/v1/info` | 200 | `{"name":"TeachingAidSystem Python AI Service","version":"0.1.0","environment":"development"}` |

成功响应采用 `{"code":"OK","message":"success","data":...}`。客户端先读 HTTP 状态，再读稳定的 `code`，展示文本可取 `message`。错误模型 `ErrorResponse` 的三个字段都必须存在，`data` 固定为 null。

| 情况 | HTTP 与响应头 | JSON 响应 |
| --- | --- | --- |
| 未知路径、方法不支持等 HTTP 异常 | 保留原状态码，如 404、405。405 保留 `Allow`，带挑战的 401 保留 `WWW-Authenticate` | `{"code":"HTTP_ERROR","message":"Request failed","data":null}` |
| 路由的入参校验失败 | 422 | `{"code":"VALIDATION_ERROR","message":"Request validation failed","data":null}` |
| 未处理的内部异常 | 500 | `{"code":"INTERNAL_ERROR","message":"Internal server error","data":null}` |

OpenAPI 在操作上用 `4XX` 表示客户端错误范围，并单列 `500`，两者引用同一错误模型。实际 HTTP 响应使用具体数字。422 和带挑战的 401 通过测试专用路由验证。调用方可以用 `POST /health` 核对真实的 405 报文。

所有进入应用的 HTTP 请求共享同一追踪约定。可选请求头 `X-Request-ID` 接受单个匹配 `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` 的 ASCII 标识。服务回传有效标识，缺失、重复或无效时生成 UUIDv4 的 32 位十六进制表示。成功和错误响应都在同名响应头返回本次采用的值，JSON 正文保持原有格式。调用方负责为每次调用选择独立、无个人信息的 ID，并以响应头为准。此头只用于日志关联。
