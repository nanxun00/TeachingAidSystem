# 知识图谱模块契约草案

状态：**草案，待 Python 技术负责人与 Java 负责人评审**。字段命名遵循
`docs/contracts/python-data.md` 第 4 节（camelCase、枚举大写），新增字段在 §4
单独列出并标注需要确认。

> 2026-12-16 接口对齐轮补充了更完整的接口清单、跨模块字段映射与样例：
> 见 [INTERFACES.md](INTERFACES.md)。B↔C、B↔D 的字段/枚举差异和公共契约提案集中在该文档 §6、§8、§10。

## 1. A → B：消费方输入的 `DocumentChunk`

B 只读取 A 的公开契约字段，不读取 A 的存储或内部实现：

| 字段 | B 的用法 |
| --- | --- |
| `chunkId` | 来源块标识，写入 `sourceChunkIds` |
| `documentId`/`resourceId`/`resourceVersion` | 来源引用，`resourceVersion` 保留字符串原值（如 `"03"`） |
| `sourceLocator` | 页码/段落等原文定位 |
| `content` | 抽取输入 |
| `courseId` | 课程范围；同一次构建内必须唯一 |
| `chapterId`/`sectionPath` | 章节归属与结构候选 |
| `chunkIndex` | 来源排序 |

契约测试：`tests/contract/test_knowledge_graph_contracts.py::test_a_document_chunk_contract_is_consumed`。

## 2. B → C / D / 前端：输出契约

### 2.1 给 C（知识点匹配）

```python
service.match_knowledge_points(course_id, query, limit=3, include_pending=False)
# -> KnowledgePointMatchResult{courseId, query, matches[], graphVersion}
#    matches[i] = {query, knowledgePoint, score, matchedOn: NAME|ALIAS|DESCRIPTION|GRAPH}
```

默认只返回 `CONFIRMED` 节点；`includePending=True` 时结果里带待确认节点，调用方
必须自己区分，不得把待确认节点当正式标签。

### 2.2 给 D（先修路径与子图）

```python
service.prerequisites(pid, max_depth=3)   # 沿 PREREQUISITE 反向边回溯
service.successors(pid, max_depth=3)      # 沿正向边展开
service.find_path(pid_a, pid_b)           # 两点间最短关系路径（找不到返回 None）
service.query_subgraph(course_id, [pid], depth=1, relation_types=[...])
service.list_knowledge_points(course_id, chapter_id=None, include_pending=False)
# -> PathReport / GraphPath / GraphQueryResult{nodes[], relations[], truncated, graphVersion}
```

