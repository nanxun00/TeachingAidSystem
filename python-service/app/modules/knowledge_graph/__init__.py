"""课程知识图谱模块（B）。

对外入口是 `app.modules.knowledge_graph.service.KnowledgeGraphService`：知识点与
关系的抽取、实体对齐、图谱构建与查询、教师校准与版本、GraphRAG 证据和导出。
模块只依赖 A 的 `DocumentChunk` 契约，不访问 A/C/D 的数据库或内部实现。
"""
