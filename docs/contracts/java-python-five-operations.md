# Java → Python 五路离线契约

> 版本：V1.0 对接草案 ｜ 整理：2026-12-02 ｜ 状态：离线已验证，HTTP 待联调 ｜ 对象：Java 与 Python 联调人员

本文用于核对五路 DTO 和对接差异。来源为 2026-11-30 启动包及随后提供的 [Java 对接说明快照](java-handoff-reference.md)。

TASK-001 已按用户提供的《AI接口与Python对接说明.md》第二节逐条核验 Java 发出的请求与期望响应。文档中的十个 JSON 对象均通过 [Pydantic 模型](../../python-service/app/schemas/ai_contracts.py) 的解析与序列化核对。Java 源码、运行配置与真实 HTTP 联调仍待核验。

**TASK-000 历史核查。** 下文第 1–7 节中的调用类、业务行为、字段与兼容形状均来自启动包转述，属于待 Java 团队核实的对接说明。当前分支只有两个系统 GET；对下列五条路径逐一 POST 均返回 404。逐路证据与待确认项见 [TASK-000 回执](../development/python-progress.md)，已实现的响应与追踪契约见 [API 设计](python-system-http.md)。

## TASK-001 可用的数据模型

| Python POST | Java 文档列出的 EduAiService 方法 | 请求 / 首选成功响应 |
| --- | --- | --- |
| /analysis | analysis() | AnalysisRequest / AnalysisResponse |
| /paper/generate | generatePaper() | GenerateRequest / GenerateResponse |
| /paper/parse | parseQuestions() | ParseRequest / ParseResponse |
| /material/parse | parseMaterial() | MaterialRequest / MaterialResponse |
| /graph/summarize | graph() | GraphRequest / GraphResponse |

用 `model_validate_json(body)` 读取 camelCase JSON，`model_dump_json(exclude_unset=True)` 写回显式设置的字段，保留显式 null。组卷与图谱的响应还需调用 `response.validate_against(request)` 校验 ID 范围。数据模型用于离线开发，OpenAPI 当前仍只含两个系统 GET。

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
