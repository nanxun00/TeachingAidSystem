# Python 数据契约文档

> 文档编号：PY-CONTRACT-002 ｜ 版本：V1.0 ｜ 状态：公共契约基线（部分已实现） ｜ 整理：2026-12-02 ｜ 对象：Python 模块开发与集成人员

## 1. 目的与规则

本文档定义跨模块共享的数据结构、字段、类型、必填约束和示例。成员可在模块内部增加私有字段，公共变更由负责人审核。接口签名见 [Python Service 契约](python-services.md)，系统和对外接口分别见[契约索引](../README.md#contracts)。

来源标记： - `[需求]`：原始《教学辅助系统需求文档》明确提出。 -
`[ADR]`：当前已确认的 ADR-001～ADR-022。 - `[建议]`：工程实现建议。 -
`[TBD]`：需 Java/教研/前端/团队确认。

### 1.1 通用约定

  项目          规范
  ------------- ---------------------------------------------------
  JSON 字段     camelCase
  Python 字段   snake_case
  ID            UUID 字符串为当前建议；最终格式与生成方需确认
  时间          ISO 8601 UTC，带 `Z` 或 `+00:00`
  枚举          使用稳定英文值；新增值需契约变更
  分页          `page` 从 1 开始；最大 pageSize TBD
  Schema        公共 Schema 放 `app/contracts/`，由技术负责人审核
  版本          新平台拟用 `/api/v1/`；破坏性变更需升级版本/兼容期

### 1.2 数据权威方

  -------------------------------------------------------------------------------------------------------------
  数据                                                          权威方                  Python 处理
  ------------------------------------------------------------- ----------------------- -----------------------
  userId、studentId、classId、courseId、chapterId、resourceId   Java                    只引用并通过 API
                                                                                        校验权限

  questionId、paperId、examId、attemptId、正式成绩              Java                    只读取授权数据或提交 AI
                                                                                        草稿

  knowledgePointId、relationId                                  Python 建议负责；与     图谱 ID
                                                                Java 确认后冻结         

  chunkId、documentId、taskId、sessionId、draftId               Python                  Python 生成和维护

  正式审核记录/发布状态                                         Java                    Python 消费必要结果

  AI 生成内容、分析结果、任务状态                               Python                  管理 AI 草稿和派生数据
  -------------------------------------------------------------------------------------------------------------

禁止把 Java 权威实体复制为 Python 可随意修改的第二份真相。

## 2. 公共身份与响应结构

### 第一批实现范围（2026-12-01）

`app/contracts/common.py` 的 `Envelope[T]`、`ErrorEnvelope`、`ErrorDetail` 和 `Page[T]` 供新平台使用。输出 JSON 使用 camelCase，内部构造支持 snake_case。分页的 `total`、Envelope 的 `data` 必须出现且可以为 null。错误详情仅用于可公开的字段名和原因，HTTP 适配器省略未经筛选的详情。已匹配的平台操作在成功和失败时均从追踪中间件取得同一请求 ID。

系统 GET 继续使用 `app/schemas/response.py` 的三字段响应，并在响应头返回 ID。五路使用 `app/schemas/ai_contracts.py` 的顶层业务字段。TASK-002 领域调用方用 `snapshot.validate_output_ids(response.question_ids)` 检查建快照时的 ID 集；既有 Java DTO 的请求校验入口继续可用。

### 2.1 VerifiedUserContext

第一批的 `ServiceIdentity`、`VerifiedUserContext` 和 `DelegatedOperation` 分别表示服务、用户及指定操作与资源。`VerifiedDelegation` 组合三者。身份相关契约冻结字段，角色、权限和 audience 存为 tuple。类型验证保证数据形状，身份的可信性来自验证器校验凭据与委托绑定的过程。生产 JWT 验证器待接入。

由 Python JWT 验证层从已验证 Token 构造；禁止把请求 Body 中自报的
userId/role 当作身份依据。

  字段            类型            必填 说明
  --------------- ------------- ------ ------------------------------
  userId          string            是 Java 用户 ID `[ADR]`
  roles           string\[\]        是 角色枚举由 Java 确认 `[TBD]`
  permissions     string\[\]        否 权限声明，仍需资源级校验
  tenantId        string/null       否 多租户预留 `[建议]`
  tokenIssuer     string            是 JWT `iss`
  tokenAudience   string\[\]        是 JWT `aud`
  expiresAt       datetime          是 Token 过期时间
  requestId       string            是 请求追踪 ID
  sessionId       string/null       否 Agent 会话 ID

### 2.2 API Envelope

成功响应：

``` json
{
  "code": "SUCCESS",
  "message": "操作成功",
  "data": {
    "taskId": "11111111-1111-4111-8111-111111111111",
    "status": "QUEUED"
  },
  "requestId": "22222222-2222-4222-8222-222222222222"
}
```

字段：`code:string` 必填；`message:string` 必填；`data:object|null`
必填；`requestId:string` 必填。

错误响应：

``` json
{
  "code": "RESOURCE_NOT_FOUND",
  "message": "指定教学资源不存在或不可访问",
  "data": null,
  "requestId": "22222222-2222-4222-8222-222222222222",
  "details": [
    {
      "field": "resourceId",
      "reason": "not_found"
    }
  ]
}
```

`details` 可选；不得泄漏 Token、密钥、内部 SQL 或敏感学生信息。

### 2.3 分页

``` json
{
  "items": [],
  "page": 1,
  "pageSize": 20,
  "total": 0,
  "hasNext": false
}
```

字段：`items:array`、`page:integer`、`pageSize:integer`、`total:integer|null`、`hasNext:boolean`，均必填。

## 3. 教学资源与文档契约

`app/contracts/resources.py` 已实现资源、文档、Chunk Set、Chunk 和检索证据等公共类型。资源版本按字符串或整数保留，`"03"` 不会变为整数。DocumentChunk 与 RetrievalEvidence 共用资源 ID/版本、chunk ID、内容和 SourceLocator。页和幻灯片编号从 1 起，毫秒偏移及块序号可从 0 起。未知位置用空定位对象（各坐标为 null）表示。章节项目前只约束为 JSON 对象，坐标系和外部枚举与 Java 对齐后再冻结。时间输入须带时区，输出归一为 UTC。

### 3.1 ResourceRef

Java 管理资源元数据和版本；Python 接收处理所需引用。

  ----------------------------------------------------------------------------------------------------------------
  字段              类型                              必填 说明
  ----------------- ---------------- --------------------- -------------------------------------------------------
  resourceId        string                              是 Java 生成 `[需求/ADR]`

  courseId          string                              是 Java 生成

  chapterId         string/null                         否 Java 生成

  resourceType      enum                                是 `SYLLABUS/SLIDES/DOCUMENT/VIDEO/EXAM_REQUIREMENT`；与
                                                           Java 对齐 TBD

  resourceVersion   string/integer                      是 Java 资源版本；格式 TBD

  objectRef         ObjectRef                           是 MinIO 对象引用

  fileName          string                              是 原始文件名

  mimeType          string                              是 MIME 类型

  checksum          string/null                         否 文件完整性校验值

  uploadedAt        datetime                            否 上传时间
  ----------------------------------------------------------------------------------------------------------------

### 3.2 ObjectRef（MinIO）

  字段          类型            必填 说明
  ------------- ------------- ------ --------------------
  bucket        string            是 Bucket 名称 TBD
  objectKey     string            是 对象 Key
  versionId     string/null       否 启用版本控制时填写
  checksum      string/null       否 校验值
  sizeBytes     integer           否 文件大小
  contentType   string            否 MIME 类型

公共契约不长期保存公开永久 URL。跨服务读取使用受控凭据或短时预签名
URL；具体策略 TBD。

### 3.3 ParsedDocument

  字段              类型               必填 说明
  ----------------- ---------------- ------ -------------------------------
  documentId        string               是 Python 生成
  resourceId        string               是 Java 原始资源 ID
  courseId          string               是 Java 课程 ID
  resourceVersion   string/integer       是 原始资源版本
  parserName        string               是 解析器名称
  parserVersion     string               是 解析器版本
  status            enum                 是 `PROCESSING/SUCCEEDED/FAILED`
  title             string/null          否 文档标题
  sections          array                是 章节结构
  pageCount         integer/null         否 页数
  slideCount        integer/null         否 幻灯片数
  transcriptRef     ObjectRef/null       否 视频转写产物
  createdAt         datetime             是 创建时间

### 3.4 DocumentChunkSet

同一资源版本可以并存多个 Chunk Set，但同一时刻只有一个 `ACTIVE`。切分配置变化会生成新的 `chunkSetId` 和 Chunk ID，不改变 `documentId`；旧 Set 保留并可通过显式操作回滚。

  字段              类型                 必填 说明
  ---------------- --------------------- ---- ------------------------------------------------
  chunkSetId       string                是 Python 生成的稳定版本集合 ID
  documentId       string                是 ParsedDocument ID
  resourceId       string                是 Java 原始资源 ID
  resourceVersion  string/integer        是 原始资源版本
  courseId         string                是 课程 ID
  chunkerName      string                是 切分算法名称
  chunkerVersion   string                是 切分算法版本，不包含配置指纹
  chunkConfigHash  string                是 规范化切分配置的 SHA-256 指纹
  status           enum                  是 `BUILDING/INDEXING/READY/ACTIVE/SUPERSEDED/FAILED`
  createdAt        datetime              是 创建时间
  activatedAt      datetime/null         否 最近一次成为 Active 的时间

状态约束：

- 新切分结果先以 `READY` 保存，不能因重复导入而产生第二份同 ID 结果。
- 保存新 Set 不会自动激活，包括文档的首个 Set；默认 Chunk 查询在无 Active 时返回不可用。
- Set 必须显式激活；激活时旧 Active 变为 `SUPERSEDED`，同一文档最多一个 Active。
- 回滚到旧 `SUPERSEDED` Set 时，当前 Active 同样变为 `SUPERSEDED`。
- `FAILED` Set 不得激活。
- `READY` 表示切分结果已完整持久化、可由索引流程读取，但尚不可作为默认检索数据；
  只有调用方完成所需验证并显式激活后才能成为 `ACTIVE`。

### 3.5 SourceReference

`SourceReference` 是任务书要求的公共来源对象，由 A 提供给 B/C/D：

  字段              类型                 必填 说明
  ---------------- --------------------- ---- ----------------------------
  resourceId       string                是 Java 原始资源 ID
  resourceVersion  string/integer        是 原始资源版本，保留 `"03"` 等原值
  courseId         string                是 课程 ID
  chapterId        string/null           否 章节 ID
  sourceLocator    SourceLocator         是 页码、幻灯片、段落、时间戳或 bbox

公共 `DocumentChunk` 和 `RetrievalEvidence` 输出 `sourceReference`。现有
resource/version/locator 字段继续保留以兼容已有消费者；Pydantic 会从这些字段
派生并校验 `sourceReference`，手填不一致时拒绝。新增公共模型待负责人最终审核。

### 3.6 DocumentChunk

这是 Knowledge Engine、Knowledge Graph、Question AI、Learning Analytics
之间的重要公共契约。

  字段              类型               必填 说明
  ----------------- ---------------- ------ -------------------
  chunkId           string               是 Python 生成
  chunkSetId        string               是 所属 Chunk Set
  chunkConfigHash   string               是 生成该 Chunk 的规范化配置指纹
  documentId        string               是 ParsedDocument ID
  resourceId        string               是 Java 原始资源 ID
  resourceVersion   string/integer       是 原始资源版本
  courseId          string               是 课程 ID
  chapterId         string/null          否 章节 ID
  parentChunkId     string/null          否 父 Chunk
  chunkIndex        integer              是 文档内顺序
  content           string               是 清洗文本
  contentHash       string               是 内容指纹
  sectionPath       string\[\]           否 标题/章节路径
  sourceReference   SourceReference      是 标准来源对象，由资源字段和 sourceLocator 派生
  sourceLocator     SourceLocator        是 原文定位
  chunkerName       string               是 切分策略
  chunkerVersion    string               是 切分版本
  metadata          object               否 受控扩展字段
  createdAt         datetime             是 创建时间

`SourceLocator`：

  ----------------------------------------------------------------------------------------------
  字段                              类型                               必填 说明
  --------------------------------- ----------------- --------------------- --------------------
  pageStart/pageEnd                 integer/null                         否 PDF/Word 页码

  slideStart/slideEnd               integer/null                         否 PPT 页码

  timestampStartMs/timestampEndMs   integer/null                         否 视频时间戳，毫秒

  paragraphIndex                    integer/null                         否 段落序号

  boundingBox                       number\[\]/null                      否 解析器提供的
                                                                            `[x1,y1,x2,y2]`；
                                                                            MinerU 使用页面
                                                                            归一化坐标
  ----------------------------------------------------------------------------------------------

根据资源类型使用适当定位字段。若源文件无法定位，必须明确标记不可定位，不得伪造页码或时间戳。

示例：

``` json
{
  "chunkId": "33333333-3333-4333-8333-333333333333",
  "chunkSetId": "55555555-5555-4555-8555-555555555555",
  "chunkConfigHash": "9f6f86c913d4ba2be5f6452f2a79dd7c3c011c29f2fb2c17fc50c29fdfc34c42",
  "documentId": "44444444-4444-4444-8444-444444444444",
  "resourceId": "resource-1001",
  "resourceVersion": 3,
  "courseId": "course-2001",
  "chapterId": "chapter-03",
  "parentChunkId": null,
  "chunkIndex": 12,
  "content": "红黑树是一种自平衡二叉搜索树……",
  "contentHash": "sha256:example",
  "sectionPath": ["数据结构", "树", "红黑树"],
  "sourceReference": {
    "resourceId": "resource-1001",
    "resourceVersion": 3,
    "courseId": "course-2001",
    "chapterId": "chapter-03",
    "sourceLocator": {
      "pageStart": 35,
      "pageEnd": 36,
      "slideStart": null,
      "slideEnd": null,
      "timestampStartMs": null,
      "timestampEndMs": null,
      "paragraphIndex": 4,
      "boundingBox": [0.11, 0.29, 0.88, 0.43]
    }
  },
  "sourceLocator": {
    "pageStart": 35,
    "pageEnd": 36,
    "slideStart": null,
    "slideEnd": null,
    "timestampStartMs": null,
    "timestampEndMs": null,
    "paragraphIndex": 4,
    "boundingBox": [0.11, 0.29, 0.88, 0.43]
  },
  "chunkerName": "structure_aware",
  "chunkerVersion": "1.0.0",
  "metadata": {},
  "createdAt": "2026-11-30T12:00:00Z"
}
```

### 3.7 RetrievalEvidence / RetrievalResult

`RetrievalEvidence` 字段： - `evidenceId:string` 必填 - `chunkId:string`
必填 - `resourceId:string` 必填 - `resourceVersion:string|integer`
必填 - `courseId:string` 必填 - `chapterId:string|null` 可选 -
`content:string` 必填 - `sourceReference:SourceReference` 必填 -
`sourceLocator:SourceLocator` 必填 -
`retrievalScore:number|null` 可选 - `rerankScore:number|null` 可选 -
`rank:integer` 必填 - `retrievalTraceId:string` 必填

`RetrievalResult`：`query`、`courseId`、`evidences[]`、`strategy`、`indexVersion`、`embeddingModelVersion`、`durationMs`、`warnings[]`。

RAG 引用必须能回到
`resourceId + resourceVersion + sourceLocator`，不能只保存模型生成的引用文字。

## 4. 知识图谱契约

### 4.1 KnowledgePoint

  ---------------------------------------------------------------------------------------------------------------
  字段                  类型                              必填 说明
  --------------------- ---------------- --------------------- --------------------------------------------------
  knowledgePointId      string                              是 Python ID；生成策略与 Java 确认 TBD

  courseId              string                              是 Java 课程 ID

  name                  string                              是 知识点名称

  description           string/null                         否 描述

  chapterId             string/null                         否 Java 章节 ID

  weight                number/null                         否 考核权重，范围 TBD

  confidence            number/null                         否 抽取置信度

  status                enum                                是 `PENDING_CONFIRMATION/CONFIRMED/MERGED/DISABLED`

  sourceChunkIds        string\[\]                          否 来源 Chunk

  graphVersion          string                              是 图谱版本

  createdAt/updatedAt   datetime                            是 时间
  ---------------------------------------------------------------------------------------------------------------

### 4.2 KnowledgeRelation

字段：`relationId:string`、`courseId:string`、`sourceKnowledgePointId:string`、`targetKnowledgePointId:string`、`relationType:enum`、`confidence:number|null`、`sourceChunkIds:string[]`、`graphVersion:string`、`status:enum`。

`relationType`
建议枚举：`PREREQUISITE/SUCCESSOR/CONTAINS/PART_OF/RELATED/PARALLEL`；状态：`PENDING_CONFIRMATION/CONFIRMED/REJECTED`。方向语义、包含/从属是否分开建边由成员
B 提案并审核。

## 5. 智能题库契约

### 5.1 QuestionDraft

正式题库由 Java 管理；此结构仅代表 Python 生成的草稿。

  字段                类型                               必填 说明
  ------------------- ---------------------------- ---------- ------------------------
  draftId             string                               是 Python 生成
  courseId            string                               是 Java 课程 ID
  chapterIds          string\[\]                           否 章节引用
  questionType        enum                                 是 题型
  stem                RichContent                          是 题干富文本
  options             Option\[\]                     条件必填 选择/匹配等题型
  answer              object                               是 标准答案结构，敏感字段
  explanation         RichContent/null                     否 解析
  score               number                               是 分值
  difficulty          number/null                          否 难度系数，范围 TBD
  discrimination      number/null                          否 区分度，算法 TBD
  knowledgePointIds   string\[\]                           是 至少一个知识点
  sourceEvidence      RetrievalEvidence\[\]                否 生成依据
  qualityReport       QuestionQualityReport/null           否 质量评估
  duplicateCheck      DuplicateCheckResult/null            否 查重结果
  modelTraceId        string/null                          否 模型调用追踪
  createdAt           datetime                             是 创建时间

题型至少覆盖原始需求中的单选、多选、判断、填空、匹配、排序，并预留简答、论述。每种题型的
`answer` 子结构由成员 C 提案后冻结。`RichContent` 建议结构化
JSON，支持文本、公式、图片、表格；与前端的富文本协议 TBD。

### 5.2 DuplicateCheckResult

字段：`isSuspectedDuplicate:boolean`、`threshold:number`（需求默认
0.85）、`candidates:DuplicateCandidate[]`、`checkedAt:datetime`。候选项包含
Java `questionId`、`similarity`、匹配字段和可用的版本信息。

### 5.3 QuestionQualityReport

建议包含
`overallStatus`、`checks[]`、`answerConsistency`、`knowledgeAlignment`、`difficultyAssessment`、`issues[]`、`reviewRequired`。评分维度和权重
TBD；LLM 分数不能替代确定性答案校验。

## 6. 主观题评阅契约

### 6.1 GradingRequest

字段：`submissionId`（Java 作答提交 ID）、`questionId`（Java 题目
ID）、`studentAnswer:RichContent`、`referenceAnswer:RichContent|null`、`rubric:RubricItem[]`、`maxScore:number`、`courseId`、`requestVersion`。学生答案属于敏感数据。

### 6.2 GradingSuggestion

字段：`suggestionId`、`submissionId`、`questionId`、`suggestedScore`、`maxScore`、`criterionResults[]`、`feedback`、`confidence`、`needsHumanReview`、`reviewReasons[]`、`modelTraceId`、`createdAt`。

`suggestedScore` 不是正式成绩；Python 不写 Java
正式成绩表，不直接发布成绩。教师终审分、调整理由和审核记录由 Java 管理。

## 7. 智能组卷契约

### 7.1 PaperGenerationRequest

  ---------------------------------------------------------------------------------------------------
  字段                      类型                              必填 说明
  ------------------------- ---------------- --------------------- ----------------------------------
  courseId                  string                              是 Java 课程 ID

  examRequirementId         string/null                         否 Java 考试要求 ID

  totalScore                number                              是 目标总分

  durationMinutes           integer                             否 考试时长

  questionCount             integer                             否 总题量

  typeDistribution          object                              是 各题型数量/分值配比

  requiredKnowledgePoints   array                               否 必考知识点及权重

  difficultyDistribution    object                              否 易/中/难目标比例

  maxOverlapRatio           number                              否 与近期试卷最大重复比例，需求默认
                                                                   ≤0.10

  candidateQuestionIds      string\[\]                          否 候选题 ID

  candidateSetVersion       string/null                         否 候选集快照版本

  variants                  integer                             否 备选试卷数量

  seed                      integer/null                        否 可复现随机种子
  ---------------------------------------------------------------------------------------------------

硬约束与软约束必须分开表达；优先级、缺省值和容差 TBD。

### 7.2 PaperDraft

字段：`paperDraftId`、`courseId`、`selectedQuestionIds[]`、`totalScore`、`durationMinutes`、`constraintSummary`、`difficultySummary`、`knowledgeCoverage`、`overlapReport`、`diagnostic`、`algorithmName`、`algorithmVersion`、`createdAt`。

PaperDraft 不是 Java 正式 Paper。正式保存、模板复用和发布由 Java 完成。

### 7.3 ConstraintDiagnostic

字段：`feasible`、`hardConstraintViolations[]`、`softConstraintWarnings[]`、`missingKnowledgePoints[]`、`candidateShortages[]`、`relaxationSuggestions[]`、`diagnosticSummary`。

硬约束不可满足时，返回不可行和缺口，不得伪造满足条件的试卷。

## 8. 学情分析契约

### 8.1 LearningAnalysisRequest

建议字段：`scope`（`STUDENT/CLASS`）、`studentId` 或
`classId`、`courseId`、`examIds[]`、`dateRange`、`answerRecordCursor`、`includeRecommendations`。作答/成绩数据由
Java API 按当前用户权限返回。

### 8.2 LearningAnalysis

字段： - `analysisId`：Python 生成。 - `scope`：`STUDENT/CLASS`。 -
`studentId/classId`：按 scope 条件必填，Java ID。 - `courseId`：Java
课程 ID。 - `sourceExamIds[]`、`sourceAnswerRecordIds[]`：数据来源。 -
`masteryItems[]`：知识点掌握度指标。 - `weaknesses[]`：薄弱点。 -
`prerequisiteFindings[]`：先修归因。 -
`recommendations[]`：资源/练习建议。 -
`evidenceRefs[]`：数据/证据引用。 - `algorithmVersion`、`createdAt`。

`MasteryItem` 建议含
`knowledgePointId`、`accuracy`、`difficultyWeightedScore`、`trend`、`sampleCount`、`insufficientData`。公式、权重、阈值由教研确认
TBD。

`Recommendation` 应含
`recommendationType`、`targetId`、`reason`、`priority`、`sourceEvidence`；资源推荐需保留页码/视频时间戳。Python
生成分析结果，Java 保存正式学情档案。

## 9. AI Task 与 TaskEvent

### 9.1 AITask

字段：`taskId`（Python ID）、`taskType`、`status`、`ownerUserId`（Java
用户
ID）、`tenantId`（预留）、`resourceRef`、`idempotencyKey`、`attempt`、`maxAttempts`、`progress`（0～100
或
null）、`currentStage`、`resultRef`、`error`、`createdAt`、`updatedAt`、`startedAt`、`finishedAt`。

状态：`PENDING`、`QUEUED`、`RUNNING`、`WAITING_APPROVAL`、`SUCCEEDED`、`FAILED`、`CANCELLED`。重试状态表达方式在实现前冻结。

### 9.2 TaskEvent

字段：`eventId`、`taskId`、`eventType`、`sequence`、`occurredAt`、`stage`、`progress`、`message`、`payload`。每类事件
payload 必须有明确 Schema。

第一批实现位于 `app/contracts/tasks.py`。`TaskAccepted` 包含 taskId、status、statusUrl 和 eventsUrl。AITask 使用上述七个状态，本批只校验数据形状、时间与数值范围。TaskEvent 顶层承载阶段、进度和安全消息。供离线消费的最小 payload 如下，事件类型与 payload 不匹配会被拒绝。

| eventType | 本批 payload |
|---|---|
| TASK_CREATED、READY、PROGRESS、WAITING_APPROVAL、CLOSE | 空对象 |
| DELTA | `{"text":"增量文本"}` |
| FINAL | `{"resultRef":"结果引用"}`，引用可为 null，摘要可放顶层 message |
| ERROR | `{"code":"DEPENDENCY_UNAVAILABLE","message":"安全摘要"}` |

事件传输、游标、重放与任务状态迁移留待 Task Runtime 批次。本节的 payload 约束是 Python 离线实现口径，跨端发布需再对照消费者。

## 10. SSE 事件契约

  事件               语义
  ------------------ ------------------------
  TASK_CREATED       任务创建成功
  READY              执行开始/流准备完成
  PROGRESS           阶段和进度
  DELTA              面向用户的增量文本
  WAITING_APPROVAL   等待人工审核
  FINAL              最终结果摘要或结果引用
  ERROR              安全错误信息
  CLOSE              当前事件流关闭

示例：

``` text
id: 17
event: PROGRESS
data: {"taskId":"11111111-1111-4111-8111-111111111111","stage":"embedding","progress":45,"message":"正在建立向量索引"}
```

要求：支持 `Last-Event-ID`；SSE 断开不代表后台任务取消；`CLOSE`
不是业务成功状态；不通过 DELTA 暴露隐藏推理或敏感数据。事件保留期 TBD。

## 11. ModelCallRecord

建议字段：`traceId`、`requestId`、`taskId`、`userId`（受控/脱敏）、`provider`、`model`、`capability`、`taskType`、`inputTokens`、`outputTokens`、`latencyMs`、`status`、`errorCode`、`estimatedCost`、`createdAt`。

默认不保存完整
Prompt/Completion；如需采样保存，必须脱敏、授权并配置保留期限。

## 12. 统一错误码建议

  code                       HTTP 含义
  ------------------------ ------ ----------------------
  VALIDATION_ERROR            422 请求字段不合法
  UNAUTHENTICATED             401 Token 无效/过期
  PERMISSION_DENIED           403 无资源权限
  RESOURCE_NOT_FOUND          404 资源不存在或不可访问
  CONFLICT                    409 状态/幂等冲突
  TASK_NOT_FOUND              404 任务不存在
  TASK_NOT_CANCELLABLE        409 当前任务不可取消
  CONSTRAINT_UNSATISFIED      422 组卷硬约束不可满足
  MODEL_UNAVAILABLE           503 模型不可用
  DEPENDENCY_UNAVAILABLE      503 外部依赖不可用
  RATE_LIMITED                429 请求/模型额度受限
  INTERNAL_ERROR              500 未预期内部错误

## 13. 契约变更与待确认事项

-   公共 Schema 集中放 `app/contracts/`；模块私有 Schema
    由模块负责人维护。
-   公共 Schema 变更需技术负责人审核，并更新本文档、OpenAPI 和契约测试。
-   破坏性变更提升 API/Schema 版本或提供兼容期。
-   Java API 路径、字段、JWT Claims、ID
    格式、题型答案结构、富文本协议、难度/掌握度公式、MinIO
    Bucket、TaskEvent 保留期均为 TBD。
-   Java 侧接口未确认前，使用 Mock Client 和 JSON fixture，不得假设 Java
    API 已存在。
