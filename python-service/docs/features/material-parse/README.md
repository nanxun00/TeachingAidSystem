# A1 教学资料 AI 整理

> 状态：独立路由与离线测试已完成，待负责人装配路由并接入正式模型 Provider
>
> 对应接口：`POST /material/parse`
> 公共契约：沿用 `app/schemas/ai_contracts.py` 的 `MaterialRequest` / `MaterialResponse`

## 接口

Java 的 `EduAiPythonClient.parseMaterial()` 会把正文原样发送到 Python：

```http
POST /material/parse
Content-Type: application/json
```

```json
{
  "content": "栈是一种后进先出（LIFO）的线性数据结构。"
}
```

成功响应直接返回 Java 五路契约字段，不再增加一层平台 `Envelope`：

```json
{
  "title": "栈",
  "category": "数据结构",
  "summary": "栈采用后进先出访问原则。",
  "keyPoints": ["栈", "后进先出"]
}
```

失败响应沿用 `platform_router()` 的固定 `ErrorEnvelope`：

```json
{
  "code": "MODEL_UNAVAILABLE",
  "message": "Model unavailable",
  "data": null,
  "requestId": "req-1"
}
```

## 处理规则

1. 调用 `document.cleaning.clean_plain_text()` 复用既有文本清洗规则，移除控制字符、零宽字符并规整空白，不改写教学含义。
2. 复用 `document.processor.split_text_windows()`，以 `3900` 字符为窗口分块。
3. 清理后为空或只含空白时返回 `422 VALIDATION_ERROR`，固定消息为
   `Material content must not be empty`，不调用模型。
4. 单次请求正文超过 `200000` 个 Unicode 字符时返回 `422 VALIDATION_ERROR`，固定消息为
   `Material content is too long`，避免无界处理。
5. 正文不超过 `200000` 字符但超过模型摘录上限时，只向模型提供：
   - 前两个分块；
   - 明确的中间内容省略提示；
   - 最后一个分块。

   摘录总量不超过 `12000` 字符，模型提示会明确说明中间内容未提供、不得推断。Python 不修改调用方持有的原文，完整原文的保存与版本化仍由 Java 负责。
6. 通过平台 `ModelGateway` 调用统一模型，提示版本为 `material-parse-v1`。单次超时取平台 `MODEL_TIMEOUT_SECONDS`（默认 15 秒），最多重试 2 次；Java 当前客户端超时为 60 秒。
7. 模型必须返回严格 JSON。教学资料返回五项字段（含 `applicable`），非教学资料返回
   `{"applicable":false,"reason":"..."}`。
8. `keyPoints` 必须是原文摘录中实际出现的术语或短语；未通过原文依据校验的模型输出按无效输出重试。
9. 非教学资料返回 `422 VALIDATION_ERROR`，固定消息为
   `Material content is not teaching material`。模型不可用、输出连续无效时返回
   `503 MODEL_UNAVAILABLE`；连续限流时返回 `429 RATE_LIMITED`。服务不生成伪成功摘要，
   Java 收到失败后可保留原文并显示警告。

## 字段限制

| 字段 | 规则 |
|---|---|
| `title` | 必填、非空，最多 100 字符 |
| `category` | 必填、非空，最多 80 字符 |
| `summary` | 必填、非空，最多 1000 字符；模型提示要求只概括原文事实 |
| `keyPoints` | 1～8 项；每项最多 80 字符；去重后至少 1 项；必须能在原文摘录中定位 |

## 路由装配

路由位于 `app/api/v1/material.py`，**默认没有加入 `app.main.create_app()`**。负责人接入正式模型 Provider 后显式注册：

```python
from app.api.v1.material import router as material_router

application.include_router(material_router)
```

当前默认 `get_model_provider()` 明确返回模型不可用，因此未配置 Provider 时不会制造假成功。

## 验证

离线测试使用替身 Provider，不访问外部模型：

```powershell
uv run --locked pytest -q tests/test_material_parse.py tests/test_material_parse_http.py
```

覆盖正常整理、空白、超长截断、绝对上限、模型重试、无效 JSON、非教学内容、无原文依据的知识点、限流、HTTP 直返字段和默认未装配。

## 待联调确认

- 由负责人注册路由并接入正式模型 Provider、模型名和可用性监控。
- 由 Java/Vue 验收教师确认保存流程。Python 只返回四项整理结果，不保存草稿。
- Java 当前在调用失败时保留原始 `content`，成功时把 `summary` 写回 `material.content`。若业务要求成功时也长期保存完整原文，需要 Java 侧补原文字段或版本表，并补充前端核对流程。
- 模型只能依据提示和原文依据规则降低虚构风险，无法代替教师最终核对；页面必须保留教师确认或修改步骤。
