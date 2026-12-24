# 课程知识图谱模块（B）

面向教学辅助系统的知识图谱与 GraphRAG 能力：把 A 提供的标准 `DocumentChunk`
转成**有来源、有关系、有置信度、可查询、可人工校准**的课程知识图谱，为 C 的
知识点匹配、D 的先修路径与薄弱点归因、后续 GraphRAG/Agent 提供知识底座。

代码位置：`python-service/app/modules/knowledge_graph/`（任务书里的
`python-backend/` 对应本仓库的 `python-service/`）。

## 对外入口

```python
from app.modules.knowledge_graph.service import KnowledgeGraphService

service = KnowledgeGraphService()          # 默认内存图存储，适合离线与测试
result = service.build_graph(chunks)       # 抽取 → 对齐 → 写入 → 推进版本
service.list_pending(course_id)            # 待确认队列
service.query_subgraph(course_id, [pid])   # 子图（默认不含待确认数据）
service.find_path(pid_a, pid_b)            # 两点间最短关系路径
service.prerequisites(pid)                 # 先修路径（D 用）
service.match_knowledge_points(course_id, "二叉搜索树的查找")   # C 用
service.find_evidence(course_id, question) # GraphRAG 证据
service.export_graph(course_id)            # 前端渲染数据
```

## 接口与契约

- [INTERFACES.md](INTERFACES.md)：**跨模块接口清单**（Service 入参/返回、字段语义、ID 与版本规则、异常与权限、A/B/C/D/Java/Agent 连接关系、JSON 样例），2026-12-16 接口对齐轮的主文档。
- [CONTRACTS.md](CONTRACTS.md)：契约草案与历史待确认项。
- [DESIGN.md](DESIGN.md) / [EVALUATION.md](EVALUATION.md) / [INTEGRATION.md](INTEGRATION.md)：设计取舍、实测指标、联调说明。
- 样例：`python-service/docs/fixtures/knowledge-graph.json`（由 `tests/knowledge_graph/interface_fixture.py` 调用真实 Service 生成）。
- 契约测试：`tests/contract/test_knowledge_graph_contracts.py`（B 自身输出）与 `tests/contract/test_knowledge_graph_interfaces.py`（跨模块映射）。

## 能力与代码位置

| 能力 | 入口 | 实现 |
| --- | --- | --- |
| 知识点/关系抽取 | `extract_candidates`、`build_graph` | `extraction/points.py`、`extraction/relations.py`、`extraction/pipeline.py` |
| 模型抽取（可选） | `KnowledgeGraphService(model=...)` | `extraction/llm.py` |
| 实体对齐与去重 | `align_candidates` | `alignment/similarity.py`、`alignment/resolver.py` |
| 图谱构建（幂等） | `build_graph` | `workflows/build.py` |
| 待确认与教师校准 | `list_pending`、`apply_correction` | `workflows/corrections.py` |
| 图谱查询与导出 | `query_subgraph`、`find_path`、`prerequisites`、`list_knowledge_points`、`export_graph` | `query/graph_query.py` |
| GraphRAG 证据 | `find_evidence` | `retrieval/graph_rag.py` |
| 存储 | `GraphStore` 端口 | `storage/memory.py`（默认）、`storage/neo4j.py` |
| 契约 | 模块 DTO | `schemas.py` |

## 运行与测试

仓库规定用 `uv` + `uv.lock` + Python 3.12：

```bash
cd python-service
uv sync --locked
uv run --locked pytest -q
```

