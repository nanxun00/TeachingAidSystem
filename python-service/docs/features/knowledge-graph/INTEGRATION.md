# 前端与 Java 联调说明

## 1. 当前交付形态

B 模块以 **Python Service** 形式交付（与 `docs/contracts/python-services.md` 第 4 节
一致），没有新增 HTTP 路由：公共路由与 `app/api/**` 由技术负责人维护，本轮按任务书
“只改 `knowledge_graph` 和对应测试/模块文档”的边界，未擅自加接口。

若需要 HTTP 入口，建议按下面的映射由负责人统一加路由（路径沿用
`python-services.md` 的 `/api/v1/internal/` 前缀）：

| Service 方法 | 建议方法与路径 | 建议状态码 |
| --- | --- | --- |
| `build_graph` | `POST /api/v1/internal/knowledge-graphs/build-tasks` | 202（异步任务） |
| `list_pending` | `GET /api/v1/internal/knowledge-graphs/pending` | 200 |
| `query_subgraph` | `GET /api/v1/internal/knowledge-graphs/subgraph` | 200 |
| `prerequisites` / `successors` | `GET /api/v1/internal/knowledge-points/{id}/prerequisites` | 200 |
| `get_knowledge_point` | `GET /api/v1/internal/knowledge-points/{knowledgePointId}` | 200 |
| `apply_correction` | `POST /api/v1/internal/knowledge-graphs/corrections` | 200 |
| `export_graph` | `GET /api/v1/internal/knowledge-graphs/export` | 200 |

异步任务（`TaskAccepted`）依赖全局 Task Runtime，目前 B 只提供同步构建方法，任务
托管方式待负责人决定。

## 2. Java 侧

- 课程归属、教师身份与审核流程由 Java 负责；B **不校验**前端传来的“已授权”标志，
  只把 `CorrectionActor.userId/requestId` 写进修订记录用于审计。
- 审核记录关联：B 返回的 `revisionId` 建议由 Java 的审核表保存，作为“这次教师确认
  对应哪次技术变更”的外键；B 不保存教师权限与审核状态。
- 校正命令（每个命令都带 `courseId`、可选的 `reason`，Service 调用时传
  `actor` 与 `idempotencyKey`）：

```json
{"kind":"UPDATE_POINT","courseId":"course-ds-demo","knowledgePointId":"kp_...",
 "changes":{"name":"递归方法","status":"CONFIRMED"},"reason":"统一术语"}
{"kind":"MERGE_POINTS","courseId":"course-ds-demo","canonicalPointId":"kp_a",
 "mergedPointIds":["kp_b"],"reason":"同义合并"}
{"kind":"SPLIT_POINT","courseId":"course-ds-demo","knowledgePointId":"kp_a",
 "parts":[{"name":"树的遍历","description":"按次序访问树结点","relationIds":["rel_x"]}]}
{"kind":"DISABLE_POINT","courseId":"course-ds-demo","knowledgePointId":"kp_a","cascadeRelations":true}
{"kind":"UPSERT_RELATION","courseId":"course-ds-demo","sourceKnowledgePointId":"kp_a",
 "targetKnowledgePointId":"kp_b","relationType":"PREREQUISITE","status":"PENDING_CONFIRMATION"}
{"kind":"SET_RELATION_STATUS","courseId":"course-ds-demo","relationId":"rel_x","status":"CONFIRMED"}
```

Java 接口未完成时，可用 Mock 课程 ID（如 `course-ds-demo`）与上面的命令演练，
**不要**让 B 连接 Java 数据库。

## 3. 前端侧

只需消费 `export_graph` 的返回：

```json
{
  "courseId": "course-ds-demo",
  "graphVersion": "v12",
  "nodes": [
    {"nodeId": "kp_...", "name": "二叉搜索树", "aliases": ["BST"],
     "chapterId": "ch-tree", "status": "CONFIRMED", "confidence": 0.8,
     "degree": 3, "pendingRelationCount": 0, "sourceChunkIds": ["chunk-ds-007"]}
  ],
  "edges": [
    {"edgeId": "rel_...", "sourceNodeId": "kp_a", "targetNodeId": "kp_b",
     "relationType": "PREREQUISITE", "status": "CONFIRMED",
     "symmetric": false, "sourceChunkIds": ["chunk-ds-007"]}
  ],
  "pendingNodeCount": 0,
  "pendingEdgeCount": 2,
  "truncated": false,
  "generatedAt": "2026-03-01T08:00:00Z"
}
```

约定：

- B 不输出坐标、不做布局与交互；`symmetric` 只提示是否需要箭头。
- 待确认数据用 `status` 区分并按需置灰；正式页面应默认只看 `CONFIRMED`。
- `truncated=true` 时前端需要提示“图较大已截断”，并按 `chapterId` 分批拉取。
- 搜索可以同时匹配 `name` 与 `aliases`（后端 `match_knowledge_points` 也支持）。
- 节点详情页展示“来源”时，用 `sourceChunkIds` 回查 A 的原文；B 不保存原文。

## 4. 错误映射

| B 的异常 | 建议 HTTP 语义 |
| --- | --- |
| `GraphNotFoundError` | 404 `RESOURCE_NOT_FOUND` |
| `GraphConflictError` | 409 `CONFLICT` |
| `GraphValidationError` | 400/422 `VALIDATION_ERROR` |
| `GraphModelError` | 503 `MODEL_UNAVAILABLE` |
| 存储异常 | 503 `DEPENDENCY_UNAVAILABLE` |

公开错误正文只保留语义信息，不回显用户输入与异常细节（沿用 `app/main.py` 的
错误处理器约定）。

## 5. 联调前必须确认

1. 知识点/关系 ID 规则是否冻结（当前为 B 内部草案）。
2. 状态枚举是否按任务书措辞调整（当前沿用 `python-data.md`）。
3. 教师校准走“Java 调用 B”还是“前端经 Java 授权后调用 B”（`python-services.md`
   标注为 TBD）。
4. 审核表与 `revisionId` 的关联字段。
5. HTTP 路由前缀、鉴权头与 `X-Request-ID` 透传方式由负责人最终确定。
