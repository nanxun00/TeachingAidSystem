# Python Service 接口文档

> 文档编号：PY-SERVICE-003 ｜ 版本：V1.0 ｜ 状态：Python 内部 Service 契约基线 ｜ 整理：2026-12-02 ｜ 对象：各模块开发者和联调人员

本文说明目标 Service 签名、调用方式和验收。可运行的平台方法见第 9 节，其他领域接口需随模块实现验收。Java REST 清单为提案，字段定义及线上/离线边界另见[公共数据契约](python-data.md)和[契约索引](../README.md#contracts)。

## 1. 设计原则

1.  Router 只处理 HTTP 层：认证、参数校验、调用 Service、转换响应。
2.  Service 承载业务逻辑，供 API、Worker、Workflow、Agent Tool
    共同复用。
3.  模块间只调用公开 Service，不调用对方 Repository、ORM Model
    或私有函数。
4.  跨模块数据使用 `app/contracts/` 中的公共 Schema。
5.  Service 方法明确参数、返回、异常、异步属性和副作用。
6.  耗时操作交给 Task Runtime；Service 提供可测试的业务能力。
7.  不在数据库事务中等待 LLM 或长时间外部网络响应。

## 2. 通用调用约定

### 2.1 身份上下文

需要用户身份的 Service 接收
`VerifiedUserContext`，或由受控依赖注入提供。禁止把请求 Body
中自行填写的 `user_id/role` 作为授权依据。

### 2.2 公共异常

第一批可导入的类位于 `app/core/exceptions.py`。下表设计名中的 ContractValidationError、UnauthenticatedError、PermissionDeniedError 分别对应实现名 `ValidationError`、`AuthenticationError`、`AuthorizationError`。已实现资源缺失、冲突、限流、依赖不可用和内部失败。临时/永久由 `ServiceError.retryable` 区分，当前仅限流与依赖暂不可用标为可重试。是否实际重放仍取决于幂等保证和调用预算。模型网关使用 ModelUnavailableError（503）；组卷专用异常类随领域能力接入。

  异常                         含义                    HTTP 映射建议
  ---------------------------- --------------------- ---------------
  ContractValidationError      输入/输出契约不合法               422
  UnauthenticatedError         未认证/Token 无效                 401
  PermissionDeniedError        无资源权限                        403
  ResourceNotFoundError        资源不存在/不可访问               404
  ConflictError                状态/幂等冲突                     409
  ConstraintUnsatisfiedError   组卷硬约束不可满足                422
  ModelUnavailableError        模型不可用                        503
  DependencyUnavailableError   外部依赖不可用                    503
  TransientServiceError        可重试临时错误               内部重试
  PermanentServiceError        不应自动重试                 失败/4xx

### 2.3 通用约定

第一批保护入口为 `require_authorized_user(target, ..., verifier, authorizer)`。Router 从受控凭据来源获取服务与委托凭据，取中间件实际 request ID，将业务请求的目标动作、资源类别与 ID 作为 target。注入的 IdentityVerifier 必须核对两份凭据及其绑定。入口核对用户有效期、请求关联及精确委托范围，ResourceAuthorizer 再检查当前主体对目标资源的权限。缺少验证器或凭据返回 401，缺少授权器或越权返回 403。测试替身仅位于 `tests/fakes/`。真实认证头、Claims、JWKS 及资源授权数据源由双方确认。

Router 调用公开 Service 并将结果交给 `success(result)`。HTTP、新平台错误渲染与输入校验在按需装配的 `platform_router()` 内完成。Service 接收类型化输入与受控身份，执行业务规则并返回 Contract。后续 Worker 重新校验当前授权，再调用相同 Service。跨模块只传公开 Contract 与 Service，禁止跨模块访问私有函数、Repository 或 ORM。外部 I/O 使用 async/await，确定性计算可使用同步函数。

-   Python 方法使用 `snake_case`；对外 JSON 使用 `camelCase`。
-   Service 返回 Pydantic Contract，不返回 ORM Model。
-   有副作用的方法支持 `idempotency_key` 或明确不可重放。
-   日志关联 `request_id/trace_id/task_id`。
-   不记录 Token、API Key、完整学生答案或敏感 Prompt。

## 3. Knowledge Engine Service（成员 A）

### 3.1 DocumentService

#### `submit_ingestion(resource: ResourceRef, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：接收 Java 资源引用，校验授权并创建解析任务。
-   输入：`resourceId/courseId/resourceVersion/objectRef/fileName/mimeType`；用户/服务上下文；幂等键。
-   返回：`TaskAccepted(taskId, status, statusUrl, eventsUrl)`。
-   异常：ContractValidationError、PermissionDeniedError、ConflictError、DependencyUnavailableError。
-   调用：API Server 创建 Task + Outbox，再由 Dispatcher 投递 Taskiq。
-   副作用：创建任务记录。

#### `execute_ingestion(task_id: str) -> ParsedDocument`

-   用途：Worker 执行解析、清洗、结构化和切分。
-   返回：ParsedDocument；Chunks 通过分页 Service 获取。
-   来源：DocumentChunk 与 RetrievalEvidence 输出任务书要求的 `SourceReference`。
-   异常：ResourceNotFoundError、DependencyUnavailableError、TransientServiceError、PermanentServiceError。
-   约束：重复执行需按 resource version/content hash/task 状态实现幂等。

当前实现状态：`DocumentApplicationService` 已实现提交、执行、幂等键冲突检查、执行前重新解析 principal、失败状态和完成后结果复用。Task 与创建事件可原子写入 Task/Outbox 表；任务支持原子 claim/lease、长任务续租、临时失败重排、永久失败、旧 claim 拒绝和 Worker 重启恢复。`DocumentTaskWorker` 消费 taskId；持久化 TaskEvent 支持状态查询与 SSE `Last-Event-ID` 重放。HTTP 适配当前显式 opt-in，正式 Java 认证、消息代理和回调仍待联调。

资源版本生命周期：`DocumentApplicationService.set_resource_version_status` 在重新校验 principal 后更新指定 `resourceId + resourceVersion`。新版本 `ACTIVE` 会原子将同资源旧 Active 版本转为 `SUPERSEDED`；`REVOKED/DELETED` 后 Document、Chunk Set 和 Chunk 查询停止返回。Java 事件传输、重试和对账尚未接入。

#### `get_document(document_id: str, principal: VerifiedUserContext) -> ParsedDocument`

-   用途：查询解析产物元数据。
-   异常：ResourceNotFoundError、PermissionDeniedError。

#### `list_chunks(document_id: str, page: int, page_size: int, principal: VerifiedUserContext, chunk_set_id: str | None = None) -> Page[DocumentChunk]`

-   用途：默认分页查询文档当前 `ACTIVE` Chunk Set；显式传入 `chunk_set_id`
    时可读取同文档的指定 `READY` 或历史 Set，供索引构建和受控审计使用。
-   异常：ResourceNotFoundError、PermissionDeniedError。

Chunk Set 管理要求：

- 同一 `documentId` 可保留多套切分结果，但只允许一套处于 `ACTIVE`。
- `DocumentApplicationService` 和 `DocumentRepository` 均提供 `list_chunk_sets`、`activate_chunk_set` 和 `rollback_chunk_set`，并允许按指定 Set 查询历史 Chunk。
- 新 Set 保存后保持 `READY`，首个 Set 也不自动激活；默认查询在没有 Active Set 时失败，必须显式激活。
- `READY` 表示切分产物完整且可由索引流程读取，不表示已通过索引验证；Document 不检查 Retrieval 内部索引。
- Repository 方法接受从已验证 principal 取得的 tenant；SQL 实现使用 tenant 复合主键隔离数据，不把 tenant 自报值写入公共 DTO。
- Document 只负责 Chunk Set 的切分配置、标识、版本、来源和持久化，不负责 Embedding、BM25、索引构建或索引验证。
- 新版本完成索引验证后再切换 Active 是 Document 与 Retrieval 的跨模块流程；具体索引实现、验证和检索默认 Active 过滤属于 Retrieval。
- 对外管理接口的权限与 HTTP 契约尚未与 Java 确认，因此暂不新增公开激活/回滚 HTTP 路由。

### 3.2 RetrievalService

#### `search(query: str, course_id: str, principal: VerifiedUserContext, top_k: int = 10, resource_ids: list[str] | None = None, filters: dict | None = None) -> RetrievalResult`

-   用途：课程知识检索，返回带来源定位的证据。
-   参数：查询文本、课程 ID、用户上下文、top_k、资源过滤条件。
-   返回：RetrievalResult，包含
    RetrievalEvidence、索引/模型版本、耗时和告警。
-   异常：ContractValidationError、PermissionDeniedError、DependencyUnavailableError、ModelUnavailableError。
-   调用：API、Question AI、Learning Analytics、Agent Tool。
-   约束：先校验课程/资源权限；不得只返回无出处的拼接文本。

#### `answer_with_evidence(query: str, retrieval_result: RetrievalResult, model_profile: str, principal: VerifiedUserContext) -> GroundedAnswer`

-   用途：基于证据生成带引用回答。
-   返回：回答、引用 evidence IDs、证据不足标记。
-   说明：建议能力；首版可由 Workflow 组合 Retrieval + Model
    Gateway，不强制独立实现。

## 4. Knowledge Graph Service（成员 B）

#### `extract_graph(document_id: str, course_id: str, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：创建知识图谱抽取任务。
-   依赖：DocumentService 公开接口。
-   异常：ResourceNotFoundError、PermissionDeniedError、ConflictError、DependencyUnavailableError。

#### `execute_graph_extraction(task_id: str) -> GraphBuildResult`

-   用途：Worker 抽取知识点、关系、置信度和来源证据。
-   返回：候选节点、关系、图谱版本、待确认数量。
-   异常：ModelUnavailableError、DependencyUnavailableError、PermanentServiceError。
-   约束：低置信度候选进入待确认状态，不能伪装为教师已确认。

#### `query_subgraph(course_id: str, knowledge_point_ids: list[str], depth: int, relation_types: list[str] | None, principal: VerifiedUserContext) -> GraphQueryResult`

-   用途：查询指定知识点及邻接关系。
-   返回：节点、关系、证据引用、图谱版本。
-   异常：PermissionDeniedError、ResourceNotFoundError、ContractValidationError。

#### `get_knowledge_point(knowledge_point_id: str, principal: VerifiedUserContext) -> KnowledgePoint`

-   用途：查询知识点。
-   异常：ResourceNotFoundError、PermissionDeniedError。

#### `apply_graph_correction(correction: GraphCorrectionCommand, principal: VerifiedUserContext, idempotency_key: str) -> GraphRevision`

-   用途：应用教师校准命令。
-   说明：教师身份、课程权限和审核流程由 Java 管理；Python
    校验上下文后更新图谱技术数据。
-   异常：PermissionDeniedError、ConflictError、ContractValidationError。
-   `[TBD]`：教师修改命令由 Java 发起还是前端经 Java 授权后调用 Python。

## 5. Question AI Service（成员 C）

#### `generate_question_drafts(request: QuestionGenerationRequest, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：创建智能出题任务。
-   输入：课程、知识点、题型、数量、难度要求、证据策略等。
-   依赖：RetrievalService、KnowledgeGraphService、Model Gateway。
-   异常：ContractValidationError、PermissionDeniedError、ConflictError、ModelUnavailableError。

#### `execute_question_generation(task_id: str) -> QuestionGenerationResult`

-   用途：执行检索、生成、答案校验、知识点匹配、查重和质量评估。
-   返回：QuestionDraft 列表、质量报告、疑似重复项和来源证据。
-   约束：输出是草稿；正式入库/审核由 Java 完成。

#### `check_duplicates(drafts: list[QuestionDraft], course_id: str, principal: VerifiedUserContext, threshold: float = 0.85) -> list[DuplicateCheckResult]`

-   用途：语义查重。
-   默认阈值 0.85 来自原始需求，且应可配置。
-   返回：疑似重复源题及相似度。
-   异常：PermissionDeniedError、DependencyUnavailableError。

#### `evaluate_quality(draft: QuestionDraft, principal: VerifiedUserContext) -> QuestionQualityReport`

-   用途：规则校验和 AI 辅助质量评估。
-   约束：确定性校验优先；LLM 评价不能替代答案正确性验证。

## 6. Grading AI Service（成员 C）

#### `submit_grading(request: GradingRequest, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：创建主观题评阅建议任务。
-   输入：submissionId、questionId、学生答案、评分标准、满分和版本。
-   返回：TaskAccepted。
-   异常：ContractValidationError、PermissionDeniedError、ConflictError。

#### `generate_grading_suggestion(task_id: str) -> GradingSuggestion`

-   用途：生成建议分、评分点达成情况和评语。
-   约束：建议分不等于正式分；教师终审、成绩保存和发布由 Java 完成。
-   异常：ModelUnavailableError、DependencyUnavailableError、PermanentServiceError。

## 7. Paper Generation Service（成员 D）

#### `submit_paper_generation(request: PaperGenerationRequest, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：创建组卷任务。
-   输入：总分、题型配比、知识点覆盖、难度分布、重复率、备选套数等。
-   依赖：JavaClient 获取候选题；KnowledgeGraphService
    提供知识关系（如策略需要）。
-   返回：TaskAccepted。
-   异常：ContractValidationError、PermissionDeniedError、ConflictError、DependencyUnavailableError。

#### `generate_paper_drafts(task_id: str) -> PaperGenerationResult`

-   用途：执行约束求解，生成一套或多套 PaperDraft。
-   返回：草稿、约束摘要、可行性诊断、算法版本。
-   异常：ConstraintUnsatisfiedError、DependencyUnavailableError、PermanentServiceError。
-   约束：不可行时返回缺口和建议，不得静默破坏硬约束。

#### `diagnose_constraints(request: PaperGenerationRequest, candidate_summary: CandidateSummary) -> ConstraintDiagnostic`

-   用途：求解前判断约束是否可满足。
-   返回：硬约束冲突、候选不足和建议。

## 8. Learning Analytics Service（成员 D）

#### `submit_student_analysis(request: LearningAnalysisRequest, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：创建个人学情分析任务。
-   依赖：JavaClient 获取授权作答/成绩；Knowledge Graph
    获取先修关系；Knowledge Engine 获取资源证据。

#### `submit_class_analysis(request: LearningAnalysisRequest, principal: VerifiedUserContext, idempotency_key: str) -> TaskAccepted`

-   用途：创建班级分析任务。
-   约束：仅教师/授权人员可访问对应班级，必须做资源级校验。

#### `execute_learning_analysis(task_id: str) -> LearningAnalysis`

-   用途：计算掌握度、薄弱点、趋势、先修归因和建议。
-   约束：样本不足时明确标记；正式档案由 Java 保存。

## 9. 公共平台 Service

当前可用的方法及装配示例见 [Python README](../../python-service/README.md#成员接入)。下表描述完整目标接口。本批网关接受消息序列或文本批次，由 Settings 选择模型，返回 ChatResult 或 EmbeddingResult。服务级错误使用已有 MODEL_UNAVAILABLE、RATE_LIMITED 分类。结构化输出、工具策略、流式输出、重排与多模型路由随具体用例开发。

### 9.1 ModelGateway

  ------------------------------------------------------------------------------------------------------------------------------------------------
  方法              参数                                                              返回                          异常/约束
  ----------------- ----------------------------------------------------------------- ----------------------------- ------------------------------
  `chat`            messages、model_profile、response_schema、tool_policy、metadata   ChatResult                    能力不兼容、模型不可用、限流

  `stream`          messages、model_profile、metadata                                 AsyncIterator\[ModelDelta\]   流中断可识别

  `embed`           texts、embedding_profile                                          EmbeddingResult               向量维度/模型版本一致

  `rerank`          query、documents、reranker_profile                                RerankResult                  返回排序和分数

  `resolve_model`   task_type、tenant_id、required_capabilities                       ResolvedModel                 不可用/能力不匹配
  ------------------------------------------------------------------------------------------------------------------------------------------------

记录
Provider/Model/TaskType/Token/Latency/Status/Trace；默认不保存敏感完整内容。

### 9.2 JavaClient

已有内部读取协议 `get_resource(resource_id, principal) -> ResourceRef` 和按主体隔离的合成实现。真实 Java HTTP 路径、委托及资源授权待联调。候选题与作答记录现阶段由五路 fixture 驱动；下表其余方法按后续任务接入。

  ----------------------------------------------------------------------------------------------------------------------
  方法                           参数                                      返回                        说明
  ------------------------------ ----------------------------------------- --------------------------- -----------------
  `get_course`                   course_id、principal                      CourseRef                   Java API 待确认

  `get_resource`                 resource_id、principal                    ResourceRef                 Java API 待确认

  `get_question_candidates`      filters、principal、page                  Page\[QuestionCandidate\]   Java API 待确认

  `get_answer_records`           filters、principal、cursor                Page\[AnswerRecord\]        Java API 待确认

  `submit_question_drafts`       drafts、principal、idempotency_key        SubmissionReceipt           Java API 待确认

  `submit_paper_draft`           paper_draft、principal、idempotency_key   SubmissionReceipt           Java API 待确认

  `submit_grading_suggestions`   suggestions、principal、idempotency_key   SubmissionReceipt           Java API 待确认

  `submit_learning_analysis`     analysis、principal、idempotency_key      SubmissionReceipt           Java API 待确认
  ----------------------------------------------------------------------------------------------------------------------

JavaClient 统一处理服务认证、超时、重试、错误映射、requestId
和日志脱敏。

### 9.3 TaskService / SSEPublisher / ToolRegistry

TaskService： -
`create_task(command, principal, idempotency_key) -> AITask` -
`get_task(task_id, principal) -> AITask` -
`cancel_task(task_id, principal) -> AITask` -
`list_task_events(task_id, after_event_id, principal) -> list[TaskEvent]` -
`mark_running/mark_succeeded/mark_failed(...) -> AITask`

SSEPublisher： - `publish(task_id, event_type, payload) -> TaskEvent` -
`replay(task_id, last_event_id, principal) -> AsyncIterator[TaskEvent]` -
`heartbeat() -> bytes`

ToolRegistry
注册字段：name、description、input_schema、output_schema、required_permissions、side_effect_level、timeout、idempotency_policy。SkillLoader
发现元数据并加载 SKILL.md，不执行未审核任意代码。

## 10. 建议 REST API 清单

以下是建议路径，不代表 Java 侧已经实现。正式路径以双方确认的 OpenAPI
为准。

Document 的创建、状态和事件路由已有本地适配测试，但默认应用不注册这些
`internal` 路由；只有显式 `include_document_routes=True` 且注入已验证 principal
与 Document Service 时才装配。正式 Header、JWKS、资源授权和 Java 路径仍待确认。

### 10.1 Java → Python

  -------------------------------------------------------------------------------------------------------------------------
  Method            建议路径                                                    作用                    行为
  ----------------- ----------------------------------------------------------- ----------------------- -------------------
  POST              `/api/v1/internal/resources/{resourceId}/ingestion-tasks`   创建文档解析/切分任务   202 + taskId

  POST              `/api/v1/internal/knowledge-graphs/build-tasks`             创建图谱构建任务        202

  POST              `/api/v1/internal/question-drafts/generation-tasks`         智能出题                202

  POST              `/api/v1/internal/grading/suggestion-tasks`                 主观题评阅建议          202

  POST              `/api/v1/internal/paper-drafts/generation-tasks`            智能组卷                202

  POST              `/api/v1/internal/learning-analyses/tasks`                  学情分析                202

  GET               `/api/v1/internal/tasks/{taskId}`                           查询任务                200

  GET               `/api/v1/internal/tasks/{taskId}/events`                    SSE 事件流              text/event-stream

  POST              `/api/v1/internal/tasks/{taskId}/cancel`                    取消任务                200/409

  GET               `/api/v1/internal/knowledge-points/{knowledgePointId}`      查询知识点              200
  -------------------------------------------------------------------------------------------------------------------------

### 10.2 Python → Java（待 Java 负责人确认）

  --------------------------------------------------------------------------------------------------------------
  Method                  建议路径                                           用途
  ----------------------- -------------------------------------------------- -----------------------------------
  GET                     `/internal/api/v1/courses/{courseId}`              查询课程

  GET                     `/internal/api/v1/resources/{resourceId}`          查询资源元数据/版本/对象引用

  GET                     `/internal/api/v1/question-candidates`             按课程/知识点/题型/难度获取候选题

  GET                     `/internal/api/v1/exams/{examId}/answer-records`   分页获取作答记录

  GET                     `/internal/api/v1/submissions/{submissionId}`      获取主观题作答和评分标准

  POST                    `/internal/api/v1/ai-drafts/questions`             提交 QuestionDraft

  POST                    `/internal/api/v1/ai-drafts/papers`                提交 PaperDraft

  POST                    `/internal/api/v1/ai-grading-suggestions`          提交评分建议

  POST                    `/internal/api/v1/learning-analysis-results`       提交学情分析结果
  --------------------------------------------------------------------------------------------------------------

### 10.3 API 公共要求

-   前缀 `/api/v1/`；JSON camelCase；时间 ISO 8601 UTC。
-   用户 JWT 与服务身份按场景组合；Header/JWKS TBD。
-   `X-Request-ID` 传递追踪 ID。
-   长任务创建/结果回传使用 `Idempotency-Key`。
-   成功使用统一 Envelope；异步创建返回 HTTP 202。
-   错误使用统一错误码；分页使用公共 Page Schema。
-   轻量同步请求超时、JavaClient 超时值 TBD；长任务不得占用 HTTP 等待。
-   只对可重试错误重试，并保证幂等。
-   SSE 支持 `Last-Event-ID`。

## 11. 关键调用流程

### 11.1 文档接入

1.  Java 上传文件并保存资源元数据。
2.  Java 发送 `resourceId/resourceVersion/objectRef/courseId`
    和授权上下文。
3.  Python 在同一事务中创建 Task + Outbox，返回 202 + taskId。
4.  Dispatcher 投递 RabbitMQ。
5.  Worker 读取 MinIO 文件，执行解析、清洗和切分。
6.  保存 ParsedDocument/DocumentChunk。
7.  Retrieval 索引构建和 Knowledge Graph 抽取可作为独立任务并行。
8.  Java 查询任务状态或接收处理结果。
9.  教师校准流程由 Java 管理，Python 应用经授权的图谱修订。

### 11.2 智能出题

Java 校验课程权限并发起请求 → Python 创建任务 → Worker 调用
Retrieval/Knowledge Graph → Model Gateway 生成结构化草稿 →
规则校验、答案检查、查重和质量评估 → 提交 Java 待审核接口（路径 TBD）→
Java 审核并正式入库。

### 11.3 学情分析

Python 通过 JavaClient 获取授权作答记录 → 确定性指标计算 →
查询知识图谱先修关系 → 检索资源/练习 → 规则生成建议结构、LLM 负责表达 →
返回带证据和算法版本的 LearningAnalysis → Java 保存正式档案。

## 12. 接口验收要求

每个 Service/API
至少提供正常、边界、异常、越权、重复请求用例；说明超时/重试/幂等；日志带
request/trace/task ID；更新 OpenAPI 和契约测试。

跨服务契约未确认前，使用 Mock Client 和固定 JSON
fixture。不得让成员自行猜测 Java API 已存在。
