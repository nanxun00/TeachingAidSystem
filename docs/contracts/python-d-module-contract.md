# D 模块接口清单（跨模块对齐稿）

> 状态：待 A、B、Java 与 D 共同确认 ｜ 更新：2026-12-21 ｜ 对象：Python 模块维护者、Java 对接人员
>
> 本清单按现有 D 模块实现整理，供跨模块核对；下列模块内 Service 形状不是已冻结的 HTTP/API 公共协议。传输路径、鉴权、Envelope、HTTP 状态码和跨团队字段语义须由相关负责人确认后生效。

## 同步主线后的接口核对（e2fd60b）

以下结论来自主线源码。文末待确认项指正式联调约定。

| 来源 | 已有能力 | D 接入时需要处理 |
| --- | --- | --- |
| [A 资源检索](../../python-service/app/modules/knowledge_engine/retrieval/service.py) | 异步调用 `RetrievalApplicationService.search(query, course_id=..., principal=...)`，返回 `RetrievalResult.evidences` | 由调用方用已授权的课程和知识点名称检索，核对课程后按原知识点 ID 分组。证据自身不带知识点 ID，不能靠名称反推 ID。无命中与鉴权失败分开处理。 |
| [B 图谱](../../python-service/docs/features/knowledge-graph/INTERFACES.md) | `query_subgraph` 返回课程、图谱版本、节点和关系，默认排除待确认数据。先修边从先修点指向目标点 | 先核对课程和版本，仅读取关系 ID、起终点 ID、类型和状态。先修分析只取 PREREQUISITE，不能把包含关系 CONTAINS 当作先修。保留截断提示。已有 [B → D 契约测试](../../python-service/tests/contract/test_knowledge_graph_interfaces.py)，本轮已复跑。 |
| [Java 调用方](../../java-backend/continew-system/main/java/top/continew/admin/edu/service/EduAiService.java) | 学生组卷提供 requirement、counts、difficulty、points、total、questionBank。学情提供 testRecords 及逐题 answers | 题目 id、type 对应 questionId、questionType。point 是文本。需要明确课程、知识点 ID、教师候选范围与各知识点目标分值。作答 qid 对应题目 ID，新版学生作答映射见文末，旧版仍需补充信息。 |

D 内部已支持按知识点限定分值。教师端如何传入约束、多知识点计分政策、无解提示仍需审核。旧 Java 报文保持原格式。

## 1. D 模块范围与连接关系

D 包含智能组卷 `paper_generation` 和学情分析 `learning_analytics`。输入均由调用方按授权范围组装成快照；D 不读取 Java 数据库、A 的检索存储或 B 的图数据库，不保存/发布正式试卷，也不写正式学情档案。

