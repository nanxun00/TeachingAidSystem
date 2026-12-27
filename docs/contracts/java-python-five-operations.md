# Java → Python 五路离线契约

> 版本：V1.0 对接草案 ｜ 整理：2026-12-02 ｜ 状态：离线已验证，HTTP 待联调 ｜ 对象：Java 与 Python 联调人员

本文用于核对五路 DTO 和对接差异。来源为 2026-11-30 启动包及随后提供的 [Java 对接说明快照](java-handoff-reference.md)。

TASK-001 已按用户提供的《AI接口与Python对接说明.md》第二节逐条核验 Java 发出的请求与期望响应。文档中的十个 JSON 对象均通过 [Pydantic 模型](../../python-service/app/schemas/ai_contracts.py) 的解析与序列化核对。Java 源码、运行配置与真实 HTTP 联调仍待核验。

**TASK-000 历史核查。** 下文第 1–7 节中的调用类、业务行为、字段与兼容形状均来自启动包转述，属于待 Java 团队核实的对接说明。历史基线只有两个系统 GET；对下列五条路径逐一 POST 均返回 404。逐路证据与待确认项见 [TASK-000 回执](../development/python-progress.md)，已实现的响应与追踪契约见 [API 设计](python-system-http.md)。

## TASK-001 可用的数据模型

| Python POST | Java 文档列出的 EduAiService 方法 | 请求 / 首选成功响应 |
| --- | --- | --- |
| /analysis | analysis() | AnalysisRequest / AnalysisResponse |
| /paper/generate | generatePaper() | GenerateRequest / GenerateResponse |
| /paper/parse | parseQuestions() | ParseRequest / ParseResponse |
| /material/parse | parseMaterial() | MaterialRequest / MaterialResponse |
| /graph/summarize | graph() | GraphRequest / GraphResponse |

用 `model_validate_json(body)` 读取 camelCase JSON，`model_dump_json(exclude_unset=True)` 写回显式设置的字段，保留显式 null。组卷与图谱的响应还需调用 `response.validate_against(request)` 校验 ID 范围。数据模型用于离线开发，默认关闭业务路由时 OpenAPI 只含两个系统 GET。

上述方法用于原始报文对的离线核对。已建立候选快照的组卷调用方使用 `snapshot.validate_output_ids(response.question_ids)` 完成输出校验，即使原请求后来被修改也以建快照时的集合为准。参见[第一批实施回执](../team/tasks/PLATFORM-002-BATCH-1.md)。

模型覆盖原文展示的五组请求和首选响应。Java 的历史兼容形状与降级行为见各接口小节，由 Java 消费端处理。对非空 counts 的值和各题型答案暂保留 JSON 类型；允许省略 total、analysis 及节点补充信息是 Python 端兼容选择。其他未展示的缺省/null、错误响应和超时参数须结合实际调用方确认。题目解析原文样例中的 rawText 是缩写；合成回归样例另验证完整文本可原样往返。

## 1. 路由矩阵

默认对接地址示例：http://127.0.0.1:8001（以真实配置为准）。Python 五路均 POST，JSON。Java 公共端点和 Python 内部端点不同。

| Java 对外接口 | Python 内部 POST | 职责 |
|---|---|---|
| POST /edu/ai/analysis | /analysis | 学生个人学情报告 |
| POST /edu/paper/generate | /paper/generate | 从候选题库选择题目 ID |
| POST /edu/paper/parse | /paper/parse | 文本结构化为候选试题 |
| POST /edu/materials/ai-upload | /material/parse | 教学文本整理 |
| POST /edu/graph/generate（GET /edu/graph 仅取结构，按草案不调 Python） | /graph/summarize | 现有图谱节点的内容摘要 |

以下示例字段来自对接文档。必填、可空、题型枚举、大小限制、错误码等未明确项，看实际调用并补充测试。

## 2. POST /analysis

