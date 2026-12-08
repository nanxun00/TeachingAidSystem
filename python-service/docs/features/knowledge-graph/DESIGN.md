# 知识图谱模块设计

本文说明 B 模块的数据模型、关系方向、状态机、对齐、版本、存储与 GraphRAG 的
实现选择，以及这些选择的理由和边界。接口细节见
[CONTRACTS](CONTRACTS.md)，实测数据见 [EVALUATION](EVALUATION.md)。

## 1. 数据模型

### 1.1 知识点 `KnowledgePoint`

| 字段（JSON） | 类型 | 说明 |
| --- | --- | --- |
| `knowledgePointId` | string | B 生成并维护的稳定 ID，规则见 §4 |
| `courseId` | string | Java 课程 ID，原值透传 |
| `name` | string | 规范名称（展示用，保留原始写法） |
| `aliases` | string[] | 别名、简称、英文缩写；合并时保留全部 |
| `description` | string/null | 定义，取自定义句或最长描述 |
| `chapterId` | string/null | 章节归属，来自 `DocumentChunk.chapterId` |
| `sectionPath` | string[] | 小节路径 |
| `weight` | number/null | 考核权重，抽取阶段留空，由教师校准写入 |
| `confidence` | number/null | 抽取置信度 0..1，**不是**教师确认结论 |
| `status` | enum | `PENDING_CONFIRMATION`/`CONFIRMED`/`MERGED`/`DISABLED` |
| `sourceReferences` | `SourceReference[]` | 来源块、资源版本、页码/段落等定位 |
| `sourceChunkIds` | string[] | 派生字段：去重的来源块 ID，对齐 `python-data.md` |
| `graphVersion` | string | 写入时的图谱版本 |
| `createdAt`/`updatedAt` | datetime | UTC 时间 |
| `extraction` | object/null | 抽取器、版本、模型与提示词版本 |
| `mergedInto` | string/null | B 模块扩展：合并后指向吸收它的知识点 |

节点必须能回答“它从哪来”：抽取产生的节点与关系一律带
`sourceReferences`，没有来源的候选只能停留在 `PENDING_CONFIRMATION`（见 §3）。

### 1.2 关系 `KnowledgeRelation`

| 字段 | 说明 |
| --- | --- |
| `relationId` | 由课程、规范化后的起点/类型/终点派生 |
| `courseId` | 课程范围，跨课程关系不允许 |
| `sourceKnowledgePointId`/`targetKnowledgePointId` | 起点与终点 |
| `relationType` | `PREREQUISITE`/`SUCCESSOR`/`CONTAINS`/`PART_OF`/`RELATED`/`PARALLEL` |
| `direction` | 恒为 `SOURCE_TO_TARGET`，显式声明方向，避免歧义 |
| `confidence` | 关系置信度 0..1 |
| `status` | `PENDING_CONFIRMATION`/`CONFIRMED`/`REJECTED` |
| `sourceReferences`/`sourceChunkIds` | 证据与可追溯来源 |
| `graphVersion`、`createdAt/updatedAt`、`extraction` | 版本与溯源 |

## 2. 关系类型与方向（全项目唯一写法）

| 类型 | 方向语义 | 是否入库 |
| --- | --- | --- |
| `PREREQUISITE` | `A → B` 读作“A 是 B 的先修”，例如“递归 → 树的遍历” | 是 |
| `SUCCESSOR` | `A → B` 读作“A 的后继是 B”；**入库前折叠**为 `B → A` 的 `PREREQUISITE` | 否 |
| `CONTAINS` | `A → B` 读作“A 包含 B”，例如“二叉树 → 二叉搜索树” | 是 |
| `PART_OF` | `A → B` 读作“A 从属于 B”；**入库前折叠**为 `B → A` 的 `CONTAINS` | 否 |
| `RELATED` | 对称，按抽取顺序保存，查询时双向可查 | 是 |
| `PARALLEL` | 对称，同 `RELATED` | 是 |

折叠规则集中在 `relations/semantics.py:canonical_edge`，构建、校准、导出都走同一
函数，因此图上不会同时出现 `A PREREQUISITE B` 和 `B SUCCESSOR A` 两条等价边。
契约测试 `tests/contract/test_knowledge_graph_contracts.py` 断言存储层不出现
`SUCCESSOR`/`PART_OF`。

任务书里的 `belongs_to`（从属）与契约文档的 `PART_OF` 是同一语义；
`TextAliases` 里同时接受 `belongs_to`、`part_of`、`从属`、`属于` 等写法。

## 3. 状态机、置信度与可见性

```
抽取 ──▶ PENDING_CONFIRMATION ──教师确认──▶ CONFIRMED
                    │                        │
                    ├─教师否定（关系）──▶ REJECTED
                    ├─合并（节点）──────▶ MERGED（mergedInto 指向吸收者）
                    └─废弃（节点）──────▶ DISABLED
```

