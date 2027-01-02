# C1 · `/paper/parse` 规则解析（首版）

状态：**规则解析 + `POST /paper/parse` HTTP 路由已实现**（2027-01-01）。
C1 归属已由梁子豪（2026-12-31）确认：由 C 组补齐，按现有 Java 五路契约，现有公共模型保持不变。
任务来源：`06-Python-C组.md` / `04_Python_C.docx`（2026-12-30）。
分支：`feature/python-question-parse`（首版，PR #51 已合并）→ 本次 `feature/python-parse-route`。

## 1. 做了什么

- 新增 `app/modules/question_ai/text_parsing.py`：`parse_paper(request: ParseRequest) -> ParseResponse`。
- 输入按既有契约 `app/schemas/ai_contracts.py` 的 `ParseRequest`（camelCase）：
  `text`、`defaultPoint`、`inferMeta`。
- 输出按 `ParseResponse`：`questions[]`、`confidences[]`、`warnings[]`、`rawText`；
  `confidences` 与 `questions` 逐题对齐。`rawText` **原样**返回输入文本（含换行与空白）。
- 不调用模型、不访问网络、不写库、不发正式题目 ID；只产生候选。
- 新增 `app/api/paper_parse.py`：`POST /paper/parse`，`response_model=ParseResponse`（顶层直出，
  不套平台 Envelope）；`create_app()` 已挂载，默认启用。请求校验失败 422，其余未处理错误沿用系统错误体；
  `X-Request-ID` 由 TracedFastAPI 中间件透传。
- 公共 Schema 未改。按负责人确认：Java 传 `defaultPoint`（缺省为空字符串）、`inferMeta`（只传 true/false）；
  缺字段或 null 交给现有严格校验返回 422。

## 2. 首版能解析的文本格式

| 项 | 支持 | 说明 |
| --- | --- | --- |
| 题号 | `1.` `1、` `1．` `1：` `1）`、`（1）`/`(1)`、`第1题：` | 行首题号；只有“单选题/判断题”的章节标题行会被跳过 |
| 题型提示 | `【单选题】`、`（判断题）`、`单选题：`、`判断题：` 等 | 只认行首/开头的提示，不认正文中出现的“判断” |
| 选项 | `A.` `A、` `A：` `A)`、`（A）` | 要求从 A 开始的连续字母（`A`、`B`、`C`…）；选项文本去掉字母前缀后返回 |
| 答案 | `答案：`、`参考答案：`、`正确答案：`、`【答案】` | 多行答案读到空行为止；遇到“解析/知识点/分值/难度”等标号会停 |
| 分值 | `（5分）`、`满分：5`、`分值：5`、`共5分` | 找不到按默认 **5 分**并写 warning |
| 知识点 | `知识点：栈`、`考点：栈` | 找不到用 `defaultPoint`；`defaultPoint` 也为空则留空并写 warning |
| 题型推断 | 2 个以上选项 + 多字母答案（`ABD`/`A、B、C`）→**多选**；选项 + 单字母→单选；无选项但答案是“正确/错误”等→判断；其余→简答 | 没有明确题型时按此推断，`confidences` 会略低。题干写“单选题”但答案为多字母时也改按 multi 并提示人工确认；`A或B` 仍按单选歧义处理 |
| 混排 | 同一段文本里可以混合单选、判断、简答 | 按题号切块后逐题解析 |

> `inferMeta` 负责人已确认 Java 传 true/false；首版**不参与推断**：没有可信的本地词典或模型，不去凭空猜知识点/难度，仅保留为契约字段。

## 3. 异常与边界（不静默丢题）

- **缺答案**：题目照常返回，`answer` 为空字符串，warning 写“未找到答案，需人工复核”，置信度明显降低。
- **答案歧义/不合法**：例如单选答案是 `A或B`、答案字母超出选项范围——**保留用户原值**，不猜、不改写，warning 写“需人工复核”。
- **单选缺选项**：题目保留（`options=[]`），warning 写“单选题缺少选项，需人工复核”。
- **多个不一致的答案**：保留第一个，warning 写“出现多个不一致的答案”。
- **题号重复/不连续**：照常解析全部题目，warning 写“题号重复/题号不连续，请核对”。
- **没有题号**：按空行切分或整段按 1 题处理，并写“未识别到题号”的 warning。
- **整块无法识别**：保留为 `short` 题（`stem` 为原文、`answer=""`），写 warning，置信度最低。
- **空文本**：`questions=[]`、`confidences=[]`，warning“文本为空，未解析到题目”；`rawText` 原样保留。
- **超长文本**：超过 `MAX_TEXT_CHARS = 20000` 字符时**不截断、不解析**，返回空题目 + 明确 warning“文本过长（…字符，上限 20000），本次未解析，请拆分后重试”。上限是首版暂定值，需与 Java/前端确认。
- **填空题**：首版按简答题保留并写 warning（任务书只要求单选/判断/简答）。
- **多选题**：额外支持（`多选题：`、`A、B、C` → `A,B,C`），非任务书硬要求。

## 4. 置信度（规则分）

`confidences[i]` 是“规则完整度提示”，不是模型概率，更不是准确率。首版从 `0.95` 起按问题扣分：

| 情况 | 扣分 |
| --- | --- |
| 题型是按结构推断（未明说） | −0.05 |
| 分值未写、按默认 5 分 | −0.05 |
| 知识点为空 | −0.10 |
| 单选题/多选题不足 2 个选项 | −0.25 |
| 缺答案 | −0.55（命中后不再叠加“需人工复核”的 −0.30） |
| 其他“需人工复核”的歧义/越界 | −0.30 |

