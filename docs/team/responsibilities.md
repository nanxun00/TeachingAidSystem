# 团队职责与开发边界

> 状态：团队分工参考与现行仓库目录映射 ｜ 更新：2026-12-02 ｜ 对象：全体开发者、维护者和 Codex

本页用于开始任务时确认服务、模块和需协同审核的公共区域。

## 来源与适用范围

团队职责以[团队开发分工与技术栈 V1.1 版（2026-11-26）](../../python-service/docs/教学辅助系统团队开发分工与技术栈方案_V1.1.pdf)为当前可核对的来源。目录以 [Python 工程基线](../architecture/python-platform.md)和当前服务布局为准。PDF 中的技术建议需与后续已确认架构对照，实际实现见[运行现状](../architecture/python-runtime.md)。

按团队说明，《教学辅助系统_个人技术负责人开发任务书_V2.0.md》是个人职责的最新参考。当前工作区及本地 Git 引用中未找到该文件，技术负责人条目只记录可核实的团队公共职责。历史草案见[归档](../archive/python-team-task-draft.md)。

## 服务分工

| 团队 | 目录 | 职责 |
| --- | --- | --- |
| 前端 | [frontend/](../../frontend/) | 教师、学生、管理员等工作界面、交互、图谱与进度展示 |
| Java | [java-backend/](../../java-backend/) | 身份权限、课程资源、正式题库与试卷、考试作答、客观题规则判分、审核发布及正式成绩和档案 |
| Python | [python-service/](../../python-service/) | 内容处理、检索和图谱、题库与评阅辅助、组卷算法和学情分析、AI 公共平台 |

## Python 成员与目录

目录以 `python-service/` 为基准。V1.1 中 A 的 `document/`、`retrieval/` 在现行架构合到 `knowledge_engine/` 下，D 的 `learning/` 对应 `learning_analytics/`，成员职责保持原分工。旧资料中的 `python-backend/` 对应 `python-service/`。

| 成员 | 所属目录（在 app/modules/ 下） | 职责与独立开发起点 |
| --- | --- | --- |
| A | `knowledge_engine/document/`、`knowledge_engine/retrieval/` | 文档解析、分块、检索和引用。用合成 ResourceRef 保留 ResourceVersion 与 SourceLocator，向量测试可注入预设向量 |
| B | `knowledge_graph/` | 知识点与关系抽取、对齐、图查询、图谱证据及版本维护。用合成 DocumentChunk 验证抽取；正式 ID 待双方确认 |
| C | `question_ai/`、`grading_ai/` | 题目生成、知识点匹配、查重与质评，主观题评分建议、Rubric、评语和一致性检查。用合成题目、量表和模型文本验证草稿，正式成绩归 Java |
| D | `paper_generation/`、`learning_analytics/` | 组卷约束建模、候选筛选、求解和诊断；掌握度、薄弱点、先修归因及推荐。复用候选快照与五路合成样本，正式组卷发布和档案写入归 Java |
| 技术负责人 | 公共区域及跨模块编排 | 公共工程、数据和接口契约、Java 与模型接入、Agent Runtime、Tools、Skills、LangGraph、联调、审查和发布协作 |

### 公共区域与审核

-   `app/core/`
-   `app/contracts/`
-   `app/api/` 公共路由装配、Middleware、依赖
-   `app/integrations/` 公共客户端和连接生命周期
-   `app/platform/` Agent Runtime、Model Gateway、Task
    Runtime、Memory、Tool Registry、Skill Loader
-   `app/persistence/` 公共数据库连接和迁移基础
-   `tests/contract/` 公共契约测试
-   `AGENTS.md`、`pyproject.toml`、Docker Compose、CI 配置

公共契约、认证、数据库连接、日志、模型网关、任务基础设施和 CI 的变更由技术负责人审核。涉及其他团队目录时按根指令确认授权。

各模块负责人维护其内部 Schema、Repository、Service、Workflow 与测试。跨模块调用使用公开 Service/Contract。具体规则和离线装配见[开发规范](../development/python-standards.md)与[服务接入指南](../../python-service/README.md#成员接入)。
