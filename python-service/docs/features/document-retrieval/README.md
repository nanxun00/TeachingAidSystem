# Document 模块使用与边界

> 状态：本地首版通过，外部联调进行中 ｜ 更新：2026-12-08

本文记录当前已实现的 Document 能力、错误边界、转换适配器和 Mock 使用方式。完整需求仍未交付，具体缺口以项目进度和评测账本为准。

Document 验收项、测试证据和外部阻塞见
[Document 验收矩阵](document-acceptance-matrix.md)。Retrieval 独立验收，不计入该矩阵。

## 独立 Document 示例

从 `python-service/` 运行：

```powershell
uv run --locked python docs/features/document-retrieval/example_document_ingestion.py
```

示例只使用 Document 模块、合成 Markdown、内存 Repository 和可注入授权/读取替身，
输出解析文档、Chunk Set、Chunk 数量和来源定位摘要，不调用 Retrieval。

## Mock Resource Provider

`MockResourceContentReader` 位于
`app/modules/knowledge_engine/document/mock.py`，供 Java/MinIO 未接入时的测试、
示例和上下游联调使用：

```python
from app.modules.knowledge_engine.document.mock import (
    MockResourceContentReader,
)

reader = MockResourceContentReader.from_resources(
    [(resource_ref, payload_bytes)]
)
```

- 只按已注册的 `resourceId + resourceVersion + courseId` 返回内存字节。
- 不接受客户端文件路径，不访问文件系统或 MinIO。
- 未知资源返回 `ResourceNotFoundError`。
- 资源授权仍由 DocumentService 在调用 Reader 前执行。
- 不会被生产默认装配使用。

## 当前能力

- 解析 UTF-8 TXT/Markdown；PDF、Word、PPT 和图片通过 MinerU 云端 API。
- 保留 Markdown/DOCX 标题层级，DOCX/PPTX 表格，PPTX 演讲备注和组合形状文本。
- 生成带资源、版本、课程、章节、页码或幻灯片和 source locator 的 `DocumentChunk`。
- 公共 `DocumentChunk` 保持 `main` 既有结构不变；A 内部的 `knowledge_engine.schemas.DocumentChunk` 额外携带 Chunk Set 版本和 `SourceReference`。
- 多版本 Chunk Set 并存；切分配置变化只生成新的 Set/Chunk ID，不改变文档 ID。所有新 Set 先保持 `READY`，首个 Set 也不自动 Active。
- 区分算法版本 `chunkerVersion` 与配置指纹 `chunkConfigHash`；内存仓储支持单 Active、显式激活和回滚。
- SQLAlchemy async Repository 持久化 Document、Raw Artifact、清洗报告、Chunk Set 和 Chunk；Alembic 已在 SQLite 和真实 PostgreSQL 完成升级/降级与漂移检查。
- tenant 来自已验证用户上下文，数据库以 `(tenantId, documentId/chunkSetId/chunkId)` 复合键隔离；一文档最多一个 Active 由部分唯一索引保证。
- 查询默认只返回当前 Active Chunk Set；显式传入 `chunkSetId` 可读取同文档的 `READY` 或历史 Set。
- 先校验资源和身份授权，再读取或接收文件内容；查询同样检查资源权限。
- 清洗控制字符、零宽字符、NBSP 和普通正文空白，保留代码围栏和列表缩进。
- 同页完全重复且 bbox IoU 达到 0.8 时只保留首次；跨页重复和近似重复保留。
- PDF/图片输出出现替换字符时自动以 OCR 模式重试；仍异常则保留原文并标记人工检查，不做 LLM 改写。
- 显式页码块从正文移除并写入清洗审计；重复页眉页脚达到总页数 60% 且至少出现 3 页时移除。
- 清洗报告与原始 MinerU JSON 分开保存，原始解析结果不被清洗结果覆盖。
- MinerU bbox 同时写入公共 `SourceLocator.boundingBox` 和原始 block metadata；无可靠几何信息的 TXT、DOCX/PPTX 保持 `boundingBox=null`。
- 切分窗口以 `maxChars` 为优先上限，仅末段不足 `minChars` 时与前一窗口合并并允许超过上限；非空白文本的 overlap 精确按配置字符数重叠。
- 小数、常用点号缩写和公式边界不会因普通句点规则被从词元内部切开；无可用边界时按字符窗口切分。

## A 模块组合入口

`app/modules/knowledge_engine/document/composition.py` 的
`build_document_runtime` 负责在 A 内部装配 Document Service：

