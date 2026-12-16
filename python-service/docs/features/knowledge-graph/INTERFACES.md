# B 模块接口清单（跨模块契约对齐）

状态：**待 Python 技术负责人与 Java 负责人评审**。
负责模块：`knowledge_graph`（成员 B）。
基线：`main` @ `f93c153`（2026-12-16）。
配套文档：[CONTRACTS.md](CONTRACTS.md)（契约草案与历史待确认项）、[DESIGN.md](DESIGN.md)、
[EVALUATION.md](EVALUATION.md)、[INTEGRATION.md](INTEGRATION.md)。
配套样例：`python-service/docs/fixtures/knowledge-graph.json`（**由真实代码生成**，生成器
`tests/knowledge_graph/interface_fixture.py`）。
配套契约测试：`tests/contract/test_knowledge_graph_contracts.py`（10 项，B 自身输出契约）与
`tests/contract/test_knowledge_graph_interfaces.py`（27 项，跨模块对齐，本次新增）。

> 本文只做**接口说明与差异梳理**。没有修改 `app/contracts/`、`app/schemas/`、`app/api/`
> 或 `docs/contracts/` 中的任何公共契约；需要新增/调整的公共字段集中列在 §8，先提审核。
> 所有样例均为合成数据，不含真实课程资料、个人信息或密钥。

## 0. 一页接口清单

| 方向 | 交换数据 | B 的入口 | 契约测试 | 现状 |
| --- | --- | --- | --- | --- |
| A → B | `DocumentChunk`（公共契约） | `extract_candidates`、`build_graph` | `test_a_document_chunk_is_consumed_with_source_reference`、`test_a_extended_document_chunk_can_be_consumed_by_b` | 已对齐；A 的模块扩展 Chunk 也能直接用（只读公共字段） |
| A → B / Agent | `RetrievalEvidence`（公共契约） | `find_evidence(retrieval_evidences=...)` | `test_a_retrieval_evidence_is_passed_through_unchanged` | 只透传，不改写、不复制检索 |
| B → C | `KnowledgePoint`、`KnowledgeRelation`、`KnowledgePointMatchResult` | `match_knowledge_points`、`list_knowledge_points`、`list_relations`、`get_knowledge_point` | `test_b_knowledge_point_maps_to_c_tag`、`test_b_point_status_maps_to_c_enum` | **字段名/状态枚举有差异，需 C 侧映射**（§6.2，待确认） |
| B → D | `KnowledgeRelation`（投影）、`PathReport`、`GraphQueryResult`、`GraphPath` | `list_relations`、`prerequisites`、`successors`、`query_subgraph`、`find_path` | `test_b_relation_projects_to_d_relation_input`、`test_b_prerequisite_relation_drives_d_analysis` | 方向一致；**D 的枚举缺 `CONTAINS`**、需要字段投影（§6.3，待确认） |
| A、B → D | A 的 `RetrievalEvidence` + B 的知识点/关系 | 调用方组装 `LearningAnalysisInput` | `test_b_prerequisite_relation_drives_d_analysis` | 资源证据按 `knowledgePointId` 关联 |
| Java → B | 六类校准命令、`CorrectionActor`、`idempotencyKey` | `apply_correction` 及各便捷方法 | `test_java_update_command_round_trips_from_json`、`test_java_correction_command_shapes_are_accepted` | 已对齐；权限/审核在 Java |
| Java → B（读取） | 课程、章节、资源 ID | 只作为字段引用 | — | B 不反查 Java 数据库 |
| B → Java | `GraphRevision`、`GraphBuildResult`、`GraphEvidence` | 同名 Service 返回 | `test_b_revision_records_before_after_and_actor` | 已对齐 |
| B → 前端 | `KnowledgeGraphView`（nodes/edges/状态/来源） | `export_graph` | `test_frontend_view_sample_is_renderable` | 已对齐，无坐标 |
| B → Agent | `GraphEvidence`、`PathReport`、`KnowledgePointMatchResult` | `find_evidence`、`prerequisites`、`match_knowledge_points`、`query_subgraph` | `test_agent_evidence_sample_is_explainable`、`test_agent_facing_methods_and_safe_defaults` | 工具草案见 §6.6 |
| Java → C、D | 候选试题、学生作答 | — | — | **不归 B**；B 不读取、不写入这些数据 |

## 1. 核心 Schema 与数据模型

模块 DTO 全部继承仓库 `app.contracts.common.Contract`：**camelCase 序列化**、`extra="forbid"`、
时间戳必须是带时区的 ISO 8601（`UTCTimestamp`）。字段名沿用
`docs/contracts/python-data.md` 第 4 节，B 新增字段见 §8。

### 1.1 枚举

**知识点状态 `KnowledgePointStatus`**

| 值 | 含义 |
| --- | --- |
| `PENDING_CONFIRMATION` | 抽取结果，等待教师确认（默认） |
| `CONFIRMED` | 教师已确认，参与正式查询 |
| `MERGED` | 已被合并，`mergedInto` 指向吸收它的知识点（只留档，不参与查询） |
| `DISABLED` | 已废弃（只留档，不参与查询） |

**关系状态 `RelationStatus`**：`PENDING_CONFIRMATION` / `CONFIRMED` / `REJECTED`。
`REJECTED` 表示教师否定或随知识点废弃而级联失效，与"尚未确认"不同。

**关系类型 `RelationType` 与方向**（全项目只采用这一种写法）：

| 类型 | 语义 | 入库 |
| --- | --- | --- |
| `PREREQUISITE` | `A → B`：A 是 B 的先修 | 是（规范方向） |
| `SUCCESSOR` | `A → B`：A 是 B 的后继 | **否**，入库前折叠为 `B → A` 的 `PREREQUISITE` |
| `CONTAINS` | `A → B`：A 包含 B | 是（规范方向） |
| `PART_OF` | `A → B`：A 从属于 B | **否**，入库前折叠为 `B → A` 的 `CONTAINS` |
| `RELATED` | 语义相关（对称） | 是 |
| `PARALLEL` | 地位并列（对称） | 是 |

模型里另有恒为 `SOURCE_TO_TARGET` 的 `direction` 字段，显式声明"起点→终点"的约定。
折叠规则集中在 `relations/semantics.py:canonical_edge`，构建与校准共用同一函数。

**匹配依据 `matchedOn`**：`NAME` / `ALIAS` / `DESCRIPTION`（当前实际产生），`GRAPH` 为保留值。

