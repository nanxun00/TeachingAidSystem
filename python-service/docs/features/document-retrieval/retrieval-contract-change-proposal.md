# Retrieval 公共契约变更提案

> 状态：待负责人审核 ｜ 更新：2026-12-11 ｜ 代码状态：未修改公共 Schema

## 1. 当前状态

公共 `RetrievalEvidence` 目前已经包含：

- `resourceId`
- `resourceVersion`
- `chunkId`
- `content`
- `sourceLocator`
- `courseId`
- `chapterId`
- `sourceReference`
- `retrievalScore`
- `rerankScore`
- 最终 `rank`
- `retrievalTraceId`

其中 `courseId`、`chapterId` 和 `sourceReference` 已由当前本地公共 Schema
提供，但仍需负责人最终审核。

任务书要求 Evidence 至少覆盖检索策略/通道和排序信息，因此建议评估以下候选：

- `channelHits` 是否用于逐证据记录 `bm25`、`dense` 原始排名和分数。
- RRF 是否作为融合结果保留在 `retrievalScore`，不重复作为通道。
- Rerank 是否继续使用独立 `rerankScore`。

仍待确认的是：

- 是否增加 `channelHits`。
- 是否额外公开 `chunkSetId`。
- 是否额外公开 `sectionPath`。
- 现有 `SourceReference + chapterId + sourceLocator` 是否已满足来源完整性。

## 2. 建议的通道结构

```text
class RetrievalChannelHit(Contract):
    channel: "bm25" | "dense"
    rank: positive integer
    score: finite number | null
```

建议 `RetrievalEvidence.channelHits` 是 `RetrievalChannelHit` 列表，默认空数组。
同一 Chunk 被两个通道召回时，一条证据中保存两个通道命中，不重复返回证据。

约束：

- `channelHits` 中同一 `channel` 最多出现一次。
- `rank` 必须是正整数。
- `score` 有值时必须是有限数。
- RRF 不进入 `channelHits`。
- `rerankScore` 不混入 `channelHits`。
- 最终 `rank` 表示 RRF 或 Rerank 后的展示顺序。

示例：

```json
{
  "channelHits": [
    {"channel": "bm25", "rank": 3, "score": 8.2},
    {"channel": "dense", "rank": 1, "score": 0.91}
  ]
}
```

## 3. 消费方

| 消费方 | 用途 | 兼容工作 |
| --- | --- | --- |
| Question AI（成员 C） | 题目生成、查重和证据引用 | 验证新增字段和旧 JSON |
| Learning Analytics（成员 D） | 资源推荐、证据回溯 | 验证新增字段和旧 JSON |
| Agent Tool | 检索结果解释和工具输出 | 更新 Tool 输出 Schema |
| 后续 HTTP API | 返回可审计的检索证据 | 更新 OpenAPI 和响应测试 |

Knowledge Graph（成员 B）主要通过 `DocumentChunk` 消费文档内容，不以 `RetrievalEvidence` 为主入口。

## 4. 兼容影响

- 如果批准，建议 `channelHits` 默认空数组，旧 JSON 不提供该字段时仍可反序列化。
- 严格执行旧 Pydantic `extra="forbid"` 的消费方仍需要更新消费模型。
- 现有 `retrievalScore`、`rerankScore`、`rank` 和 `retrievalTraceId` 不重命名。
- `strategy` 保持字符串类型，不改为枚举。
- `chunkSetId`、`sectionPath` 如确认新增，建议第一阶段仍设为可选。

## 5. 实施清单

1. [ ] 负责人审核字段和兼容策略。
2. [ ] 经批准后新增 `RetrievalChannelHit`。
3. [ ] 增加 `RetrievalEvidence.channelHits`，默认空数组。
4. [ ] 补序列化、反序列化和旧 JSON 兼容测试。
5. [ ] 将内部通道分数映射到公共证据。
6. [ ] 补 C/D/Agent 消费方兼容测试。
7. [ ] 更新数据契约和 OpenAPI。

## 6. 待确认

- `chunkSetId` 和 `sectionPath` 是否必须作为独立 Evidence 字段。
- 如果新增，第一期的可选期何时结束。
- 是否需要升级 Schema/API 版本。

负责人确认前不修改公共 Schema；Retrieval 内部可保留通道分数用于后续映射。