方向约定见 [DESIGN §2](DESIGN.md#2-关系类型与方向全项目唯一写法)：
`prerequisites` 返回的是“被查询知识点的先修”，`successors` 返回“后继”。

### 2.3 给 Agent / GraphRAG 的证据

```python
service.find_evidence(
    course_id, question,                       # 问题
    seed_ids=None, max_depth=2,                # 可选显式种子与深度
    relation_types=None, include_pending=False,
    retrieval_evidences=(),                    # A 的向量检索结果，原样透传
)
# -> GraphEvidence{evidenceId, courseId, query, graphVersion,
#                  seedKnowledgePointIds[], nodes[], relations[], paths[],
#                  relevances[], retrievalEvidences[], truncated, warnings[]}
```

验收要求“不能只返回节点名称”：每条 `paths[i]` 给出
`knowledgePointIds`（长度 = `relationIds` 长度 + 1）与 `relationTypes`，
`relevances[i]` 给出该节点相对种子的跳数、关系链和分数，节点与关系都带来源。

### 2.4 给前端（渲染数据）

```python
service.export_graph(course_id, include_pending=True, chapter_id=None)
# -> KnowledgeGraphView{courseId, graphVersion, nodes[], edges[],
#                       pendingNodeCount, pendingEdgeCount, truncated, generatedAt}
```

节点：`nodeId, name, aliases, chapterId, sectionPath, status, confidence, weight,
degree, pendingRelationCount, sourceChunkIds`。
边：`edgeId, sourceNodeId, targetNodeId, relationType, status, confidence,
symmetric, sourceChunkIds`。

布局、缩放、拖拽、搜索高亮由前端负责；B 不输出坐标，`symmetric` 只提示是否需要
画箭头。

## 3. Java → B：教师校准

B 只执行**已授权**的图谱变更，不做授权判断，也不信任前端传来的“已授权”标志：

```python
service.apply_correction(command, actor=CorrectionActor(userId=..., requestId=...),
                         idempotency_key="corr-2026-001")
# -> GraphRevision{revisionId, kind, graphVersionBefore/After, actor, reason,
#                  before, after, affectedKnowledgePointIds[], affectedRelationIds[],
#                  occurredAt, idempotencyKey}
```

命令为判别联合（`kind` 区分）：`UPDATE_POINT`、`MERGE_POINTS`、`SPLIT_POINT`、
`DISABLE_POINT`、`UPSERT_RELATION`、`SET_RELATION_STATUS`。

- `before`/`after` 保存完整快照，人工修改可追溯，不是覆盖旧值；
- 同一 `idempotencyKey` 只执行一次并返回原修订；
- `UPDATE_POINT` 不允许直接把状态改成 `MERGED`/`DISABLED`，必须走合并/废弃命令，
  保证关系与下游引用一起处理。

## 4. 新增字段与需要确认的事项

| 项 | 现状 | 需要确认 |
| --- | --- | --- |
| 知识点 ID 规则 | `kp_` + 课程与规范名的哈希前 16 位 | 格式、生命周期、是否允许被 Java 引用为正式主键 |
| 关系 ID 规则 | `rel_` + 起点/类型/终点哈希 | 同上 |
| `sourceChunkIds` | **派生字段**（由 `sourceReferences` 计算），输入会被忽略 | 是否允许其他模块回传该字段 |
| `sourceReferences` | B 扩展：块 ID + 资源版本 + 定位 + 原文摘录 | 是否需要与 A 的 `SourceLocator` 保持完全一致 |
| `mergedInto` | B 扩展：合并目标 | 是否纳入正式契约（前端展示历史需要） |
| `direction` | 恒为 `SOURCE_TO_TARGET` | 是否保留该冗余字段 |
| `extraction` | 抽取器/模型/Prompt 版本 | 是否需要暴露给 C/D |
| 状态枚举 | 沿用契约文档：节点 `PENDING_CONFIRMATION/CONFIRMED/MERGED/DISABLED`，关系 `PENDING_CONFIRMATION/CONFIRMED/REJECTED` | 任务书用“候选/已废弃”表述，映射为待确认/废弃，是否调整枚举 |
| `SUCCESSOR`/`PART_OF` | 仅作为输入写法，不落库 | 对外枚举是否保留这两个值 |
| `belongs_to` | 映射为 `PART_OF`（从属） | 任务书中英文命名是否统一为 `PART_OF` |
| HTTP 路由 | 未实现（公共路由归技术负责人） | 是否按 `python-services.md` 增加 `/api/v1/internal/knowledge-graphs/...` |
| 异步任务 | 未实现（`extract_graph -> TaskAccepted` 依赖全局 Task Runtime） | 构建任务由谁托管、幂等键如何持久化 |
| Neo4j 驱动 | 未加入依赖 | 是否批准 `neo4j` 依赖；`SCHEMA_STATEMENTS`（Neo4j 5 语法）中的唯一约束与索引需在真实版本上验证 |
| 教师审核记录 | B 只保存技术修订 | Java 侧审核表与 B 的 `revisionId` 如何关联 |

## 5. 兼容性说明

- 本文档字段均为**新增**，不修改 `app/contracts/` 与 `app/schemas/` 中的既有模型；
- `Contract` 基类沿用仓库配置：camelCase 序列化、`extra="forbid"`、时间戳必须是带
  时区的 ISO 8601；
- 节点/关系枚举与 `python-data.md` 一致，没有改动既有取值；
- 若负责人决定调整枚举或字段名，需要同步：`schemas.py`、契约测试、前端渲染字段
  与本文档，并给出迁移说明。