### 1.2 `KnowledgePoint`

| JSON 字段 | 类型 | 必填/可空 | 说明 |
| --- | --- | --- | --- |
| `knowledgePointId` | string | 必填 | B 生成，规则见 §4 |
| `courseId` | string | 必填 | Java 课程 ID，原值透传 |
| `name` | string | 必填 | 规范名称；1–120 字符 |
| `aliases` | string[] | 默认 `[]` | 别名/简称/英文缩写（如 `BST`、`AVL`） |
| `description` | string \| null | 可空 | 定义，取自定义句或最长描述 |
| `chapterId` | string \| null | 可空 | Java 章节 ID，来自 `DocumentChunk.chapterId` |
| `sectionPath` | string[] | 默认 `[]` | 小节路径 |
| `weight` | number \| null | 可空，≥ 0 | 考核权重；抽取阶段为 `null`，由教师校准写入 |
| `confidence` | number \| null | 可空，0–1 | 抽取置信度，**不是**教师确认结论 |
| `status` | enum | 必填 | 见 §1.1 |
| `sourceReferences` | `SourceReference[]` | 默认 `[]` | 来源块、资源版本与定位 |
| `sourceChunkIds` | string[] | 派生，只读 | 由 `sourceReferences` 计算的去重 Chunk ID；输入会被忽略 |
| `graphVersion` | string | 必填 | 最后一次写入时的图谱版本 |
| `createdAt` / `updatedAt` | datetime | 必填 | UTC 时间 |
| `extraction` | object \| null | 可空 | `{extractor, extractorVersion, model, promptVersion}` |
| `mergedInto` | string \| null | 可空 | 合并目标；`status=MERGED` 时必填 |

### 1.3 `KnowledgeRelation`

| JSON 字段 | 类型 | 必填/可空 | 说明 |
| --- | --- | --- | --- |
| `relationId` | string | 必填 | B 生成，规则见 §4 |
| `courseId` | string | 必填 | Java 课程 ID |
| `sourceKnowledgePointId` / `targetKnowledgePointId` | string | 必填 | 起点/终点，必须属于同一课程且不相等 |
| `relationType` | enum | 必填 | 见 §1.1；存储层只会出现规范方向类型 |
| `direction` | string | 默认 `SOURCE_TO_TARGET` | 方向声明 |
| `confidence` | number \| null | 可空，0–1 | 关系置信度 |
| `status` | enum | 必填 | 见 §1.1 |
| `sourceReferences` | `SourceReference[]` | 默认 `[]` | 证据来源 |
| `sourceChunkIds` | string[] | 派生，只读 | 同上 |
| `graphVersion` | string | 必填 | 最后一次写入时的图谱版本 |
| `createdAt` / `updatedAt` | datetime | 必填 | UTC 时间 |
| `extraction` | object \| null | 可空 | 同上 |

### 1.4 `SourceReference`

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `chunkId` | string | 否 | A 的 `DocumentChunk.chunkId` |
| `documentId` | string | 否 | A 的 `DocumentChunk.documentId` |
| `resourceId` | string | 否 | Java 资源 ID（经 A 透传） |
| `resourceVersion` | string \| int | 否 | 保留原值（如字符串 `"03"` 不能变 `3`） |
| `sourceLocator` | object | 否 | 复用公共 `SourceLocator`（页码/幻灯片/时间/段落/bbox） |
| `chunkIndex` | int | 否 | 来源块序号 |
| `sectionPath` | string[] | 默认 `[]` | 来源块章节路径 |
| `quote` | string \| null | 可空 | 证据原文摘录（当前抽取不写入，保留字段） |

由 `SourceReference.from_chunk(public_chunk)` 从 A 的公开契约派生，不读取 A 的存储。

### 1.5 证据、路径与视图

**`GraphPath`**：`startKnowledgePointId`、`endKnowledgePointId`、`knowledgePointIds[]`、
`relationIds[]`、`relationTypes[]`。约束：`knowledgePointIds` 首/尾等于 start/end，
`len(knowledgePointIds) == len(relationIds) + 1`，`relationTypes` 与 `relationIds` 等长。
方向约定：`prerequisites`/`successors` 返回的路径，**起点是被查询知识点**、终点是找到的
先修/后继知识点，`relationIds` 按遍历顺序排列；每条关系的方向语义仍以关系对象
（`source` 是先修、`target` 是被先修）为准。

**`NodeRelevance`**：`knowledgePointId`、`seedKnowledgePointId`、`relationHops`（0 表示种子）、
`relationTypes[]`、`score`（0–1）、`reason`（如"与种子相距 2 跳：PREREQUISITE→CONTAINS"）。

**`GraphEvidence`**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `evidenceId` | string | B 生成，由课程+图谱版本+问题派生（同版本同问题可复现） |
| `courseId` / `query` | string | 查询上下文 |
| `graphVersion` | string | 查询时的图谱版本 |
| `seedKnowledgePointIds` | string[] | 命中的种子知识点 |
| `nodes` / `relations` | 数组 | 证据中的节点与边（含状态与来源） |
| `paths` | `GraphPath[]` | 种子到扩展节点的关系路径 |
| `relevances` | `NodeRelevance[]` | 每个节点为什么相关（含种子本身，hops=0） |
| `retrievalEvidences` | `RetrievalEvidence[]` | A 的检索证据，**原样透传**（公开契约字段） |
| `truncated` / `warnings` | bool / string[] | 预算截断与告警 |

**`PathReport`**（先修/后继）：`courseId`、`knowledgePointId`、`direction`
（`PREREQUISITE` \| `SUCCESSOR`）、`maxDepth`、`paths`、`nodes`、`relations`、`truncated`、`graphVersion`。

**`GraphQueryResult`**（子图）：`courseId`、`graphVersion`、`requestedDepth`、`nodes`、`relations`、
`truncated`、`pendingIncluded`、`warnings`。

**`KnowledgePointMatchResult`**：`courseId`、`query`、`matches[]`、`graphVersion`；
每个匹配 `KnowledgePointMatch{query, knowledgePoint, score, matchedOn}`。

**`KnowledgeGraphView`**（前端导出）：`courseId`、`graphVersion`、`nodes[]`、`edges[]`、
`pendingNodeCount`、`pendingEdgeCount`、`truncated`、`warnings`、`generatedAt`。
- `GraphNode`：`nodeId`、`name`、`aliases`、`chapterId`、`sectionPath`、`status`、`confidence`、
  `weight`、`degree`、`pendingRelationCount`、`sourceChunkIds`。