- 调用方必须注入 `ResourceContentReader` 和 `DocumentAccessPolicy`；Java/MinIO
  未接通时继续使用 Mock，不把本机路径或权限判断写入 Document。
- 可以直接注入内存 Repository、Task Store 和 ParserRegistry 用于测试/示例。
- 注入 SQLAlchemy engine 时，组合入口创建 SQL Document Repository 和 SQL Task Store。
- 未注入 ParserRegistry 时，从 `Settings` 创建 MinerU ParserRegistry。
- 组合入口不修改全局 FastAPI Router、认证依赖或公共集成层；正式挂载仍由负责人批准后在应用组合层完成。

## Retrieval 最小闭环

- `DocumentServiceChunkSource` 只通过 A 模块 Service 的 `get_document`、`list_chunk_sets` 和 `list_chunk_details` 读取当前 Active Chunk Set 或指定待激活 Chunk Set；分页前后校验版本未切换，并拒绝混合或重复 Chunk。
- BM25 保持独立召回通道，中文使用字符 unigram/bigram，英文和数字按连续词元处理。
- `ModelGatewayEmbeddingGateway` 适配平台模型网关；`FakeEmbeddingGateway` 使用确定性 feature hashing，仅用于本地测试和固定评测。
- `InMemoryVectorIndex` 提供稠密 build/update/rebuild/delete/validate/search。索引描述绑定 `chunkSetId`、`chunkConfigHash`、索引版本、Embedding 模型版本、向量维度和 Chunk 数量。
- `RetrievalConfig` 集中配置 Top-K、候选倍数、RRF `k`、BM25/稠密通道权重和 Rerank 启停，不在服务中散落 Top-K 常量。
- `RetrievalConfig` 还配置最大候选倍数和扩展倍数；授权过滤后候选不足时逐级扩大召回，并记录扩展或耗尽告警。
- `RetrievalProfileRegistry` 支持调用方注入命名业务配置；不预设未经确认的生产 Top-K 默认值，见 [Top-K 配置档案](retrieval-profiles.md)。
- `RetrievalDiagnostics` 通过可选回调记录候选数、扩展次数、通道候选数、Rerank 状态和耗时，不修改公共结果，见 [内部诊断](retrieval-diagnostics.md)。
- `RetrievalApplicationService.search` 保持公共 `RetrievalResult` 不变；`search_detailed` 额外返回 `channelHits`、Chunk Set 版本、章节路径和 `SourceReference`，并支持类型化 `RetrievalFilters`。两条路径都分别执行 BM25 与稠密召回，在授权和资源过滤后使用 RRF 融合。RRF 只融合通道排名，不承担 Rerank 语义。
- `CourseIndexCatalog` 为同一课程中的多个 Chunk Set 分别维护 BM25/向量索引；课程搜索先在各 Set 内融合本地排名，再进入 BM25/Dense 外层 RRF。
- 同一 `chunkSetId` 只允许相同内容幂等重建；不同内容必须使用新 Chunk Set，避免并发覆盖和版本串用。
- Rerank 是独立可选阶段；启用但 Reranker 缺失或不可用时返回 `RERANK_UNAVAILABLE` 警告并回退 RRF 结果。
- `RetrievalIndexBuildCoordinator` 仅在 BM25 与稠密索引都构建并验证成功后，调用 Document 公共 `activate_chunk_set`，不直接修改 Document 表。
- `CourseIndexBuildCoordinator` 将“构建并验证 → 激活 Document Chunk Set → 提交课程目录”串成一次流程；目录提交失败时尝试回滚此前 Active Set。
- `IndexCatalogStore` 只持久化索引元数据和后端描述；恢复时通过 Document 公共 Chunk Set Loader 重新取得内容，不把 Chunk 正文复制为 Retrieval 权威数据。
- 目录恢复采用全部成功后再发布的策略；任一快照缺失不会留下部分恢复状态，多条记录恢复仍执行资源版本替换规则。
- `RetrievalIndexLifecycleService` 接收明确资源状态：`SUPERSEDED/REVOKED/DELETED` 删除匹配索引，`ACTIVE` 必须走索引发布协调器；支持通过公共 Loader 恢复指定 Chunk Set。
- 集成测试使用真实 `DocumentApplicationService` 和 SQLite Repository 跑通解析、切分、索引、激活和课程检索；同一资源新版本发布后，旧版本索引从课程目录移除。
- 固定合成评测集包含 50 条问题及相关 Chunk 标注，测试输出 Recall@10、MRR@10、来源正确率和 p50/p95 延迟。
- 同一固定数据集已支持 BM25、Hybrid、Hybrid+Rerank 对照，详见 [Retrieval 评测报告](retrieval-evaluation-report.md)。
- 评测集字段、相关性判定、双人标注流程、指标定义和失败案例格式见 [评测集与人工标注规范](retrieval-evaluation-annotation-guide.md)。
- `RerankCostTracker` 记录调用次数、候选数量、输入字符和可注入的估算成本；正式 Provider 接入后替换成本单价。
- 公共 `RetrievalEvidence` 不新增字段；A 模块自己的 `knowledge_engine.schemas.RetrievalEvidence` 在公共模型之上携带课程、章节、`SourceReference`、`channelHits`、`chunkSetId` 和 `sectionPath`。实现说明见 [Retrieval 模块契约说明](retrieval-contract-change-proposal.md)。
- 检索能力与缺口汇总见 [Retrieval 验收矩阵](retrieval-acceptance-matrix.md)，真实 PyMilvus 客户端、向量索引和容器测试命令见 [Milvus 适配器设计](milvus-adapter-design.md)。
- 多 Chunk Set 课程索引的边界、更新和删除语义见 [课程级索引目录](retrieval-course-catalog.md)。
- 资源失效处理和回滚恢复边界见 [Retrieval 索引生命周期](retrieval-lifecycle.md)。

