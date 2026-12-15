# Document 验收矩阵

> 更新：2026-12-08 ｜ 范围：仅 `document` ｜ Retrieval 独立验收，不计入本表

本表依据《A 文档处理与 RAG 检索开发任务书》整理，只记录 Document
解析、清洗、结构化、Chunk、来源、版本和查询能力。Embedding、BM25、
索引、RRF、Rerank、Milvus 和检索质量评测属于独立 Retrieval 模块。

## 功能验收

| 验收项 | 当前实现 | 测试证据 | 状态 |
| --- | --- | --- | --- |
| PDF、Word、PPT/PPTX、图片、TXT/Markdown 接入 | MinerU 主路径、`MinerUAdapter`、本地文本与结构保存 | `test_document_mineru_adapter.py`、`test_document_service_formats.py`、真实脱敏样例本地验证 | 本地通过；真实二进制 CI 夹具待补 |
| 标题、章节和结构提取 | Markdown fence/标题、DOCX 标题表格、PPTX 幻灯片/备注/组合形状 | `test_document_parser.py`、`test_document_docx.py`、`test_document_pptx.py` | 通过 |
| 页码、幻灯片、bbox 和段落定位 | `SourceLocator` 与 Chunk metadata | `test_document_contract.py`、`test_document_mineru_adapter.py` | 通过；无几何格式保持 null |
| 文本清洗 | 控制字符、空白、同一页重叠重复、页眉页脚、页码、人工检查 | `test_document_cleaning.py` | 通过 |
| 原始解析与清洗审计保留 | Raw Artifact 和 Cleaning Report 独立保存 | `test_document_repository.py`、`test_document_sqlalchemy_repository.py` | 通过 |
| Chunk 切分和重叠 | `min_chars`、`max_chars`、overlap、标点/公式边界 | `test_document_processor.py` | 通过；`maxChars` 采用优先上限，仅末段合并可超限 |
| Chunk Set 版本隔离 | 配置变化生成新 Set/Chunk ID；新 Set 保持 `READY`，显式激活、单 Active 和回滚 | `test_document_processor.py`、`test_document_repository.py`、`test_document_chunk_set_service.py` | Python、SQLite、PostgreSQL 和真实 PG 通过 |
| 重复导入幂等 | 相同资源版本与切分配置复用结果 | `test_document_repository.py`、`test_document_service.py`、PostgreSQL 集成测试 | 本地与真实 PostgreSQL 并发通过 |
| 资源版本更新与旧版本失效 | 新版本 ACTIVE 时旧版本 SUPERSEDED；REVOKED/DELETED 停止查询 | `test_document_lifecycle_service.py`、Repository 生命周期与 PostgreSQL 测试 | Python/PostgreSQL 通过；Java 通知未联调 |
| 空文件、损坏、加密、格式和编码错误 | 稳定内部错误映射为公共 `ValidationError` | `test_document_errors.py`、格式解析测试 | 通过 |
| 文件读取授权边界 | 先授权再读取，拒绝客户端本机路径 | `test_document_access.py`、`test_document_source.py` | Python 接口通过；Java 权限数据待接 |
| 异步解析任务 | Task/Outbox、原子 claim/lease、Worker、重试和事件 | Task/Worker/HTTP 测试、Document E2E | 本地通过；Taskiq/RabbitMQ 未接 |
| 状态查询和 SSE | 202、状态查询、终态事件、`Last-Event-ID` 重放 | `test_document_http.py`、E2E | opt-in 通过；正式 Java 路径待确认 |
| B 消费公共 `DocumentChunk` | 公共 schema JSON 往返；A 扩展字段只通过模块明细接口返回 | `test_document_contract.py`、`test_platform_contracts.py` | 通过；公共契约未修改 |
| 独立 Mock 替换 | `MockResourceContentReader`、AccessPolicy、任务依赖均可注入 | `test_document_mock_source.py`、Source/Access/Task 测试 | 通过；不进入生产默认装配 |
| A 模块组合入口 | `build_document_runtime` 统一装配 Service、SQL Repository/Task Store 和可注入依赖 | `test_document_composition.py` | 通过；全局应用挂载仍由负责人批准 |
| 视频 ASR 和时间轴 | 预留时间轴字段 | — | 第二阶段，不在首版 Document 验收 |

## 测试与交付基线

| 项目 | 当前状态 | 仍需完成 |
| --- | --- | --- |
| 单元测试 | Document 格式、清洗、切分、版本和错误均有覆盖 | 持续补边界 |
| 契约测试 | 公共 `DocumentChunk` 可由 B 消费；A 扩展字段通过 `list_chunk_details` 提供 | B 需要扩展字段时接入 A 明细接口 |
| SQLite 集成 | Repository、Task、Event、E2E 通过 | — |
| PostgreSQL 集成 | 真实 PostgreSQL 8 项通过；迁移降级/升级、漂移检查通过 | — |
| 真实脱敏文件 | 7 份本地验证通过 | 来源/脱敏确认后进入 CI 夹具 |
| 合成 CI 夹具 | TXT/MD、DOCX、PPTX、固定 PDF/PNG/损坏 PDF、MinerU JSON 和任务 E2E | 真实脱敏二进制夹具仍待授权 |
| Java/MinIO 联调 | 只有公开边界和替身 | 正式凭据、权限、对象读取和回调 |
| 独立运行示例 | Document-only 示例和进程级测试已提供 | — |

## Retrieval 排除项

以下不属于 Document 完成标准：

- Embedding 和向量化。
- BM25、稠密、混合召回。
- RRF 和 Rerank。
- Milvus 集合与索引验证。
- RetrievalEvidence 排序、引用和检索评测集。
