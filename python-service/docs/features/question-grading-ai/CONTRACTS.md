# C 模块（智能题库与 AI 阅卷）契约草案

状态：**草案，待 Python 技术负责人与 Java 负责人评审**。字段命名遵循
`docs/contracts/python-data.md` 第 4 节（camelCase、枚举大写）。本文出现的
"新增/差异"项集中在 §8，需要确认后再改代码或公共契约。

负责模块：`question_ai`（出题草稿）、`grading_ai`（主观题评分建议）。

## 1. 范围与边界

C 只产出**草稿与建议**，不持有正式数据：

- 不写正式题库、不生成正式 `questionId`（Java 负责）；
- 不写成绩、不发布成绩（Java 负责）；
- 不重新实现检索与图谱，只消费 A 的 `RetrievalEvidence` 与 B 的 `KnowledgePoint`。

## 2. C 消费的上游契约

### 2.1 A → C：`RetrievalEvidence`（直接引用，不复制结构）

C 在 `QuestionDraft.sourceEvidence` 中原样保存 A 的公开契约对象，不新建平行结构：

| A 的字段 | C 的用法 |
| --- | --- |
| `evidenceId` | 逐条来源标识，审核页"回到原文"的锚点 |
| `resourceId` / `resourceVersion` | 来源资源与版本；**版本保留字符串原值**（如 `"03"`） |
| `chunkId` | 原文块标识，写入题目证据 |
| `content` | 证据原文，用于审核比对 |
| `sourceLocator` | 页码/幻灯片/段落定位 |
| `rank` / `retrievalTraceId` | 追溯本次检索调用 |

C 不读取 A 的索引、向量或内部 Repository。缺席时 C **不会伪造来源**：`sourceEvidence`
为空会导致草稿被 `EVIDENCE_MISSING` 拦截（见 §5）。

### 2.2 B → C：`KnowledgePoint`（字段名与状态存在差异，需对齐）

C 的 `KnowledgePointTag` 与 B 的 `KnowledgePoint` 语义相同但**命名与枚举不一致**：

| 含义 | C 的字段 | B 的字段 | 差异 |
| --- | --- | --- | --- |
| 知识点主键 | `kpId` | `knowledgePointId` | 名称不同 |
| 课程 | `courseId` | `courseId` | 一致 |
| 规范名称 | `name` | `name` | 一致 |
| 别名 | —（不使用） | `aliases` | C 未消费 |
| 章节路径 | `chapterPath` | `sectionPath` | 名称不同 |
| 考核权重 | `weight` | `weight` | 一致，均可空 |
| 抽取置信度 | `confidence` | `confidence` | 一致，均 0～1 |
| 状态 | `status` | `status` | **枚举取值不同**（见下表） |

状态取值对照：

| C 的取值 | B 的取值 | 处理 |
| --- | --- | --- |
| `CONFIRMED` | `CONFIRMED` | 直接对应 |
| `PENDING_CONFIRM` | `PENDING_CONFIRMATION` | 需映射 |
| `CANDIDATE` | —（B 无此值） | C 侧概念，来自首次匹配未确认 |
| `DEPRECATED` | `DISABLED` / `MERGED` | 需映射，且要判断继承关系 |

**建议**（见 §8）：以 B 的字段名为准，C 增加适配层转换，不改公共契约；
或双方统一为 `knowledgePointId` / `sectionPath` / `PENDING_CONFIRMATION`，由负责人拍板。

### 2.3 B → C：`KnowledgeRelation`

C 目前**只使用两类关系**，且仅用于出题难度与覆盖度参考，不参与判分：

- `PREREQUISITE`（先修）：用于提示"该题需要的前置知识"，避免超纲；
- `RELATED`（相关）：用于同一知识点的关联题推荐。

其余类型（`CONTAINS` / `PART_OF` / `PARALLEL` / `SUCCESSOR`）C 暂不消费。

## 3. C 对外提供的 Service 契约

### 3.1 `QuestionAIService`（question_ai）

```python
service.generate(request: GenerationRequest, *, existing_drafts: Sequence[QuestionDraft] = ())
    -> QuestionDraft
service.generate_many(request: GenerationRequest, *, existing_drafts: Sequence[QuestionDraft] = ())
    -> list[QuestionDraft]   # 按 request.count 生成多条
service.evaluate(draft: QuestionDraft) -> QuestionQualityReport
service.check_duplicates(draft: QuestionDraft, existing: Sequence[QuestionDraft])
    -> DuplicateCheckResult
```

