# Python 服务开发规范

同时遵循根目录 AGENTS.md。

- 使用 Python 3.12、uv 和提交的 uv.lock；在本目录执行 uv sync --locked。
- 使用 FastAPI、Pydantic v2、pydantic-settings；函数和公开数据结构使用类型注解，遵循 PEP 8。
- 系统路由放 app/api/，配置与日志放 app/core/，公共响应放 app/schemas/。首个业务用例落地时按领域建立 app/modules/<领域>/，实际外部调用放 app/integrations/。职责和验收样例见 [模块设计](docs/MODULE_PLAN.md)。
- 使用应用工厂和可注入配置以隔离测试；不在导入时调用模型、数据库或 Java 服务。
- 配置来自环境变量或本地 .env，示例仅写占位值；禁止输出敏感配置、请求正文或异常中的用户输入。
- JSON API 使用统一响应模型并保留正确 HTTP 状态码。运行时错误与 OpenAPI 声明使用同一模型。接口改动需同步 [API 设计](docs/API_DESIGN.md)，标明已实现、已确定待开发或候选方案。
- 用 pytest 与 httpx 验证正常、校验失败、HTTP 错误及未处理异常；异常响应不得暴露内部错误细节。
- 修改完成运行 uv run pytest；更改启动入口时实际运行 Uvicorn 并验证 /health、/api/v1/info、/openapi.json 和 /docs。
- 不提前安装 LLM、RAG、Agent、数据库或任务队列依赖。客观题使用确定性规则判分，主观题 AI 建议须保留人工审核边界。

## AI 业务任务与交接

- 开工时核对分支、HEAD、工作区、本次任务卡、[需求](docs/requirements.md)、[架构](docs/ARCHITECTURE.md)、[五路契约草案](docs/api-contracts.md)、[ADR](docs/decisions/ADR-001.md) 与[进度](docs/progress.md)。按任务范围修改；提交、推送或合并须有用户授权。
- 以 Java 调用方与双方确认的报文确定外部字段。核对 camelCase、缺省与 null、HTTP 状态和超时降级，再做序列化测试。请求追踪沿用 X-Request-ID。
- 对输入候选 ID、图谱节点及组卷硬约束作确定性校验。模型只能使用授权快照，正式成绩由业务流程确定。测试使用合成资料和显式注入的替身；真实模型调用需配置超时、有限重试及输出校验。
- 在 progress.md 记录基线、需求、文件范围、实测命令与结果、接口影响、阻塞和下一任务；测试证据与覆盖边界记入 evaluation.md。保留历史回执。

## 四人并行开发

历史任务书中的 `python-backend/` 对应本仓库 `python-service/`。助手跟随当前成员的授权，仅修改其领域模块、相关测试与任务文档。A/B/C/D 目录归属和示例见 [Python README](README.md)。跨模块只调用公开 Service/Contract，公共 Schema、认证、网关、CI 与依赖变更由负责人审核。模型与 Java 调用复用现有装配入口，测试显式注入替身。提交前从本目录运行 `uv run --locked pytest -q`。
