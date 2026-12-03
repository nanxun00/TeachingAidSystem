# TeachingAidSystem 教学辅助系统

本项目面向高校教师、学生、教研审核员和管理员，覆盖教学内容、知识图谱、题库、组卷、在线考试、阅卷成绩和学情分析。系统设计由前端提供交互、Java 管理教学业务与身份权限、Python 提供 AI 和算法服务。

| 目录 | 当前用途 |
| --- | --- |
| [frontend/](frontend/) | Web 前端占位 |
| [java-backend/](java-backend/) | Java 业务后端占位 |
| [python-service/](python-service/) | 可运行的 FastAPI 服务、测试和接入示例 |
| [docs/](docs/README.md) | 项目文档与各角色的阅读路径 |

当前可运行的技术栈是 Python 3.12、FastAPI、Uvicorn、Pydantic、uv 与 pytest。服务提供存活检查和服务信息，支持请求追踪、五路离线 DTO 校验、组卷候选快照和可注入的模型与 Java 资源读取替身。真实业务 HTTP、Java 鉴权和模型接入待联调。系统调用方向、代码目录和各功能的实现位置见[系统整体架构与目录导览](docs/architecture/system.md)。

## 快速开始

准备 uv，从仓库根目录运行：

```bash
cd python-service
uv sync --locked
uv run --locked pytest -q
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

用浏览器打开 <http://127.0.0.1:8000/docs>，或访问 `/health`、`/api/v1/info` 和 `/openapi.json`。配置、日志与示例见 [Python 服务启动指南](python-service/README.md)。

## 开始协作

先读[项目指令](AGENTS.md)，再由[文档索引](docs/README.md)找到[团队分工](docs/team/responsibilities.md)、[架构](docs/architecture/system.md)和目标模块的契约与设计。开发 Python 服务前阅读 [Python 局部指令](python-service/AGENTS.md)。
