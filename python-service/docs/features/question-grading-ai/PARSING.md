# C1 · `/paper/parse` 规则解析（首版）

状态：**规则解析核心已写，HTTP 路由尚未接入**（C1 归属、接口细节待负责人确认）。
任务来源：`06-Python-C组.md` / `04_Python_C.docx`（2026-12-30）。
分支：`feature/python-question-parse`，基线 `c108db3`（PR #44 合并后的 main）。

## 1. 做了什么

- 新增 `app/modules/question_ai/text_parsing.py`：`parse_paper(request: ParseRequest) -> ParseResponse`。
- 输入按既有契约 `app/schemas/ai_contracts.py` 的 `ParseRequest`（camelCase）：
  `text`、`defaultPoint`、`inferMeta`。
- 输出按 `ParseResponse`：`questions[]`、`confidences[]`、`warnings[]`、`rawText`；
  `confidences` 与 `questions` 逐题对齐。`rawText` **原样**返回输入文本（含换行与空白）。
- 不调用模型、不访问网络、不写库、不发正式题目 ID；只产生候选。
- 没有改公共 Schema，没有注册 HTTP 路由。等负责人确认 C1 归属与缺省值后再做。

## 2. 首版能解析的文本格式

| 项 | 支持 | 说明 |
| --- | --- | --- |
| 题号 | `1.` `1、` `1．` `1：` `1）`、`（1）`/`(1)`、`第1题：` | 行首题号；只有“单选题/判断题”的章节标题行会被跳过 |
| 题型提示 | `【单选题】`、`（判断题）`、`单选题：`、`判断题：` 等 | 只认行首/开头的提示，不认正文中出现的“判断” |
| 选项 | `A.` `A、` `A：` `A)`、`（A）` | 要求从 A 开始的连续字母（`A`、`B`、`C`…）；选项文本去掉字母前缀后返回 |
| 答案 | `答案：`、`参考答案：`、`正确答案：`、`【答案】` | 多行答案读到空行为止；遇到“解析/知识点/分值/难度”等标号会停 |
| 分值 | `（5分）`、`满分：5`、`分值：5`、`共5分` | 找不到按默认 **5 分**并写 warning |
| 知识点 | `知识点：栈`、`考点：栈` | 找不到用 `defaultPoint`；`defaultPoint` 也为空则留空并写 warning |
| 题型推断 | 有 2 个以上选项→单选；无选项但答案是“正确/错误”等→判断；其余→简答 | 没有明确题型时按此推断，`confidences` 会略低 |
| 混排 | 同一段文本里可以混合单选、判断、简答 | 按题号切块后逐题解析 |

> `inferMeta` 首版**不参与推断**：没有可信的本地词典或模型，不去凭空猜知识点/难度。先把它当作保留字段，待与负责人确认其语义后再接。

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

## 5. 验收样例（16 组，全部通过）

测试文件：`tests/test_question_ai_parse.py`。语义预期由测试逐项断言；当前实际输出与预期**一致（16/16 passed）**。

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

另外测试了：`confidences` 与 `questions` 长度一致；`rawText` 等于原输入（含\n）；`ParseResponse` 通过既有 schema 校验。

## 6. 运行验证（2026-12-30，本机 python-service/.venv）

```powershell
.venv\Scripts\python.exe -m pytest tests/test_question_ai_parse.py -q -p no:cacheprovider
# 16 passed

.venv\Scripts\python.exe -m pytest tests/test_question_ai_parse.py tests/test_question_ai_batch.py tests/test_question_ai_draft.py tests/test_question_ai_generation.py tests/test_grading_ai.py tests/test_question_ai_llm.py tests/test_grading_ai_llm.py tests/contract/test_question_grading_contracts.py tests/test_ai_contracts.py -q -p no:cacheprovider
# 92 passed
```

说明：本地 venv 是旧环境的，缺 python-docx 等 main 新依赖，**全量 pytest 暂时不能在本机完成**；本分支新增测试不依赖它们。最终以 CI 为准。

## 7. 待负责人确认（不要当已定）

1. **C1 归属**：`/paper/parse` 是否由 C 组承接？（任务书自己标了“待确认”）
2. **路由开关**：怎么暴露 `POST /paper/parse`？默认开启，还是沿用 feature flag/环境变量？现有 `create_app()` 默认只有 `/health`、`/api/v1/info`。
3. 字段缺省/null：`defaultPoint` 是否永远为字符串、`inferMeta` 的真实含义与两种取值的行为；`type` 机器值是否用 `single` / `judge` / `short`（Java 归一化见 EduAiService）；`answer` 形态（判断 `正确/错误`、多选 `A,B,C`）。
4. 分值缺省 5 分是否可接受；文本上限 20000 是否合适；超限要 422 还是返回空题 + warning。
5. 预览/取消、部分失败提示、长文本传输由 Java/Vue 侧哪个接口负责；确认前 C1 不属于“可上线”状态。
