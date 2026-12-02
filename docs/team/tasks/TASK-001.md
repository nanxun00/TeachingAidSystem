# TASK-001 Python 环境与契约测试地基

> 历史任务与验收回执。文件名和路径按任务记录日理解，现行路径见[项目文档索引](../../README.md)。

状态为 Python 工程与五路离线契约验收完成，真实 Java 调用待联调。实际结果见[评测账本](../../development/python-evaluation.md)。以下路径以 python-service/ 为基准。现状与证据见 [TASK-000 回执](../../development/python-progress.md)。

| 顺序 | 路径与实施内容 | 验收条件 |
| --- | --- | --- |
| 1. 重现环境 | 核对 .python-version、pyproject.toml、uv.lock、根目录 .gitignore；使用现有项目 .venv 和锁文件 | Python 3.12，锁定同步成功；现有 pytest 套件通过，真实 .env、缓存和虚拟环境被忽略 |
| 2. 复核启动配置 | 对照 app/core/config.py、.env.example、README.md。保留 APP_NAME、APP_ENV、LOG_LEVEL、JAVA_SERVICE_URL；监听地址通过 Uvicorn 参数给出。若 Java 目标为 8001，先用命令行指定已确认端口。模型字段留到实际读取时添加 | 无模型凭证即可启动；系统接口返回 200，OpenAPI 路径、错误模型及 X-Request-ID 与已有契约一致 |
| 3. 核实 Java 报文 | 在 docs/api-contracts.md 按路登记 Java 版本、Controller、HTTP client 配置、脱敏成功/失败报文与降级解析；对照 docs/fixtures/contracts.json 补边界样例 | 明确字段大小写、缺失/null、空集合、日期/数值、超时/鉴权、响应外层及状态语义；缺证据的字段持续标为待确认 |
| 4. 按已确认部分建模 | 首个已确认的 HTTP DTO 放 app/schemas/ai_contracts.py；在 tests/test_ai_contracts.py 参数化读取合成样例，验证解析与序列化。测试覆盖空作答、组卷候选外/重复 ID、解析结果数组对齐、资料缺正文、摘要未知节点及确认的失败响应 | 断言落到具体输入/输出，与 Java 解析兼容；待确认部分留在评测账本。替身限测试。只有双方确认需要且能处理不可用响应，才在 app/api/ 加相应路由并由 app/main.py 注册 |
| 5. 分层验证与交接 | 复跑全量 pytest；本机探活、检查 OpenAPI；具备 Java 环境时从已授权调用方重放脱敏请求。更新 README.md、docs/API_DESIGN.md（接口有变时）、docs/evaluation.md 和 docs/progress.md | 分别记录基础测试、已确认契约覆盖数、真实 Java 请求结果或缺失条件 |

从仓库根目录进入服务，计划执行：

```bash
cd python-service
uv --version
uv sync --locked
uv run --locked python --version
uv run --locked pytest -q
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

在另一终端使用相同端口；完成后在启动终端按 Ctrl-C 停止服务。

```bash
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/api/v1/info
curl -fsS http://127.0.0.1:8000/openapi.json
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/docs
git diff --check
git status --short --branch
```

Java 材料缺失时可独立完成环境与系统回归，暂缓定稿 DTO、对外错误响应和跨服务验收。真实模型、数据存储与组卷业务算法留给后续任务。