`generate()` 只接受 `count == 1`（大于 1 会抛 `ValueError`）；需要多条时用
`generate_many()`。`generate_many()` 逐条调用生成器、逐条评估，并把**同批已生成的草稿**
作为后续条目的查重候选；`count > 1` 时每条 `draftId` 会追加 `-1`、`-2`… 以保证唯一。
生成器仍一次只返回一条，Mock 与 LLM 生成器都不需要改接口。

`GenerationRequest` 入参：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `courseId` | `str`（非空） | 是 | Java 课程主键 |
| `questionType` | 枚举 | 是 | `SINGLE_CHOICE` / `MULTIPLE_CHOICE` / `TRUE_FALSE` / `FILL_BLANK` / `SHORT_ANSWER` |
| `requirement` | `str` | 是 | 教师出题要求原文 |
| `knowledgePoints` | `KnowledgePointTag[]` | 否（默认空） | B 给的知识点；为空时草稿会被 `KNOWLEDGE_POINT_MISSING` 拦截 |
| `sourceEvidence` | `RetrievalEvidence[]` | 否（默认空） | A 给的证据；为空时被 `EVIDENCE_MISSING` 拦截 |
| `count` | 正整数 | 否（默认 1） | 批量出题数量 |

`QuestionDraft` 返回：

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `draftId` | `str` | 否 | C 生成，形如 `draft-20261208-sc`；**不是** Java 的 `questionId` |
| `questionType` / `stem` / `explanation` | 枚举 / `str` / `str` | 否 | 题干与解析 |
| `options` | `{key, content}[]` | 是（非选择题为空） | 选择题选项，key 唯一 |
| `standardAnswer` | `dict[str, JsonValue]` | 否 | 按题型：`choice` / `choices` / `value` / `blanks` / `referenceText` |
| `score` / `difficulty` | `float` / 枚举 | 否 | 满分与难度档 |
| `difficultyCoefficient` | `float` 0～1 | 否 | 难度系数，供组卷使用 |
| `knowledgePoints` | `KnowledgePointTag[]` | 否（≥1） | 知识点标签 |
| `sourceEvidence` | `RetrievalEvidence[]` | 否（≥1） | 课程证据 |
| `status` | 枚举 | 否 | `DRAFT` / `PENDING_REVIEW` / `REJECTED` |
| `duplicateCheck` | 对象 | 是 | 未做查重时为 null |
| `qualityReport` | 对象 | 是 | 未评估时为 null |
| `warnings` | `str[]` | 否 | 给审核员的提示 |
| `generatorMeta` | 对象 | 否 | 生成器/模型/Prompt 版本 |

### 3.2 `GradingAIService`（grading_ai）

```python
service.suggest(request: GradingRequest) -> SubjectiveGradingSuggestion
```

`GradingRequest` 入参：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `submissionId` | `str` | 是 | Java 作答记录主键 |
| `questionId` | `str` | 是 | Java 正式题目主键 |
| `courseId` | `str` | 是 | Java 课程主键 |
| `studentAnswer` | `str` | 是（可为空串） | 学生作答；空串会触发人工复核 |
| `rubric` | `RubricItem[]` | 是（≥1） | 评分标准；总分不得超过 `maxScore` |
| `maxScore` | `float>0` | 是 | 题目满分 |
| `referenceAnswer` | `str \| null` | 否 | 参考答案，仅作上下文，不参与自动判分 |

`RubricItem`：`itemId`、`description`、`maxScore`、`keywords[]`（同义表达或并列要点）、
`matchMode`（`ANY` 同义命中一个即可 / `ALL` 并列要点需全中）。

`SubjectiveGradingSuggestion` 返回：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `suggestionId` | `str` | C 生成，形如 `sg-<submissionId>` |
| `suggestedScore` / `maxScore` | `float` | 建议分，不超过满分 |
| `confidence` | `float` 0～1 | 判定可靠性，**不是学生得分率** |
| `needsHumanReview` / `reviewReasons[]` | `bool` / `str[]` | 是否需教师重点复核及原因 |
| `criterionResults[]` | 数组 | 每个评分点的 `hit`（`FULL`/`PARTIAL`/`MISS`/`UNJUDGED`）、得分、命中与缺失关键词、理由 |
| `feedback` | `str` | 学生可读评语，由注入的写手生成，未注入时用确定性模板 |
| `createdAt` | 时间戳 | 带时区的 ISO 8601 |

