# Python API 与 Java 通信契约

Java 调用方和 Python 维护者可在此核对已实现的系统接口、Request ID 和错误响应。后半部分供两队评审双向业务调用，每节标题标明契约的确认状态。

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

## 双向调用的责任（已确定待开发）

| 方向 | 数据责任与授权 |
| --- | --- |
| 浏览器 → Java → Python | Java 验证教师、学生的身份和课程权限，向 Python 委托本次操作范围。Python 验证服务身份与委托范围，在检索、工具执行、任务及结果查询时校验目标资源 |
| Python → Java | Python 按需请求已授权的资料、作答或统计摘要。Java 再次校验调用方和用户可见范围，只返回本次用例需要的数据。考试、发布、成绩写入与权限变更由 Java 处理 |

以下路径、字段、鉴权载体、状态机和错误映射全部为**候选方案**，用于两端评审。当前 `JAVA_SERVICE_URL` 只是 Python 的配置项。正式契约需由双方确定字段类型、资源可见范围和凭据签发方式。

## Java 调 Python · 同步课程资料检索（候选方案）

教师想查讲义中如何定义递归终止条件。Java 可调用 `POST /api/v1/knowledge/search`。请求采用 `Content-Type: application/json`，携带服务认证和短期委托凭据。若采用签名委托令牌，需核验签发方、目标服务、有效期、主体、操作与资源范围。`X-Request-ID` 用于关联两端日志。请求中的课程 ID 代表查询目标，授权依据来自已校验的上下文。

```json
{"course_id":"course-demo","query":"递归的终止条件","top_k":3}
```

200 的示例来自一份虚构的课程讲义。命中必须带上用于检索的资源版本。文本无页码时可由章节与块 ID 定位。

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "matches": [{
      "document_id": "lecture-02",
      "version": "v1",
      "chunk_id": "p5-1",
      "page": 5,
      "section": "递归",
      "excerpt": "当输入达到基本情形时，递归调用终止。"
    }]
  }
}
```

授权成功但没有证据时返回 200 和空 `matches`。委托失效或越权时返回协议错误。验收时用同一查询分别查询已授权、未授权和已撤权的资源，确认过滤发生在读取证据和交给模型之前。

## Python 调 Java · 读取成绩摘要（候选方案）

教师报告可申请 `GET /internal/courses/course-demo/exams/exam-demo/knowledge-stats`。Java 校验教师可查看该考试的班级范围。下例只约定待协商的成功数据，Java 的响应外层由 Java 团队确认。

```json
{
  "course_id": "course-demo",
  "exam_id": "exam-demo",
  "snapshot_version": "v2",
  "knowledge_points": [
    {"knowledge_id":"recursion","valid_answers":8,"correct_answers":6}
  ]
}
```

Python 根据这份快照得到 75% 的正确率，生成报告时保留统计口径与快照引用。学生个人复习使用绑定当前学生的作答范围，须单独约定个人查询契约。对无权读取的班级或个人，Java 拒绝后 Python 停止该步骤。

## 长任务与人工审核（候选方案）

| 请求 | 预期响应和调用方行为 |
| --- | --- |
| `POST /api/v1/document/jobs`，提交 `course_id`、`document_id`、`version` | 持久登记任务后返回 202，响应头 `Location: /api/v1/tasks/task-demo`，成功响应中的 `data` 为 `{"task_id":"task-demo","status":"queued"}` |
| `GET /api/v1/tasks/{task_id}` | 每次检查当前权限。200 返回 `task_id`、`status` 和适用的 `result_ref` 或公开失败原因。HTTP 200 表示成功读到任务，即使任务本身已标为 `failed` |
| `POST /api/v1/tasks/{task_id}/cancel` | 检查所有者、操作权限与当前状态。记录取消请求，在可中断步骤生效后查询到 `cancelled` |

一般任务从 `queued` 到 `running`，再到 `succeeded`、`failed` 或 `cancelled`。需要教师审核的流程可由 `running` 进入 `waiting_review`，经 Java 核实的审核决定后恢复或终止。任务状态用于展示，步骤检查点保存已完成工作与结果引用。重启后从最近的有效检查点恢复并重新验证权限。

创建请求携带 `Idempotency-Key`。在同一委托主体、课程及操作内，相同键和相同请求内容应返回同一任务。相同键对应不同资源版本或内容时返回 409。重复提交、取消与恢复需要测试并发场景，已经完成的外部写入不能重复执行。

## 联调中的失败与验证（候选方案）

| 情况 | 拟定处理 |
| --- | --- |
| 身份或范围不符 | 401 表示凭据缺失或失效，403 表示缺少操作权限。对调用方不可见的资源是否统一为 404，由双方约定。失败时不返回资源内容 |
| 无效输入或过载 | 422 返回可公开的输入错误，429 可附 `Retry-After`。调用方应遵守请求时限 |
| Java、模型或存储故障 | 分别设置连接超时、读取超时与整次任务预算。暂时不可用或上游超时拟用 503、504。仅对只读操作或已有幂等保证的请求有限重试，鉴权或校验失败直接返回 |
| 结果已过期或操作冲突 | 读取时校验来源版本和最新权限，状态冲突拟用 409。Java 只接受授权、经审核且版本匹配的业务写入 |

联调前交换一组脱敏请求与响应，覆盖合法查询、过期凭据、跨课程查询、无命中、幂等重放和超时。Java 与 Python 各自用替身跑同一份样例，再验证实际 HTTP 行为。业务错误码、超时数值、轮询间隔及保留期由首个联调用例确定。