Java：StudentAnalysisController；只允许学生本人；按 paperScope 及 paperIds 查本人作答记录后传业务快照，不传学生姓名、ID、班级 ID。
请求：
- reportType: 字符串 analysis/report
- paperScope: all/papers；paperIds: ID 数组（all 时为空）；paperCount: 数量
- testRecords: 记录数组，每条含 paperId, paperName, score, total, accuracy（样例为百分数）, durationMinutes, ts（毫秒时间戳）, answers。
- answers 每条含 qid, type, point, stem, options, correctAnswer, studentAnswer, correct, score, timeSeconds。

首选响应：{"report":{"full":"根据作答快照生成的文字建议"}}。Java 文档表示兼容 {"full":"..."}、{"text":"..."} 或纯文本。无有效文本时 Java 归一化空 report.full，前端用本地规则回退。Python 不自行查身份信息；先按真实记录统计，再表达建议，不给无样本知识点定性。

## 3. POST /paper/generate

Java：StudentPaperGenController；当前入口为学生个人组卷，Java 仅发送授权的个人题库快照；题库为空时不调用 Python。
请求：
- requirement：自然语言组卷要求；counts：题型数量对象（样例 {}，具体键需查代码）；difficulty：字符串（可为空）；points：知识点数组；total：整数/数值或 null（类型及精度待核实）。
- questionBank：候选数组；id, type, point, difficulty, score, stem, options, answer, analysis（样例 null）。difficulty 示例 easy/medium，题型与答案实际格式待核实。
首选响应：{"questionIds":["q2","q1"]}。文档描述 Java 兼容 ids/selectedIds/questions[].id/questions[].qid；试卷名称由 Java 决定，不读取 Python 的 name。
必须保证唯一 ID、仅选择输入候选、约束可校验。无有效题目时 Java 返回空 questions 与提示；不可行的具体结构、HTTP 错误及缺口传递方式须确认，不能由 Python 自行增加未约定字段或默默放宽约束。正式考试多套 AB、难度配比、版本快照等需要新增契约；当前接口样例不代表全需求已实现。

## 4. POST /paper/parse

Java：TeacherQuestionController（教师/学生均可调用）；classId 不转发。
请求：{"text":"1. 栈的访问原则？ A. LIFO B. FIFO 答案：A","defaultPoint":"","inferMeta":true}
首选响应：
```json
{"questions":[{"type":"single","stem":"栈的访问原则？","options":["LIFO","FIFO"],"answer":"A","point":"栈","score":5}],"confidences":[0.95],"warnings":[],"rawText":"1. 栈的访问原则？ A. LIFO B. FIFO 答案：A"}
```
confidences 与 questions 对齐；模型置信度不是实际准确率。原文保留、无法判定的题目应警告/待审核，不能假造答案。Python 不发布试题；Java 不可用时返回空题目及警告的具体逻辑应核实。

## 5. POST /material/parse

Java：TeacherKnowledgeController；先落 published=0 资料，调用 Python 整理，再由 Java 更新 edu_material；classId、cat 不传 Python。
请求：{"content":"第一章 数据结构概述 ..."}
首选响应：{"title":"数据结构概述","category":"数据结构基本概念","summary":"本章介绍...","keyPoints":["数据结构"]}
Java 映射 title→name，category→cat，summary→content；keyPoints 随 parsed 返回。异常时 Java 文档称保留原始 content，并有 parsed.warnings。摘要不能伪装原文；长文本/文件对象/页码/视频时间戳当前未提供，后续资源版本/证据要扩展契约。

## 6. POST /graph/summarize

Java 从 edu_course, edu_chapter, edu_point, edu_material, edu_question 构造架构。GET /edu/graph 首次取架构，不调用生成；POST /edu/graph/generate 调用 Python 并合并内容。
请求：nodes 数组。每个节点含 id, name, type（course/chapter/point）, chapter（父节点 ID）, materials（数量）, materialNames（数组）, relatedQuestions（stem/answer 数组）。是否不同 type 缺少部分字段待查。
首选响应：
```json
{"summaries":{"k-cat1":{"desc":"数据结构基本概念简介","keyPoints":["逻辑结构","存储结构"],"studyAdvice":"对比逻辑与存储结构"}},"overview":"建议按章节顺序学习。"}
```
summaries 的键必须来自输入节点 ID；不返回新节点/边，不声称引用了未提供的资料正文。失败时 Java 架构仍可返回，contents.summaries 为空；验证兼容性。