- `GraphEdge`：`edgeId`、`sourceNodeId`、`targetNodeId`、`relationType`、`status`、`confidence`、
  `symmetric`、`sourceChunkIds`。**不输出坐标**，布局由前端负责。

### 1.6 `GraphRevision` 与校准命令

`GraphRevision`：`revisionId`、`courseId`、`kind`、`graphVersionBefore`、`graphVersionAfter`、
`actor{userId, requestId?}`、`reason`、`before`、`after`、`affectedKnowledgePointIds[]`、
`affectedRelationIds[]`、`occurredAt`、`idempotencyKey`。

| 命令 `kind` | 必填字段 | 可选字段（默认） | 语义 |
| --- | --- | --- | --- |
| `UPDATE_POINT` | `courseId`、`knowledgePointId`、`changes` | `reason` | 修改名称/别名/定义/章节/权重/状态；`changes` 至少一项；状态只允许 `PENDING_CONFIRMATION`/`CONFIRMED` |
| `MERGE_POINTS` | `courseId`、`canonicalPointId`、`mergedPointIds`（≥1，唯一） | `reason` | 被合并节点置 `MERGED` + `mergedInto`，别名/来源并入，关系改写端点 |
| `SPLIT_POINT` | `courseId`、`knowledgePointId`、`parts`（≥1，名称唯一） | `reason` | 每个 part：`name`、`aliases[]`、`description`、`chapterId`、`status`、`relationIds[]`（从原点迁移的关系） |
| `DISABLE_POINT` | `courseId`、`knowledgePointId` | `cascadeRelations`（默认 `true`）、`reason` | 节点置 `DISABLED`；级联关系置 `REJECTED` |
| `UPSERT_RELATION` | `courseId`、`sourceKnowledgePointId`、`targetKnowledgePointId`、`relationType` | `status`（默认 `PENDING_CONFIRMATION`）、`confidence`、`reason` | 新增/修正关系；等价方向折叠；状态 `CONFIRMED` 需要已有来源 |
| `SET_RELATION_STATUS` | `courseId`、`relationId`、`status` | `reason` | 确认/否定关系；`CONFIRMED` 需要已有来源 |

`before`/`after` 快照的形状（供 Java 审核记录展示）：

| 命令 | `before` | `after` |
| --- | --- | --- |
| `UPDATE_POINT` | `{"knowledgePoint": 节点}` | `{"knowledgePoint": 节点}` |
| `MERGE_POINTS` | `{"knowledgePoints": [规范, ...被合并], "relations": [...]}` | `{"knowledgePoints": [规范, ...MERGED 节点], "relations": [改写后]}` |
| `SPLIT_POINT` | `{"knowledgePoint": 原点, "relations": [迁移的关系]}` | `{"knowledgePoint": 原点, "newKnowledgePoints": [...], "relations": [改写后]}` |
| `DISABLE_POINT` | `{"knowledgePoint": 节点, "relations": [...]}` | `{"knowledgePoint": 节点, "relations": [REJECTED]}` |
| `UPSERT_RELATION` / `SET_RELATION_STATUS` | `{"relation": 旧关系 \| null}` | `{"relation": 新关系}` |

## 2. 对外 Service 清单（入参、类型、必填规则）

### 2.1 构造与注入

```python
KnowledgeGraphService(
    *,
    store: GraphStore | None = None,          # 默认 InMemoryGraphStore；可注入 Neo4jGraphStore
    settings: KnowledgeGraphSettings | None = None,  # 默认读 KG_* 环境变量
    clock: Clock | None = None,               # 默认 utc_now，测试可注入固定时钟
    extractor: KnowledgeExtractor | None = None,     # 默认规则抽取器
    model: StructuredExtractionModel | None = None,  # 可选：模型抽取适配器
    include_rules: bool = True,               # 与 model 同时使用时，是否合并规则结果
)
```

导入模块与构造 Service **不访问外部服务**。除可选的 `KG_*` 环境变量外，没有必须配置的项，
不配也能运行。

### 2.2 公开方法

| 用途 | 方法签名 | 必填参数（位置） | 可选参数（关键字，默认） | 返回 |
| --- | --- | --- | --- | --- |
| 候选抽取（只读） | `extract_candidates(chunks)` | `chunks: Sequence[DocumentChunk]`（1–500 块，同课程） | — | `ExtractionResult` |
| 候选对齐（只读） | `align_candidates(candidates)` | `candidates: Sequence[PointCandidate]` | — | `AlignmentReport` |
| 构建图谱（写入） | `build_graph(chunks, *, idempotency_key=None)` | `chunks`（同上） | `idempotency_key: str` | `GraphBuildResult` |
| 待确认队列 | `list_pending(course_id, *, limit=200, chapter_id=None, min_confidence=None, max_confidence=None)` | `course_id: str` | `limit`、`chapter_id`、`min_confidence`、`max_confidence` | `PendingGraphItems` |
| 确认知识点 | `confirm_knowledge_point(course_id, knowledge_point_id, *, actor, reason=None, idempotency_key=None)` | `course_id`、`knowledge_point_id`、`actor: CorrectionActor` | `reason`、`idempotency_key` | `GraphRevision` |
| 设置关系状态 | `set_relation_status(course_id, relation_id, status, *, actor, reason=None, idempotency_key=None)` | `course_id`、`relation_id`、`status: RelationStatus`、`actor` | 同上 | `GraphRevision` |
| 新增/修正关系 | `add_relation(course_id, source_knowledge_point_id, target_knowledge_point_id, relation_type, *, actor, status=PENDING_CONFIRMATION, confidence=None, reason=None, idempotency_key=None)` | 前 4 项 + `actor` | `status`、`confidence`、`reason`、`idempotency_key` | `GraphRevision` |
| 废弃知识点 | `disable_knowledge_point(course_id, knowledge_point_id, *, actor, cascade_relations=True, reason=None, idempotency_key=None)` | `course_id`、`knowledge_point_id`、`actor` | `cascade_relations`、`reason`、`idempotency_key` | `GraphRevision` |
| 通用校准入口 | `apply_correction(command, *, actor, idempotency_key=None)` | `command: GraphCorrectionCommand`、`actor` | `idempotency_key` | `GraphRevision` |
| 修订历史 | `list_revisions(course_id)` | `course_id` | — | `tuple[GraphRevision, ...]` |
| 查知识点 | `get_knowledge_point(knowledge_point_id, *, course_id=None)` | `knowledge_point_id` | `course_id`（校验归属） | `KnowledgePoint` |
| 子图 | `query_subgraph(course_id, knowledge_point_ids, *, depth=None, relation_types=None, include_pending=False, max_nodes=None)` | `course_id`、`knowledge_point_ids: Sequence[str]` | `depth`、`relation_types`、`include_pending`、`max_nodes` | `GraphQueryResult` |
| 列知识点 | `list_knowledge_points(course_id, *, chapter_id=None, include_pending=False)` | `course_id` | `chapter_id`、`include_pending` | `tuple[KnowledgePoint, ...]` |
| 两点路径 | `find_path(source_knowledge_point_id, target_knowledge_point_id, *, max_depth=None, relation_types=None, include_pending=False)` | 两个知识点 ID | `max_depth`、`relation_types`、`include_pending` | `GraphPath \| None` |
| 先修路径 | `prerequisites(knowledge_point_id, *, max_depth=None, include_pending=False)` | `knowledge_point_id` | `max_depth`、`include_pending` | `PathReport` |
| 后继路径 | `successors(knowledge_point_id, *, max_depth=None, include_pending=False)` | 同上 | 同上 | `PathReport` |
| 列关系 | `list_relations(course_id, *, include_pending=False)` | `course_id` | `include_pending` | `tuple[KnowledgeRelation, ...]` |
| 知识点匹配（C） | `match_knowledge_points(course_id, query, *, limit=3, include_pending=False)` | `course_id`、`query: str` | `limit`、`include_pending` | `KnowledgePointMatchResult` |
| GraphRAG 证据 | `find_evidence(course_id, question, *, seed_ids=None, max_depth=None, relation_types=None, include_pending=False, retrieval_evidences=())` | `course_id`、`question: str` | `seed_ids`、`max_depth`、`relation_types`、`include_pending`、`retrieval_evidences: Sequence[RetrievalEvidence]` | `GraphEvidence` |
| 导出（前端） | `export_graph(course_id, *, include_pending=True, chapter_id=None)` | `course_id` | `include_pending`、`chapter_id` | `KnowledgeGraphView` |

