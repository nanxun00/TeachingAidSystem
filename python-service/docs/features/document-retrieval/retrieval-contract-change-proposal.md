# Retrieval 模块内部契约说明

> 状态：已实现 ｜ 更新：2026-12-15 ｜ 公共契约：未修改

## 1. 结论

公共 `app.contracts.resources.RetrievalEvidence` 和 `RetrievalResult` 保持
`main` 原结构，不增加 `courseId`、`chapterId`、`sourceReference`、
`channelHits`、`chunkSetId` 或 `sectionPath`。

A 模块在自己的 `app.modules.knowledge_engine.schemas` 中定义扩展模型：

- `SourceReference`
- `DocumentChunkSet`
- `DocumentChunk`
- `RetrievalChannelHit`
- `RetrievalEvidence`
- `DetailedRetrievalResult`
- `RetrievalFilters`

这些模型只由 A 模块的明细接口返回或接收，不改变公共 DTO 和其他模块现有测试。

## 2. 公共与明细接口

### `RetrievalApplicationService.search`

- 保持 `main` 的公共方法签名和返回模型。
- 返回公共 `RetrievalResult` 和公共 `RetrievalEvidence`。
- 非空 `filters` 仍被拒绝，不改变既有行为。

### `RetrievalApplicationService.search_detailed`

- 返回 A 模块 `DetailedRetrievalResult`。
- Evidence 额外包含课程、章节、Chunk Set、章节路径和 `SourceReference`。
- Evidence 的 `channelHits` 记录 BM25/Dense 各自原始排名和分数。
- 接受类型化 `RetrievalFilters`。

## 3. RetrievalFilters 语义

```python
class RetrievalFilters(Contract):
    resource_ids: list[Identifier] | None = None
    chapter_ids: list[Identifier] | None = None
    document_ids: list[Identifier] | None = None
    chunk_set_ids: list[Identifier] | None = None
```

- 字段为 `None`：不增加该维度过滤。
- 同一字段多个值使用 OR。
- 不同字段之间使用 AND。
- 空列表表示没有符合条件的结果，不退化为不过滤。
- 过滤在课程授权和资源授权之后执行，不能扩大可见范围。

## 4. channelHits 语义

```json
{
  "channelHits": [
    {"channel": "bm25", "rank": 1, "score": 5.4},
    {"channel": "dense", "rank": 2, "score": 0.91}
  ]
}
```

- 同一 Chunk 被两个通道召回时，在一条 Evidence 中保存两条通道命中。
- `channel` 只允许 `bm25` 和 `dense`。
- `rank` 是通道内 1 起始排名。
- `score` 是该通道原始分数；不存在时为 null。
- RRF 融合分数保存在 `retrievalScore`，Rerank 分数保存在 `rerankScore`，
  均不混入 `channelHits`。
- 最终 `rank` 表示 RRF 或 Rerank 后的展示顺序。

## 5. 兼容性

- B/C/D 继续使用公共 `DocumentChunk`、`RetrievalEvidence` 和 `RetrievalResult` 时，
  行为与 `main` 一致，不需要增加必填字段。
- B/C/D 或后续 Agent 需要 A 的扩展字段时，调用 A 模块的
  `list_chunk_details` 或 `search_detailed`。
- `search` 与 `search_detailed` 的内部检索、授权、RRF 和 Rerank 逻辑一致；
  区别只在扩展字段暴露和类型化过滤。

## 6. 验证

- `tests/test_retrieval_service.py`：公共查询形状、明细来源、类型化过滤。
- `tests/test_retrieval_hybrid.py`：BM25/Dense 双通道命中。
- `tests/test_source_reference_contract.py`：A 模块 `SourceReference` 派生与一致性。
- `tests/test_document_contract.py`：A 扩展 Chunk 到公共 Chunk 的转换与兼容。