## 4. 字段语义、ID 来源与空值规则

| 字段 | ID 来源 | 可空 | 版本/一致性要求 |
| --- | --- | --- | --- |
| `draftId` / `suggestionId` | C 生成 | 否 | 同一次请求内唯一；跨请求不保证全局唯一 |
| `questionId` | Java | **是**（出题阶段尚无正式题目） | 草稿阶段为 null |
| `submissionId` | Java | 否 | 与作答记录一致 |
| `courseId` / `chapterId` | Java | 否 / 是 | 与资源、图谱同一课程 |
| `kpId` | B | 否 | 只能引用 B 的节点，不自行编造 |
| `evidenceId` / `chunkId` / `resourceVersion` | A | 否 | 版本按字符串原值保存 |
| `standardAnswer` | C | 否 | 键名必须与题型匹配，否则被 `ANSWER_SHAPE` 拦截 |
| `teacherConfirmed` 等审核字段 | **不在 C 的契约内** | — | 审核状态由 Java 持有 |

时间统一为带时区的 ISO 8601（`UTCTimestamp`），C 内部使用 UTC。

## 5. 异常与错误返回

C 不使用 HTTP 状态码（路由归技术负责人），只在 Service 层约定：

| 情形 | 表现 |
| --- | --- |
| 入参不合法（缺字段、枚举错误、评分点超满分、`rubric` 为空） | 构造时抛 `pydantic.ValidationError` |
| 上游证据缺失 | **不抛错**，草稿标记 `EVIDENCE_MISSING` 并置 `REJECTED` |
| 知识点缺失 | 标记 `KNOWLEDGE_POINT_MISSING`，置 `REJECTED` |
| 评分点未配置关键词 | 该点置 `UNJUDGED`，`needsHumanReview=true` |
| 学生答案为空 / 过短 / 置信度低 | 不拒评，但 `needsHumanReview=true` 并给出 `reviewReasons` |
| 未支持题型（Mock 生成器） | 抛 `ValueError` |
| 出题模型调用失败（重试耗尽） | 抛 `ModelUnavailableError`；调用方提示教师「本次出题失败，请重试或手动出题」；**不回退 Mock** |
| 评语模型调用失败（重试耗尽） | 回退 `default_feedback` 模板；建议分与评分点结果不变 |

**数据保护**：`studentAnswer` 属于个人信息，日志与异常信息中不输出作答原文；
进度台账只记录计数与结果，不记录正文。

## 6. 与 Agent 的后续接口（预留草案）

供技术负责人设计 Tool Registry 时参考，C 侧不实现注册：

| Tool | 入参 | 返回 |
| --- | --- | --- |
| `question_ai.generate_draft` | `GenerationRequest` | `QuestionDraft` |
| `question_ai.check_duplicate` | `draftId` + 题干 | `DuplicateCheckResult` |
| `grading_ai.suggest_score` | `GradingRequest` | `SubjectiveGradingSuggestion` |

共同约束：工具只读上游契约、只写草稿，不直接改题库与成绩。

## 7. JSON 样例

完整样例见 [`docs/fixtures/question-grading.json`](../../fixtures/question-grading.json)，
包含三组：`GenerationRequest` → `QuestionDraft`、`GradingRequest` → `SubjectiveGradingSuggestion`、
以及一份 A 的 `RetrievalEvidence`。

最短片段：

```json
{
  "suggestedScore": 4.0,
  "maxScore": 10.0,
  "confidence": 0.76,
  "needsHumanReview": false,
  "criterionResults": [
    { "itemId": "r1", "hit": "FULL", "score": 4.0, "maxScore": 4.0,
      "matchedKeywords": ["后进先出"], "missingKeywords": ["LIFO"] }
  ]
}
```

## 8. 待确认事项（提交负责人审核）

