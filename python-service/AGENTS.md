# Python 服务局部指令

适用于 `python-service/` 及其子目录，补充[项目根指令](../AGENTS.md)。

## 按任务查阅

- 先用[成员与目录矩阵](../docs/team/responsibilities.md#python-成员与目录)确认模块范围和公共区域审核责任。跨模块只使用公开 Service/Contract。
- 平台与模块改动参阅[工程架构](../docs/architecture/python-platform.md)、[开发规范](../docs/development/python-standards.md)和[模块验收设计](../docs/architecture/python-module-design.md)中相关章节。
- HTTP、数据或接入改动从[契约索引](../docs/README.md#contracts)找对应文档。Java 外部字段以双方确认的报文为准，核对 camelCase、缺省与 null、状态码、追踪 ID 和超时降级，再做序列化测试。

## 服务实现与验证

- 在本目录用 Python 3.12、uv 与现有 uv.lock，执行 `uv sync --locked`。函数和公开数据结构使用类型注解并遵循 PEP 8。配置来自环境变量或本地 `.env`，示例使用占位值。日志禁止记录敏感配置、请求正文和异常中的用户输入。
- 系统路由在 `app/api/`，配置和日志在 `app/core/`，公共数据契约在 `app/contracts/`，系统响应及五路 DTO 在 `app/schemas/`，领域实现在 `app/modules/<领域>/`，外部调用放在 `app/integrations/`。用应用工厂和显式注入隔离测试，导入模块时禁止调用外部服务。
- HTTP API 应保留正确状态码，运行时公开错误与 OpenAPI 声明一致。按系统 HTTP、平台操作和 Java 五路各自的契约处理响应。请求追踪沿用 `X-Request-ID`。
- 模型仅使用授权快照。候选 ID、图谱节点和组卷硬约束需要确定性校验。客观题使用规则判分，主观题 AI 建议保留教师审核，正式成绩由业务流程确定。模型调用需有超时、有限重试与输出校验，测试注入合成数据和替身。新增模型、存储或任务依赖按实际用例引入。
- 服务改动及提交前从本目录运行 `uv run --locked pytest -q`。HTTP 测试覆盖成功、校验失败、HTTP 错误和未处理异常。启动入口或基础设施改动实际运行 Uvicorn，检查 `/health`、`/api/v1/info`、`/openapi.json` 和 `/docs`。参阅[启动与接入指南](README.md)。

业务交付在[进度](../docs/development/python-progress.md)记录需求、基线、文件范围、验证、接口影响和阻塞，在[评测账本](../docs/development/python-evaluation.md)记录命令、结果和覆盖边界，保留历史回执。