- **默认不自动确认**：`allow_auto_confirm=False`，抽取结果一律
  `PENDING_CONFIRMATION`。只有显式开启自动确认、且置信度同时满足
  `auto_confirm_confidence` 与模块阈值、并带来源时才写 `CONFIRMED`。
- **没有来源不能确认**：确认知识点/关系时校验 `sourceReferences` 非空，否则
  `GraphConflictError`；这条规则同时挡住“模型说有就当成事实”。
- **可见性**：正式查询（子图、先修路径、知识点匹配、GraphRAG）只放行
  `CONFIRMED`；`include_pending=True` 时额外放行待确认数据，并在结果里把
  `pendingIncluded`/`status` 标出来。`MERGED`、`DISABLED` 节点与 `REJECTED`
  关系永不参与查询和导出。
- **重建不降级**：已确认节点重建后仍是 `CONFIRMED`，已驳回的关系仍为
  `REJECTED`，已废弃节点仍为 `DISABLED`（不会被复活）。

阈值（`KG_` 前缀环境变量或显式注入）：

| 配置 | 默认 | 作用 |
| --- | --- | --- |
| `min_point_confidence` | 0.55 | 自动确认模式下知识点置信度下限 |
| `min_relation_confidence` | 0.60 | 同上，关系 |
| `allow_auto_confirm` | `False` | 是否允许自动确认 |
| `auto_confirm_confidence` | 0.90 | 自动确认阈值 |
| `alignment_merge_threshold` | 0.82 | 自动合并阈值 |
| `alignment_candidate_floor` | 0.60 | 进入“待人工判断”清单的下限 |
| `expansion_max_depth`/`_max_nodes`/`_max_edges` | 2 / 25 / 60 | GraphRAG 扩展预算 |
| `evidence_max_seeds`/`evidence_min_seed_score` | 5 / 0.45 | 种子数量与分数下限 |
| `export_max_nodes` | 500 | 导出与子图节点上限 |
| `max_chunks_per_build` | 500 | 单次构建块数上限 |
| `neo4j_uri`/`_user`/`_password`/`_database` | 空 | Neo4j 适配器参数 |

## 4. ID 规则（内部草案）

```
knowledgePointId = "kp_" + sha256("knowledge-point" | courseId | 规范化名键)[:16]
relationId       = "rel_" + sha256("relation" | courseId | 起点 | 类型 | 终点)[:16]
```

- 规范化名键会做 NFKC、大小写折叠并去掉空白与标点，因此“IP 地址”与“IP地址”
  得到同一个 ID。
- 同一批输入重复构建 → 同一个 ID → `upsert` 而不是新增节点，这是幂等的基础。
- 教师改名不重算 ID：旧名进入 `aliases`，后续构建仍能命中同一节点。
- ID 前缀、长度与生命周期**尚未与 Java 确认冻结**，属任务书 §4.4 的草案；
  跨系统确认前不得被其他模块当外部主键使用。

## 5. 实体对齐

对齐分两步：先按（课程, 规范名键）去重，再对候选两两打分聚类。

```
similarity = 0.80 × name_score + 0.20 × description_score
             + 0.03（同小节） + 0.02（共享来源块）
name_score = max( Dice(中文二元组), 包含关系分 )
```

- 同名 → 1.0；别名互指 → 0.93；其余按上式，达到
  `alignment_merge_threshold` 才合并。
- **纯拉丁缩写不参与“包含”判定**：`HTTP`/`HTTPS`、`TCP`/`UDP` 前缀相同但是不同
  概念，按词元 Dice 比较。这条规则是本轮在留出集上发现误合并后补的。
- **跨课程永不合并**：同名术语只写一条 `CROSS_COURSE` 记录，交由负责人确认。
- 合并保留全部别名、来源与最完整定义；分歧信息不丢。
- 待人工判断清单（`BELOW_THRESHOLD`）与别名冲突（`aliasConflicts`）随构建结果
  返回，供教师校准页面直接展示。

## 6. 构建流程与幂等

`workflows/build.py`：

1. 校验块数上限与单一课程；
2. 抽取（规则 / 规则+模型）；关系端点若没有对应候选，会补一个低置信度候选，
   保证图上没有悬空边；
3. 对齐聚类，得到规范候选（差异名称合并成别名）；
4. 只有存在候选时才推进一次图谱版本；
5. 逐簇写节点：先按名称/别名索引命中已有节点（保留其 ID、`createdAt`、已确认
   状态），否则用确定性 ID 新建；
6. 写关系：解析端点到 ID、折叠方向、拒绝自环、按确定性 ID 去重；单条脏数据
   被契约校验拦住时记警告并跳过，不中断整次构建；
