# Milvus Adapter Design

> 状态：真实 PyMilvus 2.4.15 适配及外部 Milvus 2.4.15 集成验证通过
> 更新：2026-12-19 ｜ 公共契约：未修改

## 1. 目标

Milvus 适配器负责真实向量写入、发布、查询、重建和删除；BM25、RRF、Rerank
和 Document Chunk Set 激活流程保持不变。

生产地址、版本、Token、数据库名、集合前缀和索引参数全部由调用方注入，
代码不写死部署值。

## 2. 实现结构

### `PyMilvusClient`

位置：

`app/modules/knowledge_engine/retrieval/milvus_pymilvus.py`

职责：

- 使用官方 `pymilvus==2.4.15` 的 `MilvusClient`。
- 创建带 `chunk_id` 主键、向量字段、资源/版本/Chunk Set metadata 和
  `chunk_json` 的 collection。
- 支持 collection 存在检查、upsert、flush、分页读取、统计和删除。
- 支持 alias 查询、创建、切换和删除。
- 支持按 `course_id` 过滤的向量搜索。
- SDK/网络异常统一映射为 `DependencyUnavailableError`。
- 不记录 Token、密码或完整请求正文。
- 受控导入 `pymilvus`，阻止其自动调用 `dotenv.load_dotenv()` 污染应用环境。

### `MilvusIndexPublisher`

保留原有 staging 发布边界：

1. 在新 collection 写入向量。
2. 校验数量、Chunk Set、模型版本、维度和 Chunk ID。
3. 校验成功后切换 alias。
4. 校验失败删除 staging，当前 alias 不变。
5. 支持回滚和禁止删除当前 active collection。

### `MilvusVectorIndex`

位置：

`app/modules/knowledge_engine/retrieval/milvus_vector_index.py`

实现 `RetrievalIndex`：

- `build/update/rebuild/delete/validate/search`
- 每个 Chunk Set 使用由 `collection_prefix + chunkSetId` 派生的安全 collection 名。
- Search 只返回当前课程 Chunk，仍需经过 Retrieval Service 的资源授权过滤。
- `chunk_json` 是索引派生数据，不是 Document 权威存储。

## 3. 向量字段

collection 保存：

- `chunk_id`：主键
- `vector`：稠密向量
- `course_id`
- `resource_id`
- `resource_version`
- `resource_version_type`：区分整数版本和字符串版本
- `chunk_set_id`
- `chunk_config_hash`
- `embedding_model_version`
- `chunk_json`：用于从向量命中恢复标准 A 模块 Chunk

资源版本先转字符串保存，同时保存原始类型，读取时恢复 `"03"` 与 `3`
的类型差异。

## 4. 默认与配置

`PyMilvusClient` 支持配置：

- `uri`
- `user` / `password`
- `token`（可选替代认证）
- `db_name`
- `timeout`
- `metric_type`，默认 `COSINE`
- `index_type`，默认 `HNSW`
- `index_params`，默认 `M=16, efConstruction=200`
- `search_params`，默认 `ef=64`
- `query_page_size`

`pymilvus 2.4.15` 在 Python 3.12 中仍需 `pkg_resources`，因此锁定
`setuptools>=70,<81`。

这些默认值只用于适配器运行；生产和测试环境的地址、账号、密码必须通过
部署配置或 `.env` 注入。

## 5. 单元测试

不需要 Milvus 服务：

```powershell
uv run --locked pytest -q `
  tests/test_retrieval_milvus_contract.py `
  tests/test_retrieval_milvus_pymilvus_adapter.py
```

覆盖：

- `pymilvus` 真实 Schema/IndexParams 构建
- collection 字段和 HNSW 参数
- upsert/fetch 与版本类型恢复
- alias 创建、切换、回滚和删除保护
- MilvusVectorIndex build/search/validate/delete

## 6. 真实容器集成测试

集成测试：

`tests/integration/test_retrieval_milvus.py`

真实测试优先直接连接已部署的外部 Milvus，不需要本机 Docker。配置写入
`python-service/.env`，文件已被 Git 忽略：

```dotenv
MILVUS_URI=<milvus-uri>
MILVUS_USER=<milvus-user>
MILVUS_PASSWORD=<milvus-password>
MILVUS_DATABASE=<milvus-database>
```

也可使用 `TEST_MILVUS_URI / TEST_MILVUS_USER / TEST_MILVUS_PASSWORD /
TEST_MILVUS_DATABASE` 覆盖，优先级更高。测试代码使用 `dotenv_values`
只读取配置，不把密码输出或写入仓库。

运行：

```powershell
uv run --locked pytest -q tests/integration/test_retrieval_milvus.py
```

如没有现成 Milvus 服务，可选用本机测试容器。提供三个镜像环境变量后启动：

```powershell
$env:MILVUS_IMAGE = "<approved-milvus-image>"
$env:MILVUS_ETCD_IMAGE = "<approved-etcd-image>"
$env:MILVUS_MINIO_IMAGE = "<approved-minio-image>"
docker compose -f tests/integration/compose.milvus.yaml up -d --wait
```

运行真实集成测试：

```powershell
$env:MILVUS_URI = "http://127.0.0.1:19530"
$env:MILVUS_USER = ""
$env:MILVUS_PASSWORD = ""
$env:MILVUS_DATABASE = "default"
uv run --locked pytest -q tests/integration/test_retrieval_milvus.py
```

停止测试容器：

```powershell
docker compose -f tests/integration/compose.milvus.yaml down -v
```

未设置 Milvus URI 时，集成测试明确跳过，不会伪装成通过。

## 7. 容器测试验收内容

- staging 写入过程中 alias 保持指向旧 collection。
- promote 后 alias 切换到新 collection。
- rollback 后 alias 恢复旧 collection。
- staging 可单独删除，active collection 受保护。
- `MilvusVectorIndex` 能完成 build、validate、按课程 search 和 delete。
- 查询返回的 `DocumentChunk`、资源版本和 courseId 保持一致。
- 测试使用随机 collection/alias 名称，结束后在 `finally` 中清理。

2026-12-19 已连接外部 Milvus 2.4.15 完成真实验证：

| 验证 | 结果 |
|---|---|
| 真实连接与 API 兼容 | `2 passed`，18.57 秒 |
| 全量回归（包含真实 Milvus） | `633 passed, 8 skipped` |

## 8. 生产联调前仍需提供

- 经确认的 Milvus 版本和部署模式
- 服务 URI、Token、数据库名
- collection 前缀
- 索引类型及参数
- 超时和资源规格

这些值通过环境变量、部署配置或密钥管理注入，不写入公共契约或仓库。