## Retrieval 独立示例

从 `python-service/` 运行：

```powershell
uv run --locked python docs/features/document-retrieval/example_retrieval.py
```

示例使用合成课程数据、Document 读取替身、Fake Embedding 和内存索引，
通过 A 的 `list_chunk_details` 与 `search_detailed` 完成课程索引构建与混合检索，
并输出 A 模块扩展 `DocumentChunk`、`SourceReference` 和 `RetrievalEvidence` 中的
资源、版本、章节、页码、通道命中和检索策略信息。示例不调用外部模型、
Java、MinIO 或 Milvus。

当前合成评测环境使用内存 BM25、确定性 Fake Embedding 和 128 维向量，只证明实现闭环与可重复性，不代表生产模型或 Milvus 的质量承诺：

| 数据集版本 | 问题数 | Top-K | Recall@K | MRR@K | 来源正确率 | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `2026-12-08.1` | 50 | 10 | 1.0000 | 0.9392 | 1.0000 | 1.1871 ms | 1.3984 ms |

## Document 任务运行

- `DocumentApplicationService` 已提供 `submit_ingestion`、`execute_ingestion`、任务/事件查询、幂等键、任务状态迁移和执行前 principal 重新解析。
- Task 与 Outbox 已有 SQLAlchemy 持久化；任务和创建事件在同一数据库事务中写入，支持重启恢复和幂等唯一约束。
- Outbox 支持原子 claim token、lease 过期恢复、成功后发布标记和失败释放重试。
- 任务支持原子 claim token/lease 和长任务自动续租；可重试故障回到 `QUEUED`，永久故障或尝试耗尽进入 `FAILED`，旧 Worker 不能覆盖新 claim。
- `DocumentOutboxDispatcher` 通过可注入 Publisher 投递任务；`DocumentTaskWorker` 幂等消费 taskId。
- TaskEvent 与任务状态同事务持久化；opt-in HTTP 适配提供 202 创建、状态查询和 SSE `Last-Event-ID` 重放。
- 已有 HTTP→Outbox→Worker→SSE→SQLite Repository→Document/Chunk 查询端到端测试。
- 内存和 SQL Repository 支持设置资源版本生命周期状态；失效、撤权或删除状态会阻止该版本的文档、Chunk Set 和 Chunk 查询。
- `DocumentApplicationService.set_resource_version_status` 会重新校验授权；新版本 ACTIVE 时旧 Active 版本转为 SUPERSEDED，REVOKED/DELETED 后停止全部查询。
- 当前资源生命周期状态由 Repository 方法接收；Java 事件协议、通知重试和定时对账仍待联调。

## 输入边界

Service 接收 Java 签发的 `ResourceRef` 和已验证的 `VerifiedUserContext`。禁止把客户端本机路径作为输入。

文件读取通过注入的 `ResourceContentReader`。Java/MinIO 未接通时，开发与测试可使用共享
`MockResourceContentReader`：

```python
from app.modules.knowledge_engine.document.mock import (
    MockResourceContentReader,
)

reader = MockResourceContentReader.from_resources(
    [(resource, payload_bytes)]
)
```

Mock 只用于测试、示例或联调，不接受文件路径。正式实现应读取 Java 授权范围内、明确的 MinIO 对象引用。

## MinerU 云端边界