补充规则：

- 没有默认值的参数必填；以 `*` 之后的参数必须用关键字传。
- 深度/预算默认值来自 `KnowledgeGraphSettings`：子图 `depth` 默认 1、`max_nodes` 默认 500；
  先修/后继/两点路径深度默认 2、路径节点预算 25；证据扩展默认深度 2、节点 25、边 60；
  `limit`（匹配）默认 3；`list_pending` 默认 200。
- 默认可见性：除 `export_graph`（默认 `include_pending=True`，前端需要展示待确认数据并置灰）
  外，所有查询/匹配/证据/列表都默认 `include_pending=False`，只放行 `CONFIRMED`。
- 写入方法全部要求 `actor`（`CorrectionActor{userId, requestId?}`），用于修订记录；**B 不校验身份，
  不做授权判断**（见 §5）。
- 需要连续多次校准时，`apply_correction` 接收完整命令；便捷方法只是构造命令再调用它。
- `extract_candidates` / `align_candidates` 不写库；`build_graph` 才写库并推进版本。

## 3. 返回数据结构（按调用方挑）

| 返回类型 | 关键字段 | 谁用 |
| --- | --- | --- |
| `ExtractionResult` | `courseId`、`chunksProcessed`、`points[PointCandidate]`、`relations[RelationCandidate]`、`warnings`、`extractor`、`extractorVersion` | 调试、评测、构建前检查 |
| `AlignmentReport` | `merges[]`、`blocked[]`、`aliasConflicts[]` | 教师校准页"合并候选" |
| `GraphBuildResult` | `courseId`、`graphVersion`、`chunksProcessed`、`pointCount`、`relationCount`、`pendingPointCount`、`pendingRelationCount`、`mergedPointCount`、`alignmentMerges[]`、`warnings`、`durationMs`、`idempotentReplay` | Java/任务系统 |
| `PendingGraphItems` | `courseId`、`graphVersion`、`points[]`、`relations[]`、`totalPoints`、`totalRelations` | 教师校准页 |
| `PathReport` | 见 §1.5 | D、Agent |
| `GraphQueryResult` | 见 §1.5 | D、Agent、前端 |
| `KnowledgePointMatchResult` | 见 §1.5 | C |
| `GraphEvidence` | 见 §1.5 | Agent/GraphRAG |
| `KnowledgeGraphView` | 见 §1.5 | 前端 |
| `GraphRevision` | 见 §1.6 | Java 审核记录 |
| `KnowledgePoint` / `KnowledgeRelation` | 见 §1.2/§1.3 | C、D、前端、Java |

## 4. 关键字段语义、ID 来源、版本与空值规则

### 4.1 ID 来源

| ID | 谁生成 | 规则 / 生命周期 |
| --- | --- | --- |
| `knowledgePointId` | B | `kp_` + `sha256("knowledge-point", courseId, 规范化名键)[:16]`；同名跨文档复用同一 ID；教师改名不重算 ID，旧名进入 `aliases` |
| `relationId` | B | `rel_` + `sha256("relation", courseId, 规范化起点, 规范类型, 规范终点)[:16]`；方向折叠后才计算 |
| `evidenceId`（GraphEvidence） | B | `ev_` + `sha256("evidence", courseId, graphVersion, query)[:16]`；同版本同问题可复现 |
| `revisionId` | B | `rv_` + `sha256("revision", courseId, graphVersionAfter, kind)[:16]` |
| `courseId` / `chapterId` | Java | B 只引用、不替换；跨课程关系/合并被拒绝 |
| `chunkId`、`documentId`、`resourceId`、`resourceVersion`、`evidenceId`（检索证据）、`retrievalTraceId` | A | B 只引用；`resourceVersion` 保留原类型与前导零 |
| `actor.userId` / `requestId` | Java | B 只写审计记录 |

> **ID 规则仍是内部草案**：生成策略与生命周期需与 Java 确认后冻结（任务书 §4.4）。
> 下游只能把 `knowledgePointId`/`relationId` 当作不透明字符串保存与引用，不要解析其结构。

### 4.2 版本规则

- 图谱版本形如 `v{整数}`，按课程单调递增。从未构建/校准过的课程当前版本为 `v0`。
- 一次构建（且确实抽到候选）只推进一次版本；一次校准命令只推进一次版本；校验失败不推进。
- 节点/关系的 `graphVersion` 是**最后一次写入的版本**；查询结果与证据的 `graphVersion` 是
  **查询时的当前版本**。两者可能不同（只读旧数据但图谱已被更新）。