下限 0.05，保留两位小数。数值和阈值都是首版暂定，等与负责人确认后再冻结。

## 5. 验收样例（18 组，全部通过）

测试文件：`tests/test_question_ai_parse.py`。语义预期由测试逐项断言；当前实际输出与预期**一致（18/18 passed）**。

| # | 样例要点 | 预期/实际 |
| --- | --- | --- |
| 1 | 契约样例（内联单选 `1. … A. … B. … 答案：A`） | 字段与 `contracts.json` 的 expected 示例一致；提示默认分值 |
| 2 | 多行单选 + `（5分）` + `知识点：栈` | single，4 个选项，answer B，point 栈，score 5，warnings 空 |
| 3 | 判断（直接写“错误”；以及 `A.正确 B.错误` 用字母作答） | judge，答案统一为“正确/错误” |
| 4 | 简答 + 分值 10 + 知识点 | short，答案原文保留，point/score 对 |
| 5 | 混合题型 + 3 种题号（`1、` `2）` `(3)`） | 依次 single/judge/short，3 题齐全，无题号 warning |
| 6 | 缺答案的单选 | 题目保留，answer 空，warning“未找到答案”，confidence 0.30 |
| 7 | 单选答案 `A或B` | 原值保留，warning“需人工复核”，confidence 0.55 |
| 8 | 明说单选但无选项 | 保留，options 空，warning“缺少选项” |
| 9 | 题号重复 1、1、3 | 3 题全部保留，warning 重复 + 不连续 |
| 10 | 空文本（只有空白） | 0 题，warning“文本为空”，rawText 原样 |
| 11 | 超长（20000+ 字） | 0 题，warning“文本过长”，rawText 原样；不截断 |
| 12 | 没有题号的判断 | 解析为 judge，warning“未识别到题号” |
| 13 | 有题号但无答案无选项的整块 | 保留为 short，answer 空，warning，低置信度 |
| 14 | 两个不一致的答案 | 保留第一个，warning“多个不一致的答案” |
| 15 | 明确 `多选题：`，答案 `A、B、C` | type multi，answer 规范为 `A,B,C` |
| 16 | CRLF + 未写分值 | score = 默认 5，rawText 逐字符保留（含 `\r\n`） |
| 17 | 未标题型、答案 `ABD` | type **multi**（不是 single），answer 规范为 `A,B,D`，warning 提示 |
| 18 | 写着“单选题”但答案 `A、B、C` | 改按 multi 处理，answer `A,B,C`，warning 提示人工确认 |

另外测试了：`confidences` 与 `questions` 长度一致；`rawText` 等于原输入（含\n）；`ParseResponse` 通过既有 schema 校验。

## 6. 运行验证（2026-12-30 / 2027-01-01，本机 python-service/.venv）

```powershell
.venv\Scripts\python.exe -m pytest tests/test_question_ai_parse.py -q -p no:cacheprovider
# 18 passed (2027-01-01，修复多选误判后)

.venv\Scripts\python.exe -m pytest tests/test_question_ai_parse_http.py tests/contract/test_platform_responses.py -q -p no:cacheprovider
# 21 passed (2027-01-01，接入 /paper/parse 路由后)

# 全部相关测试合计（parse + parse_http + C 模块 + 契约 + platform responses）
# 115 passed
```

说明：本地 venv 是旧环境的，缺 python-docx 等 main 新依赖；跑 HTTP/契约测试时临时把
DSH 自带 python 的 site-packages 加进 `PYTHONPATH` 才拿到 `docx`（未改仓库依赖与 `uv.lock`）。
**全量 pytest 未在本机完成**，最终以 CI 为准。

## 7. 负责人已确认与仍待确认

已确认（梁子豪，2026-12-31）：

1. **C1 归 C 组**：补齐 `/paper/parse` 路由和业务实现；按现有 Java 五路契约。
2. `defaultPoint` 默认是 Java 传来的空字符串；`inferMeta` 传 true/false；现有公共模型不变，缺字段或 null 按现有校验处理。
3. **C2/C3 路径**：`POST /api/v1/internal/question-drafts/generation-tasks` 和 `POST /api/v1/internal/grading/suggestion-tasks`；提交返回 HTTP 202 + `TaskAccepted`（taskId、status、statusUrl、eventsUrl）。查询复用公共 `AITask`；结果获取、共享任务存储、查询入口由梁统一协调，**不重复实现公共任务系统**。先用替身做离线契约测试。
4. 权限：生产由 Java 校验身份/课程/作答权限，Python 复核授权；C2/C3 暂按教师或授权人员使用；只输出草稿/评分建议，不发布题目或成绩。
5. 需留意多选被误判单选——已修复，见 §5 第 17、18 组。

仍属首版假设（欢迎负责人纠正）：

- `/paper/parse` 目前直接默认挂载（无 feature flag）；若需要开关可再加。
- `type` 机器值用 `single` / `judge` / `short` / `multi`（Java 归一化见 EduAiService）；判断答案规范为 `正确/错误`，多选为 `A,B,C`。
- 分值缺省 5 分；文本上限 20000 字符；超限现在返回 200 + 空题 + warning（不是 422）。
- `inferMeta` 首版不参与任何推断。
- 预览/取消、部分失败提示、长文本传输由 Java/Vue 侧哪个接口负责尚未定。