7. 返回 `GraphBuildResult`（版本、节点/关系数、待确认数、合并数、告警、耗时）。

同一 `idempotency_key` 重复提交返回首次结果并标记 `idempotentReplay=true`；
该缓存目前是进程内的，多实例部署需要落到任务表。

## 7. 校准与版本

`workflows/corrections.py` 支持六类命令：`UPDATE_POINT`、`MERGE_POINTS`、
`SPLIT_POINT`、`DISABLE_POINT`、`UPSERT_RELATION`、`SET_RELATION_STATUS`。

- 先整体校验、再推进版本、后写入，避免校验失败留下“空版本”；
- 合并：别名与来源并入规范节点，被合并节点置 `MERGED` 并记录 `mergedInto`，
  相关关系改写端点后重新计算 ID，退化自环直接移除；
- 拆分：新节点继承原点来源与章节，按命令列出的关系迁移端点，原点保留其余关系；
- 废弃：节点置 `DISABLED`，级联关系置 `REJECTED`（关系状态枚举没有 `DISABLED`）；
- 每次变更写一条 `GraphRevision`：变更前后快照、影响 ID、操作人、原因、版本前后、
  幂等键；`MERGED`/`DISABLED` 不经过 `UPDATE_POINT`，避免绕过级联。

## 8. 存储

`storage/base.py` 定义 `GraphStore` 端口：版本、节点读写、名称索引、关系读写、
邻接、修订。

- **内存实现**（默认）：线程安全 dict，按课程和名称键建索引，`MERGED`/`DISABLED`
  节点不进名称索引，避免遮蔽吸收它的知识点。
- **Neo4j 适配器**：节点/边各保存一份序列化文档并冗余可索引属性
  （`courseId`、`chapterId`、`nameKeys`、`relationType`、`status`），Cypher 与参数
  集中在模块常量里；`SCHEMA_STATEMENTS` 提供 Neo4j 5 语法的唯一约束与索引
  （知识点 ID、课程、章节、状态、关系课程/类型、版本节点），由
  `initialize_schema(executor)` 在部署脚本里执行。写入关系时若端点缺失，Cypher
  会静默丢弃语句，适配器显式检查并抛 `GraphValidationError`。
- **未验证**：没有真实实例，也未引入 `neo4j` 驱动依赖（需负责人审批）；验证范围
  仅限语句构造、参数映射、约束语句清单与文档往返解析
  （`tests/knowledge_graph/test_storage_neo4j.py` 用录制型替身）。连接池、事务边界、
  超时与部署参数均未落地。

## 9. GraphRAG 与性能

`retrieval/graph_rag.py`：先定位种子（名称/别名包含 → 名称相似 → 定义相似），
再按关系优先级（先修 > 包含 > 相关 > 并列）做受限 BFS，受
`expansion_max_nodes`/`_max_edges`/`depth` 约束。节点得分 =
`种子分数 / (1 + 跳数) × 路径平均置信度系数(0.8~1.0)`，同时给出关系链与理由。
证据包含节点、边、路径、每节点相关性与来源；A 的 `RetrievalEvidence` 只透传，
不复制检索实现。

两点间关联可用 `find_path(source, target, max_depth)` 查最短无向路径；先修/后继
分别用 `prerequisites`/`successors`（方向语义见 §2）。

超时说明：遍历规模已由深度、节点数与边数预算约束；硬超时属于 Neo4j 查询参数与
HTTP/任务层职责，本轮未在图谱层实现。

实测（内存存储、合成 500 点 / 1494 边、Python 3.14，见 [EVALUATION](EVALUATION.md)）：
子图（深度 2）p50 0.017 ms、p95 0.019 ms；先修路径（深度 3）p50 0.009 ms、
p95 0.011 ms；GraphRAG 证据（深度 2）p50 10.1 ms、p95 11.9 ms；导出 500 点
p50 6.0 ms、p95 10.1 ms。

GraphRAG 与知识点匹配的耗时主要来自“对课程内全部节点线性打分”（500 点约
10 ms）。万级节点需要加倒排索引或按章节预过滤，当前未实现。

## 10. 失败与降级

| 场景 | 行为 |
| --- | --- |
| 空块/空内容 | 记录告警，不产生候选 |
| 关系端点无法解析 | 记录告警并跳过该边，不生成悬空边 |
| 单条候选违反契约（如自环） | 记录告警并跳过，构建继续 |
| 跨课程合并 | 拒绝并要求确认，不静默合并 |
| 无来源确认 | 抛 `GraphConflictError` |
| 未知知识点/关系 | `GraphNotFoundError`，且不消耗图谱版本 |
| 模型调用失败 | `GraphModelError`，异常链保留原始类型，不回显输入 |
| 无匹配证据 | 返回空证据 + 告警，不伪造引用 |