- 重建不会降级状态：已 `CONFIRMED` 的节点/关系保持确认，`REJECTED`/`DISABLED`/`MERGED`
  不会被重建"复活"。
- 幂等键：`build_graph` 的 `idempotency_key` 在进程内缓存（多实例部署需落到任务表，见 §8）；
  校准命令的幂等键落在修订记录里（内存实现为进程内，Neo4j 适配器持久化）。
- `sourceReferences[].resourceVersion` 是 A/Java 的资源版本，**不是**图谱版本，不能互相替代。

### 4.3 空值规则

| 字段 | 可空 | 说明 |
| --- | --- | --- |
| `description` | 是 | 没有定义句时为 `null` |
| `chapterId` | 是 | 来源块没有章节归属时为 `null` |
| `weight` | 是 | 抽取阶段一律 `null`，教师校准后才写入 |
| `confidence` | 是 | `null` 表示"未知"，不是 0；自动确认策略不会确认 `null` |
| `mergedInto` | 是 | 仅 `MERGED` 节点必须非空 |
| `extraction` | 是 | 手工数据或未知来源时为 `null` |
| `aliases`、`sectionPath`、`sourceReferences`、`warnings`、数组类返回字段 | 否（默认空数组） | 不返回 `null` |
| `quote` | 是 | 当前抽取不写原文摘录 |
| `confidence`、`graphVersion` 等其余字段 | — | 见 §1 各表 |

### 4.4 其他关键语义

- **`confidence` ≠ 事实**：抽取置信度只用于分流（低置信度进入待确认），不代表教师确认；
  只有 `status=CONFIRMED` 的数据进入默认查询。
- **`sourceChunkIds` 只读**：由 `sourceReferences` 派生；下游回传该字段会被忽略。
- **`score`（匹配/证据）**：0–1 的相关性分数，不是概率。匹配：名称/别名包含得 1.0，否则
  `0.9 × 名称相似度` 或 `0.6 × 定义相似度`；证据：`种子分数 / (1 + 跳数) × 路径平均置信度系数`。
- **`direction`**：恒为 `SOURCE_TO_TARGET`；`SUCCESSOR`/`PART_OF` 只作为输入写法。
- **`truncated`**：预算截断时为 `true`，同时给 `warnings`，调用方应提示而非静默接受。
- **时间**：统一带时区 ISO 8601（UTC）。
- **`GraphEvidence.relations` 的边只来自可见状态**：默认 `CONFIRMED`；`include_pending=True`
  时额外包含 `PENDING_CONFIRMATION` 并保持 `status` 字段原样。

## 5. 异常、错误返回与权限约束

### 5.1 异常（Service 层，无 HTTP 状态码）

| 异常 | 触发场景（示例） | 建议 HTTP 映射 | 备注 |
| --- | --- | --- | --- |
| `GraphNotFoundError` | 知识点/关系不存在，或种子/目标不在指定课程 | 404 `RESOURCE_NOT_FOUND` | `resource` 为 `knowledgePoint`/`knowledgeRelation`，带 `resourceId` |
| `GraphValidationError` | 空块列表、混合课程、块数超过 `max_chunks_per_build`、非法术语、未知关系类型、自环、`minConfidence > maxConfidence`、`get_knowledge_point` 的 `course_id` 不匹配 | 422 `VALIDATION_ERROR` | 参数/数据不合法，不修改任何状态 |
| `GraphConflictError` | 空 patch、无来源确认、合并已废弃节点、重名、对已合并/废弃节点操作、`UPDATE_POINT` 改 `MERGED`/`DISABLED`、`UPSERT_RELATION` 确认无来源关系 | 409 `CONFLICT` | 当前图谱状态不允许；可带 `context` |
| `GraphVersionConflictError` | 预留的版本冲突异常（`GraphConflictError` 子类） | 409 `CONFLICT` | **当前路径未触发**，保留给后续显式版本比对 |
| `GraphModelError` | 模型抽取调用失败 | 503 `MODEL_UNAVAILABLE` | 异常链保留原始类型，不回显模型输入 |
| `pydantic.ValidationError` | DTO 构造/JSON 校验失败（缺字段、枚举错、越界） | 422 `VALIDATION_ERROR` | 继承仓库 `Contract` 约定，错误隐藏输入值 |
| 存储/驱动异常 | Neo4j 连接失败等 | 503 `DEPENDENCY_UNAVAILABLE` | B 不吞异常、不重试成无限循环 |

错误文本只描述语义，不回显请求正文、学生作答或用户输入。HTTP 路由不归 B（当前未注册任何
B 的路由），以上状态码供接入方参考，与仓库 `ErrorResponse{code, message, data, requestId}`
约定一致。

### 5.2 权限与数据保护约束

- **身份与权限由 Java 负责**：B 的 Service 不接收 `principal` 或"已授权"标志，也不做 RBAC；
  `actor` 只写入修订记录用于审计，**B 不信任调用方自报的授权**。教师校准必须先经 Java 鉴权与
  审核流程，再调用 B。
- **课程范围隔离**：修正/查询都带 `courseId`；关系和端点必须同课程（否则 `GraphNotFoundError`/
  `GraphConflictError`）；实体对齐遇到跨课程同名术语**只记录阻断、不合并**。
- **可见性保护**：默认查询不含待确认数据（`include_pending=False`），`CONFIRMED` 之外的数据
  必须显式放行并带状态；`MERGED`/`DISABLED` 节点与 `REJECTED` 关系不参与查询/导出。
- **确认门槛**：没有 `sourceReferences` 的节点/关系不能通过校准变为 `CONFIRMED`。
- **不信任幂等键内容**：幂等键只做去重键，不参与任何业务判断。
- **数据最小化**：B 只读 A 提供的 `DocumentChunk`，不读 A 的向量库/存储，不接触 Java 数据库；
  日志只记录课程、版本、计数、修订 ID 与 `requestId`，不记录正文与学生作答。
- **校正入口不应暴露给学生/Agent**：`apply_correction`、`build_graph` 等写入方法只应由
  Java 授权的教师流程或任务系统调用。

## 6. 与其他成员的连接关系

### 6.1 A → B：`DocumentChunk`

B 只读取公共 `DocumentChunk` 的以下字段（`app/contracts/resources.py`，未改动）：

