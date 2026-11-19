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