正式主路径使用官方 `mineru==4.3.0` 客户端和：

```dotenv
MINERU_API_URL=https://mineru.net/api
MINERU_API_KEY=本地环境变量或 .env
```

`MinerUCloudClient` 把资源字节写入进程临时目录，调用官方 `MinerUApiParser`，随后删除临时文件。`MinerUAdapter` 将 Middle JSON 2.0 转换为 `ParsedContent`。

PDF 和图片使用可配置解析档位；Word、PowerPoint 等 Office 文件由 MinerU 固定使用本地原生 `flash` 路径。旧 `.doc/.ppt` 不再默认要求 LibreOffice；`DocumentConverter` 保留为可选降级边界。

当前已完成合成文件和 7 份本地脱敏文件的云端验收：普通/扫描 PDF、DOCX、PPTX、JPG、旧 `.doc` 和旧 `.ppt` 均可解析。真实教学文件只保存在本地忽略目录，原始响应也仅写入该目录。

## 错误边界

解析器内部使用 `DocumentProcessingError` 和稳定内部代码：

| 内部代码 | 含义 | Service 公共异常 |
| --- | --- | --- |
| `EMPTY_DOCUMENT` | 无正文或清洗后为空 | `ValidationError` |
| `ENCRYPTED_DOCUMENT` | 加密文件无法解析 | `ValidationError` |
| `INVALID_ENCODING` | 文本不是合法 UTF-8 | `ValidationError` |
| `LEGACY_FORMAT_REQUIRES_CONVERSION` | 需要旧格式转换 | `ValidationError` |
| `MIME_EXTENSION_MISMATCH` | 文件类型与扩展名冲突 | `ValidationError` |
| `PARSE_FAILED` | 文件包损坏或无法解析 | `ValidationError` |
| `UNSUPPORTED_MEDIA_TYPE` | 没有可用解析器 | `ValidationError` |

公共异常保留内部异常作为 `__cause__`，供日志诊断；HTTP 层不得输出用户文件正文或本机路径。

## 当前限制

- 真实脱敏样例的固定回归夹具尚未加入 Git；当前验收依赖本地文件。
- 已加入完全合成的固定 PDF、PNG、损坏 PDF 和 MinerU JSON 夹具；它们不替代真实脱敏文件验收。
- 云端 `page_range` 在测试中返回 `page_range_invalid`，暂不依赖该能力。
- Document 不负责 Embedding、索引构建或索引验证。Retrieval 已有内存 BM25、稠密召回、RRF、可选 Rerank、验证后激活闭环，以及真实 PyMilvus 2.4.15 客户端和 MilvusVectorIndex；已连接外部 Milvus 2.4.15 完成写入、alias 切换、回滚、检索和删除验证。
- 公共 `RetrievalEvidence` 保持 `main` 原结构；A 模块扩展 Evidence 已返回资源、版本、Chunk、课程、章节、来源定位、最终分数、最终排名、trace、`bm25`/`dense` 通道命中、`chunkSetId` 和 `sectionPath`。
- Document 公共 Service 可按指定 Chunk Set 分页读取 Chunk，但尚无按课程发现文档的方法；调用方仍需先通过已批准入口定位文档和 Chunk Set。
- 课程级目录已支持接收多个版本一致的 Chunk Set 快照并聚合召回，但自动发现课程下文档及生命周期事件同步仍未实现。
- A 模块 Chunk Set Service 已支持查询、激活和回滚，但 HTTP 管理接口仍等待 Java 权限和路由契约确认。
- Document 状态/SSE 路由是 opt-in 本地适配；正式 Java 认证、Taskiq/RabbitMQ 投递和回调仍未接通。
- SQL 仓储已通过 SQLite 文件库和迁移往返测试；2026-12-08 已临时加载本地 `TEST_DATABASE_URL` 完成真实 PostgreSQL 8 项集成测试，其他环境仍需显式提供该变量。
- 资源版本生命周期状态已持久化，但 Java 生命周期通知、撤权同步和对账仍未实现。
- `documentId` 在切分配置变化时保持稳定，`chunkSetId` 和 Chunk ID 重新生成；
  checksum、默认大小和解压上限仍待确认。
- 尚有合成 Markdown HTTP→Worker→SQLite E2E；真实教学文件固件、B 模块消费和正式业务验收仍未完成。

## 验证

在 `python-service/` 执行：

```powershell
python -m uv run --locked pytest -q --ignore=tests/test_uvicorn.py
```

`test_uvicorn.py` 的 Windows 关闭断言必须单独执行并如实记录，不得省略后宣称全部测试通过。