| 字段 | B 的用法 |
| --- | --- |
| `chunkId`、`documentId`、`resourceId`、`resourceVersion`、`sourceLocator`、`chunkIndex` | 写入 `SourceReference` / `sourceChunkIds`；版本保留原值 |
| `content` | 抽取输入（不落原文，只取候选与摘录） |
| `courseId` | 课程范围；一次构建内必须唯一 |
| `chapterId`、`sectionPath` | 章节归属与结构候选 |
| `chunkerName`、`chunkerVersion`、`contentHash`、`createdAt`、`parentChunkId`、`metadata` | B 当前不消费 |

兼容说明（与 A 的模块扩展契约）：

- A 的公开 `DocumentChunk` 保持不变；A 另有模块本地扩展
  `app/modules/knowledge_engine/schemas.py:DocumentChunk`（多 `chunkSetId`、`chunkConfigHash`、
  `sourceReference`），并提供 `to_public()`。
- B 可以直接接收该扩展对象（它是公开 Chunk 的子类，B 只读公共字段与属性；契约测试已覆盖），
  也可以先调用 `to_public()`。B **不依赖**扩展字段，不把 `chunkSetId` 写入图谱。
- B 不访问 A 的存储或向量库：调用方通过 A 的 Service（如 `DocumentApplicationService.list_chunks`
  返回公开 Chunk，`list_chunk_details` 返回扩展 Chunk）取得已授权块后传给 B。
- 一次 `build_graph` 要求 1–500 块且同课程（`KG_MAX_CHUNKS_PER_BUILD` 可调）；不检查 Chunk Set
  版本，由调用方保证传的是当前 ACTIVE/已授权版本。

### 6.2 B → C：`KnowledgePoint`、`KnowledgeRelation`

C 的 `KnowledgePointTag` 与 B 的 `KnowledgePoint` 语义相同但字段名、状态枚举不同（C 的
`CONTRACTS.md` §2.2 已记录，C 侧已用适配函数固定映射）。本次 B 侧复核后的映射表：

| 含义 | B 字段 | C 字段 | 处理 |
| --- | --- | --- | --- |
| 知识点主键 | `knowledgePointId` | `kpId` | 改名 |
| 课程 | `courseId` | `courseId` | 一致 |
| 规范名称 | `name` | `name` | 一致 |
| 章节路径 | `sectionPath` | `chapterPath` | 改名 |
| 权重 | `weight` | `weight` | 一致，均可空 |
| 置信度 | `confidence` | `confidence` | 一致，均 0–1；C 默认 0.0，B 可空 |
| 状态 | `status` | `status` | 见下表 |

状态映射：`CONFIRMED→CONFIRMED`、`PENDING_CONFIRMATION→PENDING_CONFIRM`、
`CANDIDATE`（C 独有，B 无对应值，表示"首次匹配未确认"）、`MERGED`/`DISABLED→DEPRECATED`。

C 对 `KnowledgeRelation` 只消费 `PREREQUISITE`（先修提示/防超纲）与 `RELATED`（关联题推荐），
其余类型不参与判分（C 的 `CONTRACTS.md` §2.3）。B 的 `list_relations(course_id, include_pending=False)`
默认只返回 `CONFIRMED`；给 C 生成标签时建议用 `match_knowledge_points(course_id, query, limit=3)`，
它返回 `KnowledgePointMatchResult{matches[].knowledgePoint, score, matchedOn}`，并默认只匹配
已确认节点。匹配函数当前只产生 `NAME`/`ALIAS`/`DESCRIPTION` 三种 `matchedOn`（`GRAPH` 保留）。

差异处理建议（不修改公共契约）：**保持 B 字段名**（`knowledgePointId`/`sectionPath`/
`PENDING_CONFIRMATION`），C 侧继续使用适配层（C 已有契约测试固定映射）。若负责人决定统一
到某一侧，需要同步两侧 DTO、契约测试与本文档。见 §8。

### 6.3 A、B → D：课程资源证据 + 知识图谱数据

D 通过 `LearningAnalysisInput` 接收两类数据（B 不直接调用 D，也不替 D 组装）：

| D 的输入字段 | 来源 | B 的对应输出 / 映射 |
| --- | --- | --- |
| `answerRecords[].knowledgePointIds` | Java 题目上的知识点引用 | 必须使用 B 的 `knowledgePointId`（B 负责生成和维护） |
| `knowledgeRelations[]`（`KnowledgeRelationInput`） | B 的关系快照 | 取 `relationId`、`sourceKnowledgePointId`、`targetKnowledgePointId`、`relationType`、`status` 5 个字段；其余字段（`confidence`、`sourceReferences`、`graphVersion`、`direction` 等）不传 |
| `resourceEvidenceByKnowledgePoint` | A 的 `RetrievalEvidence` 公开对象 | 键为 B 的 `knowledgePointId`；值为 A 的公开证据；B 的 `find_evidence` 也可产出证据，但 D 的字段要求按知识点分组，由调用方分组 |
| `practiceCandidates` | Java/C 的候选题 | 与 B 无关 |

**方向一致性**：D 的 `service.py` 在 `relation.relationType == "PREREQUISITE"` 时把
`relation.sourceKnowledgePointId` 当先修、`relation.targetKnowledgePointId` 当薄弱点/后继，与 B
的约定相同（B 的 `prerequisites(X)` 返回沿入边找到的先修；`X` 是 target）。契约测试
`test_b_prerequisite_relation_drives_d_analysis` 用 B 生成的 `PathReport` 构造 D 的输入，
`LearningService` 产出了 `prerequisiteFindings` 且 `possibleUpstreamCause=True`，证明字段与方向
可以直接对接。

**当前两处缺口（待负责人确认，B 未改 D 代码）：**

1. D 的 `KnowledgeRelationInput.relationType` 只接受 `PREREQUISITE/RELATED/PARALLEL`，而 B 的
   规范关系还会产生 `CONTAINS`。若 D 只做先修归因可忽略 `CONTAINS`（过滤即可）；若要全量
   消费，需要给 D 的枚举补 `CONTAINS`（向后兼容的新增取值）。契约测试
   `test_d_relation_input_has_no_contains_today` 显式固定了当前"拒绝 CONTAINS"的行为。
2. D 的输入是 5 字段投影（`Contract`，`extra=forbid`），B 的完整关系对象不能整包传入
   （`test_d_relation_input_requires_field_projection` 固定了这一点）。建议在调用方做投影，
   B 不裁剪自己的输出。
