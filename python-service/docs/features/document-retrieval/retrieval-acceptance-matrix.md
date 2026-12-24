# Retrieval 验收矩阵

> 更新：2026-12-11 ｜ 范围：Retrieval ｜ 数据：合成课程内容和确定性 Fake Embedding

## 功能

| 验收项 | 当前实现 | 测试证据 | 状态 |
| --- | --- | --- | --- |
| Chunk Set 公共读取 | `DocumentServiceChunkSource` 通过 Document 公共方法读取 Active 或指定 Set，检查分页一致性和重复 Chunk | `tests/test_retrieval_source.py` | 通过 |
| 索引描述 | 绑定 Chunk Set、配置哈希、索引版本、模型版本、向量维度和 Chunk 数 | `tests/test_retrieval_indexing.py`、`tests/test_retrieval_activation.py` | 通过 |
| Embedding Gateway 适配 | 适配 `ModelGateway.embed` 结果并校验模型与维度 | `tests/test_retrieval_indexing.py` | 通过 |
| 确定性 Fake Embedding | feature hashing，按文本稳定生成归一化向量 | `tests/test_retrieval_indexing.py` | 通过 |
| 稠密索引 | build/update/rebuild/delete/validate/search | `tests/test_retrieval_indexing.py` | 通过 |
| BM25 | 中文/英文/数字分词、排名、授权过滤 | `tests/test_retrieval_service.py` | 通过 |
| 命名业务配置档案 | 调用方注入场景配置，未知/空配置被拒绝，不写死生产默认值 | `tests/test_retrieval_profiles.py` | 结构通过，参数待确认 |
| 内部检索诊断 | 记录候选扩展、授权数、通道候选、Rerank 状态和耗时，公共契约不变 | `tests/test_retrieval_service.py`、[诊断说明](retrieval-diagnostics.md) | 通过 |
| 授权候选补召回 | 授权结果不足时按配置扩大候选，记录扩展/耗尽告警 | `tests/test_retrieval_service.py` | 通过 |
| 混合召回 | BM25 与 dense 独立召回后融合 | `tests/test_retrieval_hybrid.py` | 通过 |
| 多 Chunk Set 课程索引 | 按 Chunk Set 独立建索引、原子替换、删除、跨 Set 通道融合和课程隔离 | `tests/test_retrieval_catalog.py` | 通过 |
| 并发与版本保护 | 相同快照并发 upsert 幂等；同一 Chunk Set 不同内容拒绝覆盖 | `tests/test_retrieval_catalog.py` | 通过 |
| 恢复原子性 | 任一快照缺失时恢复不发布部分状态；恢复记录执行版本替换 | `tests/test_retrieval_catalog_store.py` | 通过 |
| 删除与重建并发 | 重建期间删除 Chunk Set 后拒绝发布旧重建结果 | `tests/test_retrieval_catalog.py` | 通过 |
| 资源状态失效 | `SUPERSEDED/REVOKED/DELETED` 幂等删除匹配索引，不跨课程误删 | `tests/test_retrieval_lifecycle.py` | 通过 |
| 回滚索引恢复 | 通过 Document 公共 Chunk Set Loader 重建并发布指定历史索引 | `tests/test_retrieval_lifecycle.py` | 通过 |
| RRF | 按通道排名融合，保留通道分数和排名 | `tests/test_retrieval_hybrid.py` | 通过 |
| 可选 Rerank | 启停、最终顺序和 `rerankScore` | `tests/test_retrieval_hybrid.py` | 通过 |
| Rerank 降级 | 缺失或不可用时记录 `RERANK_UNAVAILABLE` 并返回 RRF 结果 | `tests/test_retrieval_hybrid.py` | 通过 |
| 验证后激活 | 两个索引验证成功后调用 Document 公共激活；失败不激活 | `tests/test_retrieval_activation.py` | 通过 |
| 激活后课程发布 | 验证、激活、目录提交串联；目录提交失败时回滚旧 Active | `tests/test_retrieval_activation.py` | 通过 |
| 索引目录恢复接口 | 仅保存索引元数据，通过公共 Chunk Set Loader 重建；不保存 Chunk 正文 | `tests/test_retrieval_catalog_store.py` | 通过 |
| 真实集成链路 | Document Service + SQLite 完成解析→切分→索引→激活→检索；新版本隔离旧证据 | `tests/integration/test_document_retrieval_flow.py` | 通过 |
| 公共证据契约 | `search` 返回与 `main` 一致的 `RetrievalResult/RetrievalEvidence`，不增加字段 | `tests/test_retrieval_service.py`、`tests/contract/test_platform_contracts.py` | 通过 |
| A 明细证据与来源 | `search_detailed` 返回课程、章节、Chunk Set、来源引用、章节路径、排名与分数 | `tests/test_retrieval_service.py`、`tests/test_source_reference_contract.py` | 通过 |
| 逐通道命中 | `search_detailed` 返回 BM25/Dense 原始排名和分数 | `tests/test_retrieval_hybrid.py` | 通过 |
| 类型化过滤 | `search_detailed` 支持类型化 `RetrievalFilters`，在授权过滤后应用 | `tests/test_retrieval_service.py` | 通过 |
| 固定评测集 | 50 条课程问题及 Chunk 标注 | `tests/fixtures/retrieval/evaluation_questions.json` | 通过 |
| 质量与延迟报告 | Recall、MRR、来源正确率、p50/p95 | `tests/evaluation/test_retrieval_evaluation.py` | 通过 |
| BM25/Hybrid/Rerank 对照 | 同一 50 条数据集比较三种策略 | [评测报告](retrieval-evaluation-report.md) | 通过；合成数据 |
| Rerank 成本统计 | 调用数、候选数、输入字符和可注入估算成本 | `tests/test_retrieval_hybrid.py`、`tests/evaluation/test_retrieval_evaluation.py` | 通过；测试单价 |
| 评测失败明细 | 保留问题、相关/实际 Chunk、Recall、RR、来源正确性并可 JSON 序列化 | `tests/evaluation/test_retrieval_evaluation.py` | 通过 |
| 人工标注规范 | 数据格式、相关性标准、双人标注、指标和版本管理 | [标注规范](retrieval-evaluation-annotation-guide.md) | 已建立；真实标注待提供 |
| 独立 Mock/运行示例 | 合成课程数据完成建索引、混合检索和来源输出 | `example_retrieval.py`、`tests/test_retrieval_example.py` | 通过 |
| Milvus 发布器契约 | staging、验证、alias 切换、删除保护和回滚契约通过 | `tests/test_retrieval_milvus_contract.py` | 通过 |
| 真实 PyMilvus 适配器 | 使用 pymilvus 2.4.15 构建 Schema/HNSW、upsert/query、alias 和向量搜索；不写死部署参数 | `tests/test_retrieval_milvus_pymilvus_adapter.py` | 通过 |
| 真实 Milvus 集成 | 连接外部 Milvus 2.4.15，验证 staging、发布、回滚、搜索、删除及清理 | `tests/integration/test_retrieval_milvus.py` | 2 passed |

