# Python 服务分工任务卡（草案）

> 状态：已归档 ｜ 归档日期：2026-12-02 ｜ 对象：追溯早期分工提案的维护者

本页保留历史任务草案。现行职责见[团队分工](../team/responsibilities.md)，Python 侧技术方向见 [PLATFORM-001](../decisions/python-platform-baseline.md)。当前目录归属、公共类型、技术选型和成员离线起点见 [成员接入](../../python-service/README.md#成员接入) 与[冻结基线](../decisions/python-platform-baseline.md)。

以下为原草案。发给 A / B / C / D 各一张。标「待定」的字段由负责人在群评审后补齐再冻结，成员先按卡开工，不等契约细节。

## 负责人开工前必须冻结的契约

| 项 | 当前建议 | 状态 |
| --- | --- | --- |
| C-01 异步机制 | asyncio + SSE，长任务可靠重试才引入 Celery/Redis | 待评审 |
| C-02 接口前缀 | 统一 `/ai/`，如 `POST /api/v1/ai/retrieval/search` | 待评审 |
| C-03 知识点 ID 归属 | Python 生成，Java 只存，不重复创建 | 待评审 |
| C-04 基础组卷归属 | Java 先做基础组卷，Python 做复杂约束优化 | 待评审 |
| C-05 图数据库 | 初期 MySQL，复杂查询需要时再引入 Neo4j | 待评审 |
| 统一响应与错误码 | `code/message/data` + 错误码表，错误不回显输入 | 负责人定 |
| 请求头与身份传递 | 统一 `request_id/task_id/trace_id`，Java 传用户/角色/课程 ID | 负责人定 |
| 跨模块 DTO | `DocumentChunk` / `RetrievalHit` / `KnowledgePoint` / `Question` / `ScoreResult` | 负责人定 |

## 成员 A — 文档处理与带出处检索

- **需求**：FR-KG-01、FR-QB-02 语义检索部分
- **交付**：PDF/Word/PPT/TXT 解析与切块接口；检索接口 `POST /api/v1/ai/retrieval/search`（路径待 C-02 定），返回 `RetrievalHit[]`，每条含页码与原文片段
- **依赖**：负责人给统一模型适配层和 `DocumentChunk` / `RetrievalHit` 定义；用户提供带页码讲义与 10 个预标问题
- **完成标准**：10 个问题 top-5 命中 ≥ 8，返回结果页码可点回原文
- **不用管**：Milvus 调优、Rerank 选型、OCR 细节、Java 接入

## 成员 B — 知识图谱

- **需求**：FR-KG-02、FR-KG-03
- **交付**：知识点与关系抽取接口（候选 + 置信度）；图谱查询与导出接口，返回 `KnowledgePoint[]`
- **依赖**：成员 A 的解析切块结果；C-03 决定 ID 归属后才能写正式 ID；C-05 决定存储
- **完成标准**：一份讲义抽取 20 个知识点，人工核对后可导出 JSON，关系可追溯来源
- **不用管**：前端可视化、教师审核流（Java）、Neo4j 部署

## 成员 C — 智能题库与阅卷

- **需求**：FR-QB-04、FR-GD-02
- **交付**：语义查重接口，返回相似度与依据；主观题评分建议接口，返回 `ScoreResult`（建议分 + 评分点达成 + 依据）
- **依赖**：统一模型适配层；`Question` / `ScoreResult` DTO 定义；Java 提供题目与答卷数据
- **完成标准**：10 道主观题建议分与教师评分对比，输出可解释依据，不碰客观题判分
- **不用管**：题库 CRUD、阈值配置与审核流（Java）、客观题判分（红线）

## 成员 D — 组卷与学情

- **需求**：FR-LA-02、FR-LA-03；FR-PG-02 待 C-04 定
- **交付**：掌握度与薄弱点诊断算法；学习路径与推荐生成接口。数据一致部分用规则引擎，LLM 只生成文案
- **依赖**：Java 提供作答记录（Python 不维护第二份）；C-04 定后才动组卷
- **完成标准**：10 个学生样本输出薄弱点，结果可解释，同输入同输出
- **不用管**：作答采集、试卷发布、推送（Java）；先别碰 Celery

## 负责人（你）

- **交付**：冻结上面 8 项契约；统一模型适配层；Java 客户端；集成联调
- **顺序**：先契约 → 再适配层 → 再联调，不写业务模块
- **不建议**：现在碰 LangGraph、GraphRAG、Celery、Milvus 调优；这些路线图已明确推迟

## 说明

需求编号与责任边界见 [需求映射](../requirements/python-scope.md)。本卡只分配任务与验收标准，不代表任何能力已实现。