本轮开发环境没有 `uv`、也无法安装 Python 3.12（详见
[EVALUATION](EVALUATION.md#运行环境)），因此实测用的是 Python 3.14 + 同版本
约束的 `fastapi/pydantic/pytest`，通过 `PYTHONPATH` 注入。这是环境偏差，不是
交付标准；CI 仍应按 `uv.lock` 执行。

新增测试：

```bash
uv run --locked pytest tests/knowledge_graph tests/contract/test_knowledge_graph_contracts.py -q
```

## Mock DocumentChunk 与标注评测集

| 文件 | 用途 |
| --- | --- |
| `tests/fixtures/knowledge_graph/mock_chunks.json` | 开发集语料：4 章 12 块合成《数据结构》文本 |
| `tests/fixtures/knowledge_graph/gold_labels.json` | 开发集标注：39 个概念、36 条关系 |
| `tests/fixtures/knowledge_graph/holdout_chunks.json` | 留出集语料：3 章 8 块合成《计算机网络》文本 |
| `tests/fixtures/knowledge_graph/holdout_gold.json` | 留出集标注 |

`tests/knowledge_graph/conftest.py` 里的 `assemble_chunks` 会把 JSON 装配成符合
A 契约的 `DocumentChunk`，不读取任何真实课程资料。

## 验证状态（实事求是）

| 项目 | 状态 |
| --- | --- |
| 图谱模块测试 | `tests/knowledge_graph` + 两个图谱契约测试文件共 **214 项通过**（2026-12-16 接口对齐轮实测；本次新增 27 项跨模块契约测试） |
| 全仓测试 | 以 CI 的 `uv.lock` 环境为准；本次本地环境缺少 A 模块的新依赖，未跑全仓 |
| 内存图存储 | 实现并通过测试，作为默认存储 |
| Neo4j 适配器 | 实现 Cypher 与参数映射，**未连接真实实例验证**；`neo4j` 驱动未加入 `pyproject.toml`（需负责人审批） |
| 真实 LLM 抽取 | 未接入真实模型；`ModelBackedExtractor` 只通过替身验证校验与来源注入 |
| 前端/Java 联调 | 未执行；接口清单见 [INTERFACES](INTERFACES.md)，联调说明见 [INTEGRATION](INTEGRATION.md) |
| Git 流程 | 已通过 PR #4 合入 `main`（2026-12-06）；本次接口对齐在 `docs/python-knowledge-graph-interfaces` 分支提交 |

## 与 V1.1 技术栈方案的差异

| 方案要求（团队开发分工与技术栈方案 V1.1） | 本轮实现 | 说明 |
| --- | --- | --- |
| Neo4j + Python Driver + Cypher 存储图结构 | `storage/neo4j.py` 已实现 Cypher 适配器；`neo4j` 驱动**未**加入依赖 | 没有可联调的实例，新增依赖需负责人审批；接入只需补依赖与连接参数 |
| Pydantic + LLM 结构化抽取（先 Schema，再对齐/去重/置信度/人工校准） | Pydantic 契约 + 规则抽取 + 可选 `ModelBackedExtractor` | 无真实模型与配额，模型路径只用替身验证 |
| LangGraph + GraphRAG 编排抽取流程 | 确定性工作流（`workflows/build.py`）编排抽取与 GraphRAG 检索 | LangGraph/Agent Runtime 属平台层（技术负责人负责）；B 的构建是同步流程，先用函数编排，接口保持可替换 |
| 未确认关系与已发布图谱分开管理 | 用 `status` + 查询可见性实现 | 默认查询只放行 `CONFIRMED` |
| 知识点 ID 需与 Java 确认后冻结 | 规则已实现并标注为内部草案 | 见 [CONTRACTS](CONTRACTS.md) 待确认项 |

## 已知限制

1. 规则抽取的置信度是句式权重与章节/频次校正的结果，不是统计概率；更换教材
   句式后召回会明显下降（留出集实测见 [EVALUATION](EVALUATION.md)）。
2. 实体对齐只自动合并“同名/别名命中”和“高度相似且定义、章节相互印证”的候选，
   其余写入待人工判断清单，不做自动合并。
3. 种子定位与知识点匹配是对课程内全部节点线性打分，500 点约 10 ms；万级节点
   需要加倒排/前缀索引（见 [DESIGN](DESIGN.md#性能与规模)）。
4. 内存存储只在单进程内有效，重启丢失；多进程与持久化依赖 Neo4j 适配器接入。