## 7. 通用约定与待确认事项

| 项 | 对接说明及模型依据 | 后续联调需核实 |
|---|---|---|
| 服务地址 | 文档示例 127.0.0.1:8001 | 实际配置位置、容器/WSL 网络、端口冲突 |
| 传输 | POST JSON | Content-Type、编码、超时、重试、鉴权、最大请求体 |
| 数据 | camelCase，快照 | Java DTO / Map 实际类型、缺省/null、分值精度、题型枚举 |
| 缺省 | 文档有空字符串/空数组/null | 是否真正可缺字段，禁止臆测 |
| 响应 | 上述首选响应 | HTTP 状态码及异常响应、Java 降级解析行为 |
| 隐私 | Java 做范围过滤，Python 不需要身份信息 | 部署仅内网/鉴权；真实日志脱敏与外部模型处理方式 |
| 未来 | 图谱、组卷、RAG 远期增强 | 何时增加课程/知识点/资源版本、归属确认和证据位置 |

## 8. 兼容测试清单

- 五个合成快照位于 [fixtures/contracts.json](../../python-service/docs/fixtures/contracts.json)；只用于契约测试与离线 fake adapter，不作为线上真实结果。
- 验证 Java 大小写、空值/空数组、合法样例、畸形输入；不擅自强制字段。
- 组卷非法/重复 ID、题量不足；解析非法答案、原文不丢；图谱未知 ID；学情空/无有效数据；资料模型超时。
- 使用现有 GET /health 本地探活。
- 若未实现业务，使用真实既有降级或明确未实现（例如团队确认兼容后 503）；禁止预置面向真实流量的假成功。测试 fake 只能在测试环境显式注入。

变更此契约时，同步更新 Java 调用方、测试用例和 ADR，经双方确认；不把建议当已生效接口。

## 教师组卷扩展

2026-12-21 · Java 最新样例使用结构化要求和已筛选的课程题库。原学生 GenerateRequest 没有知识点计分归属和候选版本，保留其字段、测试和原调用方式。教师单独用 [TeacherGenerateRequest](../../python-service/app/schemas/teacher_paper.py)，复用 GenerateResponse。2026-12-24 已按 Java 代码 3de3a20 接入统一应用，原五路样例保持不变。

### 本地启动与分工

在 python-service 目录用 PowerShell 启动，端口按 Java 的 AI_PYTHON_URL 调整。默认开关关闭，未启用时两条路径均返回 404。

```powershell
$env:ENABLE_PAPER_LEARNING_ROUTES = "true"
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8001
```

发 JSON 到 `POST /paper/generate/teacher`，使用[教师样例](../../python-service/tests/fixtures/paper_learning/teacher_java.json)的 request 对象，预期为 response。两条路径均支持 X-Request-ID，在 /docs 或 /openapi.json 可查看。自动测试使用默认环境（新终端，未设置上述开关），运行 `uv run --locked pytest -q tests/test_paper_learning_http.py`。

Java 前端路径 /edu/teacher/paper/generate，Python 内部路径见 [Java 配置](../../java-backend/continew-server/src/main/resources/config/application.yml)。/paper/generate 仍留给学生组卷，旧独立教师工厂只用于复现早期测试。限可信内网或本机使用，Python 不验证调用者身份，不应直接对公网开放。Java 须验证教师及课程、过滤题库、复核返回 ID 和版本后再保存。Python 只检验快照内部一致性，不查库、不验证教师身份、不发布试卷。

### 请求字段