## 当前基线

2026-12-08 在仓库现有 Python 3.12 + `uv --locked` 环境运行：

```powershell
uv run --locked pytest -q -s tests/evaluation/test_retrieval_evaluation.py -k hybrid_retrieval_reports
```

结果：

```text
dataset=2026-12-08.1 cases=50 top_k=10
recall=1.0000 mrr=0.9392 source_accuracy=1.0000
p50_ms=1.1871 p95_ms=1.3984 failures=0
```

该结果来自确定性合成数据和 Fake Embedding，只用于回归比较。正式模型、真实脱敏课程语料、Milvus 和部署硬件上的指标仍需单独评测，不能表述为生产 SLA。

## 未完成

- 公共 `RetrievalEvidence` 保持不变；`channelHits`、`chunkSetId`、`sectionPath` 属于 A 模块扩展 Evidence，通过 `search_detailed` 返回。
- 正式 Embedding、Reranker Provider 和维度由 Python 技术负责人确认。
- Milvus 版本、部署参数、集合命名和资源规格待确认。
- 课程级文档发现和生命周期事件同步仍需 Document 公共接口授权。
- Retrieval HTTP 路由、Java 授权数据和默认应用装配尚未接入。

## 回归记录

2026-12-08 使用仓库锁定依赖执行：

| 命令 | 结果 |
| --- | --- |
| `uv run --locked pytest -q --ignore=tests/test_uvicorn.py` | 355 passed, 8 skipped |
| 临时加载 `.codex-local/test-database-url.txt` 后运行 PostgreSQL 集成测试 | 8 passed |
| `uv run --locked pytest -q tests/test_uvicorn.py` | 1 passed, 2 failed；两项均为已知 Windows 进程终止后未写入 `Application shutdown complete` |

连接串、请求正文和敏感配置未输出或写入文档。