| 上游 | 提供给 D 的数据 | D 的处理方式 | 当前状态 |
| --- | --- | --- | --- |
| Java → D 组卷 | 授权候选题、课程/题型/知识点/难度/分值/有效状态、组卷约束、候选集版本 | 映射为 `CandidateQuestion[]` 与 `PaperConstraint`，仅在候选快照内选题 | 教师新版见[公共契约](java-python-five-operations.md#教师组卷扩展)，旧学生样例保留 |
| Java → D 学情 | 去身份化作答记录快照：记录/考试/题目 ID、得分、正确性、耗时、时间、难度、知识点 ID | 映射为 `LearningAnalysisInput.answerRecords[]` | Java 新版提供逐题编号及知识点 ID，历史空值需提示 |
| B → D | 知识点关系 ID、起点/终点知识点 ID、关系类型、确认状态 | 映射为 `knowledgeRelations[]`；仅已确认的先修关系可参与上游原因解释及学习顺序 | `KnowledgeRelationInput` 已有内部模型；已用 B 的公开查询完成离线验证，正式 ID 映射待确认 |
| A → D | 以知识点关联的检索证据，含资源版本、chunk、来源位置及检索追踪 | 映射为 `resourceEvidenceByKnowledgePoint`；推荐保留引用证据，不凭摘要造来源 | 复用 `RetrievalEvidence`；已用 A 的内存索引完成离线检索，生产索引与权限待接入 |
| Java/A/B → D 练习候选 | Java 授权且有效的练习题；可附 A/B 提供的知识点映射 | 仅推荐课程一致、有效且显式包含目标知识点 ID 的候选 | 数据来源与过滤责任需联调确认 |
| A/B/C/D → Agent（后续） | 由 Agent 统一工具调用接口按需调用模块能力 | D 可提供组卷草稿/诊断和学情报告能力 | 当前 D Service 可本地调用；统一 Tool 名称、输入输出 Schema、权限及副作用级别待平台负责人牵头确认 |

## 2. 对外 Service（模块调用边界）

| Service 方法 | 输入、类型与必填规则 | 返回 | 约束/异常 |
| --- | --- | --- | --- |
| `PaperGenerationService.generate(candidates, constraints)` | `candidates: tuple/list[CandidateQuestion]`；可为空，但空或不足时产生不可行诊断。`constraints: PaperConstraint` 必填 | `PaperGenerationResult`，含零至多套草稿及诊断 | 不放宽硬约束、不补造题目；搜索预算耗尽与已证明无解分开描述 |
| `LearningService.analyze(data)` | `data: LearningAnalysisInput` 必填；作答记录可为空；关系、证据和练习候选可省略/空数组 | `LearningAnalysisReport` | 不足样本标记；缺字段不从文本猜测；不生成无证据资源推荐 |

领域 Service 参数与 HTTP 报文分别维护。统一服务路径和开关见[公共契约](java-python-five-operations.md#教师组卷扩展)。

## 3. 核心 Schema 与字段规则

Python 构造使用 `snake_case`；Contract 输出 JSON 使用 `camelCase`，禁止额外未声明字段。标为“否”的字段可缺省；默认值和可空是两回事：可空字段显式传 `null` 表示未知/无值，省略字段使用表中默认值。

### 3.1 组卷请求

`CandidateQuestion`（每道候选题）

| JSON 字段 | 类型 | 必填 | 来源/含义及空值规则 |
| --- | --- | --- | --- |
| `questionId` | string ID | 是 | Java 权威题目 ID；不可空，不可由名称生成 |
| `questionType` | string ID | 是 | Java 题型标识；题型枚举待 Java 确认 |
| `score` | number，>0 | 是 | Java 题目分值；沿用输入精度 |
| `difficulty` | string/null | 否 | Java/教研难度标签；可空，枚举及版本待确认 |
| `knowledgePointIds` | string[] | 否 | Java/B 对齐后的知识点 ID；默认 `[]`，不根据文本猜 ID |
| `active` | boolean | 否 | Java 过滤状态；默认 `true`，授权候选范围仍由 Java 保证 |
| `courseId` | string/null | 否 | Java 课程 ID；可空仅为内部兼容；真实跨课程请求须提供并校验 |

`PaperConstraint`（组卷约束）

| JSON 字段 | 类型 | 必填 | 来源/含义及空值规则 |
| --- | --- | --- | --- |
| `courseId` | string ID | 是 | Java 课程 ID |
| `candidateSetVersion` | string/null | 否 | Java 候选快照版本；无版本时 `null`；正式版本格式待确认 |
| `totalScore` | number，>0 | 是 | 教师/Java 组卷目标总分 |
| `durationMinutes` | integer/null，≥1 | 否 | 考试时长；未知可为 `null` |
| `questionCountByType` | object<string, integer> | 是 | 每种题型题数非负，合计须大于零，题型键名需 Java 确认 |
| `requiredKnowledgePointIds` | string[] | 否 | 必须覆盖的知识点 ID；默认 `[]` |
| `targetDifficultyRatio` | object<string, number> | 否 | 难度目标比例，属软目标；默认 `{}`；取值和总和规则待教研确认 |
| `previousQuestionSets` | string[][] | 否 | 历史试卷各自包含的题目 ID 集，用于重复率约束；默认 `[]` |
| `maxOverlapRatio` | number/null，0–1 | 否 | 最大题目重合比例；`null` 表示未设上限；产品要求值须确认 |
| `variants` | integer，1–10 | 否 | 生成套数；默认 `1` |
| `knowledgePointScores` | 知识点 ID 到正分值 | 否 | 默认空对象，精确匹配 |
| `knowledgePointRatios` | 知识点 ID 到比例 | 否 | 默认空对象，比例大于 0 且不超过 1，内部算法乘以总分后不取整。教师 HTTP 入口先按 [Java 整数分规则](java-python-five-operations.md#教师组卷扩展)转换。同一点不可同时指定分值和比例 |
| `scoringPointByQuestion` | 题目 ID 到计分知识点 ID | 否 | 默认空对象。启用分值目标时，每道可用题需有唯一归属，多知识点题须显式指定其中一个，整题只计一次 |
| `randomSeed` | integer/null | 否 | 记录用种子；`null` 可省略；当前确定性算法不使用随机数 |

### 3.2 学情分析请求

`LearningAnalysisInput` 字段：

| JSON 字段 | 类型 | 必填 | 来源/含义及空值规则 |
| --- | --- | --- | --- |
| `courseId` | string ID | 是 | Java 课程 ID |
| `scope` | `STUDENT` / `CLASS` | 是 | Java 授权后的分析范围；学生/班级身份不由 D 请求体授权 |
| `answerRecords` | AnswerRecord[] | 是 | Java 授权、去身份化作答快照；允许 `[]`，会得到无样本报告 |
| `knowledgeRelations` | KnowledgeRelationInput[] | 否 | B 提供的关系快照；默认 `[]` |
| `resourceEvidenceByKnowledgePoint` | object<string, RetrievalEvidence[]> | 否 | A 按知识点聚合的证据；默认 `{}` |
| `practiceCandidates` | CandidateQuestion[] | 否 | Java 提供的有效练习候选；默认 `[]` |

`AnswerRecord` 字段：

| JSON 字段 | 类型 | 必填 | 来源/含义及空值规则 |
| --- | --- | --- | --- |
| `answerRecordId` | string ID | 是 | Java 权威作答记录 ID；新版取 answerId，旧版需补充 |
| `examId` | string ID | 是 | Java 考试 ID |
| `questionId` | string ID | 是 | Java 权威题目 ID |
| `submittedAtMs` | integer，≥0 | 是 | Java 提交时间 Unix 毫秒；时间单位/时区由字段名固定 |
| `isCorrect` | boolean/null | 否 | Java 判分结果；客观题由 Java 判分，未知可空 |
| `earnedScore` | number/null，≥0 | 否 | Java 已得分；缺失为 `null`，不由 D 判正式成绩 |
| `maxScore` | number/null，>0 | 否 | Java 满分；缺失为 `null`；若两分值都有，已得分不得超过满分 |
| `durationSeconds` | integer/null，≥0 | 否 | Java 作答耗时秒；缺失为 `null` |
| `difficulty` | string/null | 否 | 题目难度标签；缺失为 `null`，枚举待确认 |
| `knowledgePointIds` | string[] | 否 | Java/B 权威知识点 ID；默认 `[]`；不可用知识点名称替代 |

`KnowledgeRelationInput` 字段：`relationId`、`sourceKnowledgePointId`、`targetKnowledgePointId` 为必填 ID；`relationType` 取 `PREREQUISITE/RELATED/PARALLEL`；`status` 取 `CONFIRMED/PENDING_CONFIRMATION/REJECTED`。方向定义为 `source → target`；待确认和拒绝关系不得作为确定因果依据。枚举需 B 确认。

`RetrievalEvidence` 复用公共资源契约：必填 `resourceId`、`resourceVersion`、`chunkId`、`content`、`sourceLocator`（定位字段可空）、`evidenceId`、`rank`、`retrievalTraceId`；`retrievalScore`、`rerankScore` 可空。资源版本沿用 A/Java 原值；来源定位至少保留页码、幻灯片、视频时间或段落中实际可得的位置。不得只传无来源定位的摘要。

### 3.3 D 新增的内部调用方式

- `generate_from_bank(request, constraints, *, authorized_course_id, points_by_question)` 接收 GenerateRequest、PaperConstraint、授权课程 ID 和题目 ID 到知识点 ID 元组的映射，均必填。返回 PaperGenerationResult。调用方先筛选题库、解释自然语言和难度要求并形成明确约束。总分或题数冲突、空库和非法 ID 抛出 ValueError。每套题都复核 ID，若多套仅部分成功须先检查 diagnostic.feasible。
- `from_test_records(request, *, authorized_course_id, facts)` 接收 AnalysisRequest、授权课程 ID 和同一学生范围内按 (paperId, ts, qid) 查找的 AnswerFacts，均必填。补充作答 ID、考试 ID、课程和知识点 ID，得分、满分及难度可空。未确定 answers[].score 含义前不用于计分。映射缺失、重复或越界时拒绝，返回值为 LearningAnalysisInput。
- `await analyze_course(data, *, authorized_course_id, principal, graph, retrieval)` 需要 LearningAnalysisInput、授权课程 ID、VerifiedUserContext、KnowledgeGraphService 和 RetrievalApplicationService。可选 learning 为 LearningService，timeout_seconds 默认 5。返回 LearningAnalysisReport。调用方先授权个人或班级，在线查询替换原关系和资料。仅查询薄弱点的一跳已确认先修，图谱版本变化抛出 ConflictError，课程不匹配抛出 AuthorizationError。未命中、无定位或超时均不编造推荐。

### 3.4 Java 返回适配与限制

[学生组卷页面](../../frontend/src/student/paper-gen.vue) 的 AI 入口只发送 requirement。当前 EduAiService 按学生个人题库读取候选，未按教师的知识点分值预筛。D 的调用方需要先提供经过确认的结构化要求和授权范围，不能把自由文本直接当作分值约束。以下能力只在 Python 内部提供，未注册生产路由。

| 入口 | 必填输入 | 返回与失败处理 |
| --- | --- | --- |
| [generate_java_response](../../python-service/app/modules/paper_generation/java_snapshot.py) | 与 generate_from_bank 相同 | 单套成功返回 GenerateResponse，questionIds 只取本次候选编号。空库或不可行返回空数组，沿用 Java 的手工选题提示。多套、无效编号、总分或题量冲突抛出 ValueError。详细缺口由 generate_from_bank 的 diagnostic 保留。 |
| [student_response](../../python-service/app/modules/learning_analytics/java_snapshot.py) | report 为 LearningAnalysisReport，authorized_course_id 为授权课程字符串，point_names 为课程内知识点 ID 到名称的映射 | 返回 AnalysisResponse 的 report.full 文本。缺名称用序号，缺评分不推测掌握度，无记录时返回提示。拒绝班级报告和课程不匹配。调用方必须先验证学生本人及其记录范围。 |

从 [Java 合成请求](../../python-service/docs/fixtures/contracts.json) 选择 paper_generate 和 analysis 两项，按 [适配测试](../../python-service/tests/test_d_java_responses.py) 补充可信上下文。组卷示例指定单选 1 题、总分 5 分，学情示例补充得分及满分均为 5。对应的[四份返回样例](../../python-service/tests/fixtures/paper_learning/java_responses.json) 包含成功、无题、个人报告和空记录。最外层的四个名称仅用于区分用例，实际每次只返回对应的值。

## 4. 返回数据结构

- `PaperGenerationResult`: `drafts: PaperDraft[]`、`diagnostic: ConstraintDiagnostic`。
- `PaperDraft`: `paperDraftId`、`courseId`、`candidateSetVersion`、`variantIndex`、`selectedQuestionIds[]`、`selectedQuestions[]`、`totalScore`、`durationMinutes`、`constraintCheck`、`algorithmName`、`algorithmVersion`、`randomSeed`。ID 必须来自输入候选快照；草稿不是正式试卷。
- `ConstraintCheck`: 总分、题型数量、知识点覆盖、候选归属、无重复、重合率六项校验布尔值，以及目标点实得分值 `actualKnowledgePointScores`（无目标时为空对象）、实际总分/题型数/难度比例/覆盖知识点。
- `ConstraintDiagnostic`: `feasible`、`hardConstraintViolations[]`、`softConstraintWarnings[]`、`missingKnowledgePoints[]`、`candidateShortages`、`relaxationSuggestions[]`、`diagnosticSummary`。诊断结果是正常业务结果，不等同 HTTP 错误。
- `LearningAnalysisReport`: `analysisId`、`scope`、`courseId`、`sourceExamIds[]`、`sourceAnswerRecordIds[]`、`masteryItems[]`、`weaknesses[]`、`prerequisiteFindings[]`、`recommendations[]`、`learningPlan`、`dataRangeMs`、`warnings[]`、`algorithmVersion`。
- `MasteryItem`: `knowledgePointId`、`accuracy`、`scoreRate`、`difficultyWeightedScore`、`averageDurationSeconds`、`trend`、`sampleCount`、`insufficientData`、`missingFields[]`。样本不足时比率/趋势允许 `null`。
- `WeaknessFinding`: `knowledgePointId`、`scoreRate`、`sampleCount`、`sourceQuestionIds[]`、`sourceAnswerRecordIds[]`、`confidence`。
- `PrerequisiteFinding`: 弱项和先修点 ID、`relationId`、关系状态、`possibleUpstreamCause`、证据题 ID、解释。
- `LearningRecommendation`: `recommendationType` (`RESOURCE/PRACTICE`)、`targetId`、`knowledgePointId`、`reason`、来源作答 ID，及资源证据或练习题对象之一。
- `LearningPlan`: `courseId`、顺序 `steps[]` 与 `warnings[]`；每步含知识点、原因、来源作答 ID、资源证据 ID 和练习题 ID。

## 5. 异常、失败与权限

| 情况 | 当前 D 行为 | 跨团队待确认 |
| --- | --- | --- |
| JSON/Schema 类型错误、必填字段缺失、额外字段 | Pydantic 校验失败；若由 HTTP 层接入应映射公共 `VALIDATION_ERROR`，当前 D 无 HTTP 路由 | 最终状态码、统一错误 Envelope、字段错误细节 |
| 组卷约束非法、候选不足、缺必考知识点、未找到解、搜索预算耗尽 | 返回 `PaperGenerationResult`，`diagnostic.feasible=false` 并说明缺口；预算耗尽不声称已证明无解 | Java UI/业务层如何呈现不可行诊断和是否允许教师调整 |
| 候选题重复 ID | 返回不可行诊断，不开始求解 | Java 是否在提供快照前拒绝重复 ID |
| 作答 ID 重复、得分超过满分 | 输入校验失败 | Java 错误映射/坏记录处置 |
| 空作答/缺少分析字段 | 返回报告，记录样本不足/缺失字段；不从内容猜值 | 零样本报告的 Java 展示策略及缺字段是否应被拒绝 |
| 没有 A 资源证据或练习候选 | 不生成对应推荐并添加提示 | A/Java 是否将“无结果”和“服务不可用”区分 |
| 未授权课程/学生/班级/候选 | D 不把请求体 ID 当权限凭据；上游 Java 必须先鉴权并过滤授权快照 | Java 传递的可信主体/范围、服务认证与越权错误码 |
| A/B/Java 依赖不可用、超时、重试 | 纯计算入口不访问外部服务。analyze_course 对 A/B 每次调用默认等待 5 秒，超时保留统计并提示，不重试，鉴权失败向上传递 | 编排层超时、可重试错误、幂等键、降级/HTTP 错误响应 |

真实学生个人信息不应进入 D 快照或日志；只传完成计算所需的去身份化作答事实。Python 结果仅为草稿/分析建议，正式组卷、成绩、档案、保存与发布均由 Java 负责。权限与范围必须由可信上游保证。

## 6. 合成 JSON 样例

以下样例均来自本仓库固定合成夹具，并用当前 Service 实际执行生成。它们只证明当前内部模型形状，不代表真实 Java/A/B 报文已确认。

- 组卷输入：[paper_generation.json](../../python-service/tests/fixtures/paper_learning/paper_generation.json)；输出：[paper_generation_output.json](../../python-service/tests/fixtures/paper_learning/paper_generation_output.json)。
- 学情输入：[learning_analysis.json](../../python-service/tests/fixtures/paper_learning/learning_analysis.json)；输出：[learning_analysis_output.json](../../python-service/tests/fixtures/paper_learning/learning_analysis_output.json)。

样例分别覆盖候选快照与约束、组卷诊断和草稿；去身份化作答、确认关系、版本化资源证据与来源定位、练习候选、掌握度/薄弱点/建议/学习计划。所有 ID 均为 fixture ID，不是真实用户数据。

知识点分值与比例混合组卷的[输入](../../python-service/tests/fixtures/paper_learning/point_budget.json)和[输出](../../python-service/tests/fixtures/paper_learning/point_budget_output.json)展示总分 10 分，栈 5 分，队列占 50%。

## 7. 对齐结论与待办

| 对齐项 | 当前结论 | 负责人/下一步 |
| --- | --- | --- |
| D 内部 Schema、服务方法及返回模型 | 可从现有代码核对，清单按当前实现描述 | D 维护；若修改需同步本文件、测试和样例 |
| Java 候选题正式 DTO、约束字段、候选集版本 | 教师新版样例已通过本地 HTTP 验证 | 已核对 Java 路径，待实际服务联调 |
| Java 作答 DTO | 新版学生样例已在 D 内验证 | 待核对线上请求与未批改场景 |
| B 图谱关系公共查询与 ID/版本 | 已验证先修方向与状态 | B 与 Java 核对正式知识点 ID |
| A 检索 Service 与证据版本/定位 | 复用公共 `RetrievalEvidence` 模型；真实字段映射待确认 | A 确认方法、无命中/无定位行为、证据版本来源 |
| D 学情阈值及难度权重 | 当前 0.60 薄弱阈值、3 条最低样本是可配置基线，不是教研定论 | 教研/负责人确认公式、阈值、难度映射 |
| 传输协议、错误码、鉴权及 Agent 工具形状 | 统一应用按配置开放教师组卷和个人学情；公共 API/Agent 形状未由本清单定案 | 平台/技术负责人牵头统一确认，不由 D 单方修改公共 Schema |
| Mock 与跨模块契约测试 | 已用合成 Java 报文和 A/B 服务验证 D，覆盖空结果、依赖超时、跨课程拦截与图谱版本变化 | 真实 Java、正式图谱与生产索引仍需联调 |

任何公共字段变更须写明原因、影响范围、旧版本兼容方式，先由相关模块/负责人审核，再更新双方样例与契约测试。本稿不授权 D 单方修改公共 Schema。

## Java 新版学生学情样例

D 内部入口为 `app.modules.learning_analytics.java_analysis.StudentAnalysisRequest.model_validate(payload).analyze(authorized_course_id=course_id)`，返回 `report.full`。调用方须先确认学生记录归属和课程授权。旧离线入口保留。新版 HTTP 使用独立模型，见公共契约。

- testRecords 每条 recordId 表示学生的一次考试记录，仅在个人分析中映射到 examId。paperId 可重复。ts 按毫秒读取。
- answers 的 answerId、qid、pointId 分别对应逐题记录、题目、单个知识点。courseId 须匹配授权课程。point 仅用于显示。
- 试卷用 earnedScore/fullScore，accuracy 按百分制得分率读取。正确率用 correctCount 除以 questionCount，零题显示暂无。逐题用 gotScore/fullScore、correct、timeSeconds，缺失的得分、判分或耗时保留为空。不能据此推断未答或未批改。
- 明细少于总题数时提示统计范围。重复 recordId、越权或分值越界拒绝处理。合成用例见 [新版作答测试](../../python-service/tests/test_d_java_analysis.py)。本次样例不涵盖教师组卷。


### Java 新版个人学情接入审核稿

[合成输入与输出](../../python-service/tests/fixtures/paper_learning/java_student_analysis.json)使用 25% 得分率和 50% 正确率区分两个指标。调用方应直接传入原始 JSON 对象，先验证学生身份、记录归属和课程权限。

| 位置 | 新版个人学情输入 | 与公共 AnalysisRequest 的差异及影响 |
| --- | --- | --- |
| 根 | reportType 为 analysis 或 report，paperScope 为 all 或 papers，paperIds 为字符串列表，paperCount 为非负整数，testRecords 为数组，均必填 | 指定试卷时只接受列表内记录。重复使用试卷不合并作答 |
| 单次记录 | recordId、paperId、paperName 为字符串，ts 为非负毫秒整数，earnedScore 和 fullScore 为非负数，correctCount 和 questionCount 为非负整数，accuracy 为 0 至 100 的数，answers 为数组，均必填 | 原模型忽略新增记录标识、分值与计数。保留旧版 score、total、durationMinutes 的兼容读取，不依赖它们推算逐题分数 |
| 单题 | answerId、qid、point、pointId、courseId 为必填字符串，fullScore 为必填正数。gotScore 为可空非负数，correct 为可空布尔值，timeSeconds 为可空非负整数，后三项可省略 | 原模型强制要求 score，且 correct 和 timeSeconds 不可空。新版直接按 gotScore 和 fullScore 计算，禁止把旧 score 当成实得分 |
| 返回 | AnalysisResponse.report.full 字符串 | 沿用旧结构。逐次汇总按 ts 排序，汇总与完整明细冲突或得分率偏差超过 0.5 个百分点时提醒核对，保留 Java 原值 |

**审核建议** 影响 Java 学情请求、Python 公共校验、示例和消费端。建议在公共校验前按双方约定的版本选择模型，旧版继续走原模型和补充事实映射，新版走独立校验，禁止先用旧模型丢弃新增字段或在新版失败后静默回退。暂未修改公共模型、路由和其他业务接口。

**课程资料调用** 对已校验的 StudentAnalysisRequest 调用 await request.analyze_with_resources，必传 authorized_course_id（字符串）、principal（VerifiedUserContext）、graph（KnowledgeGraphService）、retrieval（RetrievalApplicationService），timeout_seconds 为可选正数，每次查询默认 5 秒。先分析弱项，再查询同课程已确认的先修关系及已授权资料，输出复习顺序、资料编号、版本及可用位置。图谱或检索超时保留基础统计，不编造资源。权限和图谱版本冲突向调用方抛出 AuthorizationError 和 ConflictError。输入异常为 ValueError 或 ValidationError。没有明细时不推测未答原因，空分数不计零分，显式零分保留。学生本人记录归属仍由上游验证。

真实课程知识点 ID 对应关系、未批改时的线上报文和教师组卷请求仍需联调。题目文字与知识点标签不符时由题库维护方复核，D 不自动改标签。