| 位置 | 必填 | 可选与规则 |
| --- | --- | --- |
| 顶层 | constraints 对象，candidates 数组 | 不传前端的 name 或题干、答案。未声明字段拒绝 |
| constraints | courseId、candidateSetVersion 为非空字符串，totalScore 为正数，questionCountByType 为题型到非负整数的映射，合计至少一题 | durationMinutes 为正整数或 null。requiredKnowledgePointIds 为必考 ID 数组。targetDifficultyRatio 为难度权重映射，值在 0 到 1 之间，非空时不能全零，归一化后尽量满足 |
| constraints 计分 | 无 | knowledgePointScores 指定非负分值，knowledgePointRatios 指定总分占比，60% 传 0.6。同一点仅可选其一，折算后不得超过总分。设置分值目标时，多知识点可用题须用 scoringPointByQuestion 指定本题的唯一计分点 |
| candidates 每项 | questionId、courseId、questionType 为非空字符串，score 为正数，knowledgePointIds 为非空字符串数组且至少一个元素 | active 默认 true，false 不参选。difficulty 可空。课程须一致，题号不可重复。编码按 Java 发给 Python 的 single、short、medium 等原值匹配，前端中文展示不参与匹配 |

教师端与 Java EduAiService 使用相同的整数分规则。校验总预算时先合计比例再乘总分取整，选题时各知识点分别按 Math.round 取整。例如 10 分的 55% 对应 6 分。零分目标排除归属该点的题目，取整后无法同时满足全部要求时返回空卷。内部算法直接调用和非整数总分仍按精确值计算。

可选数组、映射省略时为空，不接受 null。候选集版本随请求保留在内部草稿中。首版只生成单套，题数、总分、指定知识点分值及覆盖均为硬条件。

### 返回和失败处理

- HTTP 200 成功示例为 `{"questionIds":["q1","q3"]}`。仅返回本次可用候选中的唯一题号。Java 负责组装 questions、name、msg 等前端字段。
- HTTP 200 且 `{"questionIds":[]}` 表示未生成可用试卷，含空候选、缺题或搜索预算用尽。不要保存空卷，也不能据此断言数学上无解。
- HTTP 422 表示报文校验失败，例如缺课程、同题重复、比例写成 60。HTTP 405 表示方法错误，500 表示服务异常。沿用系统 code、message、data 错误体，响应携带 X-Request-ID。无需把系统错误转换为空卷。

## 学生个人学情扩展

统一应用开启同一开关后接收 `POST /analysis`，对应 [Java 调用方](../../java-backend/continew-system/main/java/top/continew/admin/edu/service/EduAiService.java)。Java 必须先按学生身份过滤，Python 仅处理请求内数据。使用[合成输入与输出](../../python-service/tests/fixtures/paper_learning/java_student_analysis.json)核对。保留原 AnalysisRequest 供旧调用方离线使用，不将缺少新字段的旧请求自动转换为新版。

- 根字段 reportType 为 analysis 或 report，paperScope 为 all 或 papers，paperIds 为字符串数组，paperCount 为非负整数，testRecords 为记录数组。指定试卷时校验记录范围。
- 记录含 recordId、paperId、paperName、ts（毫秒）、fullScore、earnedScore、correctCount、questionCount、accuracy（百分制得分率）和 answers。允许同卷多次提交。正确率单独由答对数和题数计算。
- 每题含 answerId、qid、point、pointId、courseId、fullScore。可省略或置空 gotScore、correct、timeSeconds，各项独立跳过未知值。Java 目前将缺失耗时置 0，Python 无法区分真实零秒。旧逐题 score 不作为实得分。空字符串课程或知识点编号仅保留整卷汇总并提示，不跨课程合并。题干、答案内容不进入统计。
- HTTP 200 返回 report.full 文本，空记录返回提示。重复记录、越界分值、试卷范围错误返回 422，405 和 500 沿用系统错误。此路径只计算统计和复习顺序，未取得可信用户上下文时不调用受保护的图谱与检索服务。