| 项 | 现状 | 需要确认 |
| --- | --- | --- |
| 知识点字段名 | C 用 `kpId`、`chapterPath`；B 用 `knowledgePointId`、`sectionPath` | 统一到哪一侧；若统一到 B，C 加适配层并补映射测试 |
| 知识点状态枚举 | C：`CANDIDATE/PENDING_CONFIRM/CONFIRMED/DEPRECATED`；B：`PENDING_CONFIRMATION/CONFIRMED/MERGED/DISABLED` | 以 B 为准，C 映射 `PENDING_CONFIRMATION→PENDING_CONFIRM`、`MERGED/DISABLED→DEPRECATED` 是否够用 |
| 题目草稿状态 | C 自有 `DRAFT/PENDING_REVIEW/REJECTED` | 是否映射到 Java 审核状态机；是否需要在 `QuestionDraft` 带 `javaReviewStatus` |
| 题型枚举 | C：`SINGLE_CHOICE/MULTIPLE_CHOICE/TRUE_FALSE/FILL_BLANK/SHORT_ANSWER` | 与 Java 题库题型字段是否一一对应 |
| 答案结构 | C 用 `choice/choices/value/blanks/referenceText` | 是否与 Java 判分引擎的答案结构一致 |
| 查重阈值 | 默认 0.85，可配置 | 阈值由谁配置、是否允许按课程覆盖 |
| `confidence` 语义 | 表示"判定可靠程度"，不表示得分率 | Java/前端展示时是否需附口径说明 |
| HTTP 路由 | 未实现 | 是否由 C 提供 `/api/v1/internal/...`，或全部走 Java 转发 |
| 批量生成 | **已实现同步批量**：`generate_many()` 按 `count` 返回多条，`draftId` 追加序号，批内与历史草稿都参与查重 | 批量是否改由任务系统异步托管、以及失败中间态如何返回（当前同步调用，一条失败整批报错） |
| 与 Agent 的 Tool 名 | 草案（§6） | 是否采用该命名 |

## 9. 兼容性说明

- 本文档**不修改** `app/contracts/` 与 `app/schemas/` 中的既有模型；
- 所有 C 的 DTO 都继承 `Contract`：camelCase 序列化、`extra="forbid"`、时间戳必须带时区；
- `RetrievalEvidence` 直接复用公共契约，未新增平行字段；
- 若负责人决定统一字段名或枚举，需要同步：`schemas.py`、契约测试、`docs/fixtures/question-grading.json`
  与本文档，并给出迁移说明；
- 契约测试：`tests/contract/test_question_grading_contracts.py`。

## 10. 模型接入（实现说明）

两个模型能力都通过平台 `ModelGateway` 调用，替换的是原有的注入点，Service 契约不变：

| 事件 | 入口 | 说明 |
| --- | --- | --- |
| 出题 | `question_ai.llm_generation.LLMQuestionGenerator` | 与 `MockQuestionGenerator` 同一可调用协议，可整块替换 |
| 写评语 | `grading_ai.llm_feedback.LLMFeedbackWriter` | 与 `feedback_writer` 注入点同一签名 |

- **超时**：由平台网关按 `Settings.model_timeout_seconds` 控制，C 不重复实现；
- **重试**：仅在可重试错误（`ModelUnavailableError` / `RateLimitError`）和输出不合格时重试，
  默认 `max_attempts=2`，次数有上限，不无限重试；
- **输出校验**：模型输出必须是 JSON；生题只接受
  `stem / standardAnswer / explanation / score / difficulty / difficultyCoefficient / options`，
  缺必填字段或类型不对一律视为不合格。`draftId`、知识点、证据、生成元数据由 C 赋值，
  模型无法伪造；
- **失败处理（2026-12-15 负责人确认）**：出题在重试耗尽后抛 `ModelUnavailableError`，
  调用方提示教师「本次出题失败，请重试或手动出题」（常量 `GENERATION_FAILED_MESSAGE`）；
  **正式出题不回退 Mock**，Mock 只用于测试与明确标注的演示。评语失败则回退到
  `default_feedback` 确定性模板；分数本来就由规则算出，不受影响；
- **数据最小化**：出题提示词只带本次请求的知识点与证据（证据按 600 字截断）；
  评语提示词只带评分点判定结果，**不含学生作答原文**；
- **测试**：`tests/test_question_ai_llm.py`、`tests/test_grading_ai_llm.py`，
  用 `FakeModelProvider` 与脚本化替身，不访问网络。

**同步/异步**：`ModelGateway` 是异步接口，C 的 Service 是同步的。两个适配器同时提供
`agenerate()` / `awrite()`（事件循环内 await）和同步 `__call__`（事件循环内调用会显式报错），
由调用方按所处上下文选择。