3. 默认查询只含 `CONFIRMED`；如果 D 需要"待核查关系"作为线索，调用
   `list_relations(course_id, include_pending=True)`（D 的 `KnowledgeRelationInput.status` 已支持
   `PENDING_CONFIRMATION`，并把未确认关系标成"待核查"）。

### 6.4 Java → B：教师校准

- 校准命令的 JSON 形状见 §1.6；`actor.userId`、`requestId` 由 Java 传入，`idempotencyKey` 可传；
  B 返回 `GraphRevision`（含前后快照），建议 Java 审核记录保存 `revisionId` 与 `graphVersionAfter`。
- 命令由教师校准页触发、经 Java 鉴权后再调用 B；B 不校验教师身份、不保存审核状态。
- B 的便捷方法（`confirm_knowledge_point`、`set_relation_status`、`add_relation`、
  `disable_knowledge_point`）只是构造对应命令；批量/组合操作可用 `apply_correction`。
- 状态改 `MERGED`/`DISABLED` 必须走合并/废弃命令，不能通过 `UPDATE_POINT`，以保证关系与下游
  引用同步处理。

### 6.5 B → 前端

`export_graph(course_id, include_pending=True, chapter_id=None)` 返回 `KnowledgeGraphView`，
前端只需消费 nodes/edges（字段见 §1.5）：无坐标，`symmetric` 提示是否画箭头，`status` 区分
待确认/已确认（页面默认应只展示已确认，或把待确认置灰），`degree`/`pendingRelationCount` 可用于
高亮，`sourceChunkIds` 用于回查 A 的原文。`truncated=true` 时应提示并按 `chapterId` 分批拉取。

### 6.6 A、B、C、D → Agent：工具接口草案（B 侧）

平台 Tool Registry / Agent Runtime 由技术负责人设计；B 侧先给出只读工具草案（与 C 的草案风格
一致：`module.method`）：

| 工具草案 | 入参（* 为必填） | 返回 | 约束 |
| --- | --- | --- | --- |
| `knowledge_graph.match_knowledge_points` | `courseId*`、`query*`、`limit`、`includePending` | `KnowledgePointMatchResult` | 只读；默认排除待确认 |
| `knowledge_graph.get_knowledge_point` | `knowledgePointId*`、`courseId` | `KnowledgePoint` | 只读；建议 Agent 只使用已确认节点 |
| `knowledge_graph.get_prerequisites` | `knowledgePointId*`、`maxDepth`、`includePending` | `PathReport` | 只读；受节点预算限制 |
| `knowledge_graph.get_subgraph` | `courseId*`、`knowledgePointIds*`、`depth`、`relationTypes`、`includePending` | `GraphQueryResult` | 只读；深度/节点预算 |
| `knowledge_graph.find_evidence` | `courseId*`、`question*`、`seedIds`、`maxDepth`、`relationTypes`、`includePending` | `GraphEvidence` | 只读；不触发 A 的检索，向量证据由编排层传入 |
| `knowledge_graph.export_graph` | `courseId*`、`includePending`、`chapterId` | `KnowledgeGraphView` | 供前端；Agent 一般不用 |

**不提供**给 Agent 的写入工具：`build_graph`（抽取构建任务）、`apply_correction` / 便捷确认方法
（教师审核流程）。工具返回必须带 `graphVersion` 与来源；`includePending` 默认 `false`；如果
Agent 需要待确认数据，必须在结果里标注状态与置信度，不能当成事实。

### 6.7 不归 B 的边界

- Java → C、D 的候选试题与学生作答数据：B 不读取、不写入、不缓存。
- A 的 Chunk/向量、C 的题库草稿、D 的组卷/学情结果：B 不直接访问其存储或内部 Repository；
  跨模块只通过公开 Service/Contract。

## 7. JSON 样例

完整样例见 [`docs/fixtures/knowledge-graph.json`](../../fixtures/knowledge-graph.json)，由
`tests/knowledge_graph/interface_fixture.py` 调用真实 Service 生成；契约测试会比对文件与生成器
输出，**手工修改会让测试失败**。重新生成：

```bash
cd python-service
python -m tests.knowledge_graph.interface_fixture
```

样例段（11 段）：

| 键 | 内容 | 对应接口 |
| --- | --- | --- |
| `aToB_documentChunk` | A 的公开 `DocumentChunk` | A → B |
| `bSourceReference` | B 由 Chunk 派生的 `SourceReference`（`resourceVersion="03"`） | B 数据模型 |
| `bToC_knowledgePoint` | 已确认知识点（含别名 `BST`、来源、版本） | B → C |
| `bToC_knowledgeRelation` | 已确认先修关系（`函数调用栈 → 递归`） | B → C / B → D |
| `bToC_matchResult` | `match_knowledge_points` 返回 | B → C |
| `bToD_pathReport` | `prerequisites(遍历)`：2 条先修路径 | B → D |
| `bToD_subgraph` | `query_subgraph(遍历, depth=1)`：默认不含待确认 | B → D |
| `bToAgent_graphEvidence` | `find_evidence`（含 A 的 `retrievalEvidences` 透传） | B → Agent |
| `bToFrontend_knowledgeGraphView` | `export_graph`（含待确认计数） | B → 前端 |
| `javaToB_updatePointCommand` | 最小字段集的 `UPDATE_POINT` 命令 | Java → B |
| `bToJava_graphRevision` | 执行该命令后的修订记录（前后状态） | B → Java |

最小片段（`bToC_knowledgeRelation` 节选，完整字段见文件）：

```json
{
  "relationId": "rel_a6cfe3a7a376be87",
  "courseId": "course-ds-demo",
  "sourceKnowledgePointId": "kp_bf9526e3cc1f9a7c",
  "targetKnowledgePointId": "kp_baf188c25783f224",
  "relationType": "PREREQUISITE",
  "direction": "SOURCE_TO_TARGET",
  "confidence": 0.8,
  "status": "CONFIRMED",
  "sourceReferences": [{"chunkId": "chunk-kg-sample-001", "resourceVersion": "03", "...": "..."}],
  "sourceChunkIds": ["chunk-kg-sample-001"],
  "graphVersion": "v12"
}
```

## 8. 公共契约新增/调整提案（提交负责人审核，未擅自修改）

