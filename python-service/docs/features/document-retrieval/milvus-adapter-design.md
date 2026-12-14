# Milvus Adapter Design

> 状态：Fake Client 契约通过，正式适配待联调 ｜ 更新：2026-12-13

## 目标

Milvus 适配器实现现有 `RetrievalIndex` 边界，保持 BM25、RRF、Rerank 和 Document 激活流程不变。部署模式、版本、集合命名、分区/分片参数、资源规格和连接凭据尚未确认，因此本阶段不写入正式适配器或猜测环境值。

## 边界

- Retrieval 只依赖注入的 Milvus Client，不导入 Document Repository。
- 每个索引仍绑定 `chunkSetId`、`chunkConfigHash`、`indexVersion`、Embedding 模型版本和向量维度。
- 文档主键使用 `chunkId`；查询过滤至少包含租户、课程和资源授权范围。
- Embedding 在写入前由 `EmbeddingGateway` 生成；模型或维度变化必须重建，不能原地混写。
- BM25 是否也迁移到 Milvus 全文能力属于后续对比项；当前保持独立内存 BM25 通道，避免把 RRF 与向量库操作混淆。

## 构建与激活

1. 通过 Document 公共 Service 读取目标 Chunk Set 快照。
2. 在新集合版本或 staging 前缀中写入 Chunk、向量和索引描述。
3. 校验 Chunk 数、模型版本、维度、抽样召回和过滤条件。
4. 校验失败时删除 staging 数据并保持 Document 当前 Active Set 不变。
5. 校验成功后调用 Document 公共 `activate_chunk_set`。
6. 激活后的清理采用延迟删除，避免进行中的请求失去索引。

## 搜索

- Dense 通道执行向量 Top-K，返回 `ScoredChunk`，与 BM25 通道保持相同内部边界。
- Retrieval Service 在授权过滤后执行 RRF；Milvus 分数不直接作为融合权重。
- Rerank 是独立的后置可选阶段，不由 Milvus 集合参数隐式启用。

## Fake Client 契约

`MilvusIndexPublisher` 通过注入的 `MilvusClient` 固定以下行为：

- `stage` 只创建 staging 集合和写入向量，不切换 alias。
- `promote` 校验 Chunk 数、Chunk Set、模型版本、向量维度、有限数值和 Chunk ID 唯一性。
- staging 校验失败时删除 staging，当前 alias 保持不变。
- 如果 staging 后 alias 已被其他流程修改，拒绝 promotion。
- `rollback` 将 alias 切回此前集合；首次发布可回退到无 alias。
- `delete` 拒绝删除当前 alias 指向的 active 集合。
- staging、alias 和集合名称全部由调用方传入，不写死正式部署参数。

契约测试见 `python-service/tests/test_retrieval_milvus_contract.py`。

## 待确认

- Milvus 版本、部署模式和连接配置。
- 集合/数据库命名策略、租户隔离方式和资源权限过滤字段。
- 索引类型参数、分片/分区、一致性级别和超时。
- staging/active 别名或元数据激活方案。
- 大规模删除、模型切换和回滚的运维窗口。
