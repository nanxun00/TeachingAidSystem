# Retrieval 课程级索引目录

> 状态：内存与元数据恢复实现完成 ｜ 更新：2026-12-11 ｜ 公共契约：未变更

## 目的

一个课程通常包含多个文档，每个文档又可能有多个 Chunk Set 版本。`CourseIndexCatalog` 允许 Retrieval 接收多个已经通过公共契约取得的 `ChunkSetSnapshot`，为每个 Chunk Set 独立维护 BM25 和向量索引，并以课程为单位搜索。

## 边界

- 输入是完整的 `ChunkSetSnapshot`，调用方负责通过 Document 公共 Service 取得数据。
- Catalog 不导入 Document Repository、ORM 或私有函数。
- 每个 Chunk Set 的索引描述必须绑定自己的 `chunkSetId`、`chunkConfigHash`、模型版本、向量维度和 Chunk 数量。
- 同一课程的不同 Chunk Set 必须使用相同 Embedding 模型版本和维度，否则拒绝加入目录。
- 不同 Chunk Set 之间的 `chunkId` 必须唯一；重复时拒绝更新。

## 生命周期

`upsert(snapshot)` 先在候选索引中完成 build 和 validate，验证通过后才替换目录中的旧版本。构建失败不会破坏当前可用索引。

同一 `chunkSetId` 只允许相同内容幂等更新；如果内容哈希或正文不同则拒绝，
必须由 Document 生成新的 Chunk Set。

同一课程、同一 `resourceId` 发布新资源版本时，课程目录只保留内存中的新版本索引；
旧版本索引不再参与课程召回。

`rebuildCourse(courseId)` 并发构建该课程全部候选索引，全部验证通过且确认目录版本未变化后，才一次性替换当前索引。

`delete(chunkSetId)` 删除指定 Set 的目录入口。`deleteResource(resourceId, resourceVersion, courseId)` 按精确资源版本撤销索引，区分字符串和整数版本，避免误删其他版本。`descriptor(courseId)` 返回该课程当前参与检索的 Chunk Set 排序、索引版本、模型版本、维度和 Chunk 总数。

新 Chunk Set 的完整发布链路由 `CourseIndexBuildCoordinator` 执行：

```text
构建并验证候选索引
→ Document 公共 Service 激活
→ 原子提交课程目录
```

如果目录提交失败，协调器尝试通过 Document 公共 Service 回滚此前 Active Set。

## 元数据恢复

`IndexCatalogStore` 只保存：

- 文档、Chunk Set、课程和资源版本标识。
- Chunk 配置哈希。
- BM25/Dense 索引版本。
- Embedding 模型版本、维度和 Chunk 数量。

Store 不保存 Chunk 正文。`restore` 通过 `ChunkSetSnapshotLoader` 调用 Document 公共 Service 重新获取 Chunk，再构建并验证索引。当前提供内存 Store，正式 PostgreSQL Store 待负责人确认。

## 搜索融合

课程搜索分两层处理：

1. 在每个 Chunk Set 内分别取得 BM25 和 Dense 排名。
2. 同一通道内按本地排名执行 RRF，避免直接比较不同 BM25 语料统计或不同索引分数。
3. 形成课程级 BM25 和 Dense 排名后，再由 `RetrievalApplicationService` 执行外层通道 RRF。
4. 授权和资源过滤应用于所有候选 Chunk，最终裁剪 Top-K。

该方式是两阶段排名融合，仍然不是 Rerank。Rerank 继续作为可选后置阶段运行。

## 当前限制

- Catalog 不自动从 Document 发现课程下有哪些文档或 Chunk Set。
- Catalog 已提供元数据 Store 和恢复流程，但正式持久化后端尚未接入。
- 当前没有 Milvus 后端和跨进程一致性。
- 授权策略仍需返回经过当前 Principal 校验后的 Chunk 集合。

测试见 `python-service/tests/test_retrieval_catalog.py`。