| # | 项 | 现状 | 原因与影响 | 兼容方案 |
| --- | --- | --- | --- | --- |
| 1 | C 的知识点字段名 | C 用 `kpId`/`chapterPath`，B 用 `knowledgePointId`/`sectionPath` | 两套名字并存易误用；**C 已有映射适配与契约测试** | 建议以 B 为准，C 适配层保留；不改公共 DTO |
| 2 | C 的知识点状态枚举 | B：`PENDING_CONFIRMATION/CONFIRMED/MERGED/DISABLED`；C：`CANDIDATE/PENDING_CONFIRM/CONFIRMED/DEPRECATED` | 语义可映射（C 的 `CANDIDATE` 是 C 侧概念）；C 侧已固定映射 | 同上；或负责人拍板后双侧改枚举并补迁移说明（属于公共契约改动，需评审） |
| 3 | D 的 `KnowledgeRelationInput.relationType` | D 只接受 `PREREQUISITE/RELATED/PARALLEL` | B 还会产生 `CONTAINS`；D 若直接消费 B 快照会校验失败 | 方案 A：D 过滤掉 `CONTAINS`（B 不改）；方案 B：D 枚举补 `CONTAINS`（新增取值，向后兼容，不改已有语义）。**需 D 与负责人确认** |
| 4 | D 的输入需要字段投影 | D 的 `KnowledgeRelationInput` 是 5 字段投影，`extra=forbid` | B 的完整关系对象多出字段，整包传入会校验失败 | 由调用方做投影（B 侧契约测试已固定映射）；不修改两侧 DTO |
| 5 | 公共 `python-data.md` §4.1 未列出 B 的扩展字段 | `aliases`、`sectionPath`、`sourceReferences`、`mergedInto`、`extraction` 已在 B 的 DTO 中输出，但公共文档未列 | 若 Java/前端希望依赖这些字段，需要文档化；字段全部可选/有默认值，旧消费者可忽略 | **建议以"可选字段"形式补入公共契约**，不改变必填字段与既有语义 |
| 6 | 公共文档未定义 `GraphEvidence` / `KnowledgeGraphView` | 只在任务文档与 `python-services.md` 的服务描述中出现 | Agent/前端/Java 需要稳定字段名 | 建议把 §1.5 的字段定义补入公共契约（新增定义，兼容既有字段） |
| 7 | `KnowledgeRelation.direction` | 恒为 `SOURCE_TO_TARGET`，契约文档未列 | 下游可显式判断方向；当前**冗余但恒真** | 建议保留或由负责人决定是否省略；省略不影响现有消费者 |
| 8 | `sourceChunkIds` 由派生字段提供 | `python-data.md` 列为必填数组；B 以计算字段输出，输入被忽略 | 下游回传时不会报错但值不生效 | 建议文档标注"只读/派生"；不改变现有输出 |
| 9 | 知识点/关系 ID 规则 | B 用 `kp_`/`rel_` + 哈希，属内部草案 | 冻结前 Java 只应透传不解析；一旦冻结需跨服务同步 | 需负责人与 Java 确认后冻结；本文档标注为草案 |
| 10 | 异步构建任务与 HTTP 路由 | B 只提供同步 Service，无路由/任务 | 公共路由、Task Runtime 归技术负责人 | 不新增公共契约，等负责人统一接入 |
| 11 | 构建幂等键只在进程内 | `build_graph(idempotency_key=...)` 的重放缓存是进程内 | 多实例/重启后不能保证重放 | 由任务系统持久化幂等键并复用；B 不自行加存储 |
| 12 | Java 审核记录与修订的关联 | B 返回 `revisionId`，Java 尚未落审核表 | 追溯"教师确认对应哪次技术变更" | 建议 Java 在审核表保存 `revisionId`（不改变 B 契约） |

## 9. 跨模块契约测试

| 文件 | 用例数 | 覆盖 |
| --- | --- | --- |
| `tests/contract/test_knowledge_graph_contracts.py` | 10 | A 的 `DocumentChunk` 可消费；B 输出 camelCase 字段；图上只出现规范方向；已确认节点/关系可追溯来源；`GraphEvidence` 路径与来源；导出可渲染；待确认默认隔离；课程范围隔离 |
| `tests/contract/test_knowledge_graph_interfaces.py` | 27 | 样例由真实代码生成且可回读；A 公开/扩展 Chunk 均可消费；A 检索证据原样透传；B→C 字段与状态映射；B→D 关系投影、方向与先修归因联动、`CONTAINS` 缺口；Java 六类命令 JSON 形状；修订前后快照与审计字段；Agent 证据可解释、只读方法默认安全；前端视图可渲染；常见异常类型 |

运行（在 `python-service/`）：

```bash
uv run --locked pytest tests/contract/test_knowledge_graph_contracts.py \
  tests/contract/test_knowledge_graph_interfaces.py -q
```

本轮在 Python 3.14（本机无 uv/3.12，依赖用同版本约束包）实测：上述 37 项全部通过；
B 模块全量 `tests/knowledge_graph` + 契约测试共 214 项通过（187 + 27）。

## 10. 待确认事项汇总（截至 2026-12-16）

| # | 事项 | 负责方 | 备注 |
| --- | --- | --- | --- |
| 1 | 知识点/关系 ID 规则冻结 | B + Java | 当前为内部草案 |
| 2 | B↔C 字段名与状态枚举统一方式 | B + C + 负责人 | C 已有映射；不建议擅改公共 DTO |
| 3 | D 是否消费 `CONTAINS` | D + 负责人 | 当前 D 枚举不含该值 |
| 4 | D 的关系快照由谁投影 | D 或调用方 | 已固定 5 字段投影 |
| 5 | 公共契约补充 B 扩展字段 / `GraphEvidence` / `KnowledgeGraphView` | 负责人 | §8 #5/#6 |
| 6 | HTTP 路由与异步构建任务归属 | 技术负责人 | B 未加路由 |
| 7 | Neo4j 驱动依赖与实例联调 | 负责人 | 适配器已写，未连实例 |
| 8 | 真实课程语料与教师标注评测 | B + 教研 | 当前为合成语料，留出集指标未达建议基线 |
| 9 | Java 审核表与 `revisionId` 的关联字段 | Java + B | 不影响接口形状 |
| 10 | 真实 LLM 抽取接入与 Prompt 版本策略 | B + 技术负责人 | 当前只有适配器与替身测试 |

历史待确认项（ID 生成策略、状态枚举措辞、Neo4j 依赖等）与本次复核结果一致，详见
[CONTRACTS.md](CONTRACTS.md) §4。
