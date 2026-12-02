# TeachingAidSystem 教学辅助系统

教学辅助系统面向高校教师、学生、教研审核员和管理员，逐步覆盖教学资源接入、知识图谱、题库、组卷、考试、阅卷与学情分析。首次参与项目的开发者可从本页了解团队分工、仓库现状，并启动当前可运行的 Python 服务。

## 架构与分工

Web 前端调用 Java 业务后端；Java 负责身份权限及业务数据，Python 提供独立 AI 能力服务。服务间接口与鉴权方案尚待团队确认，当前尚未接入任何业务服务或模型。

```text
frontend/         前端团队（当前仅目录占位）
java-backend/     Java 团队（当前仅目录占位）
python-service/   Python AI 服务
other/docs/       团队共享文档
AGENTS.md         团队开发规范
```

## 当前状态与启动

Day 1 服务骨架：配置、日志、统一 JSON 响应和异常处理、健康检查、服务信息及自动化测试。需求摘要、五路拟对接接口与当前实现的差异见 [TASK-000 核查回执](python-service/docs/progress.md)。

需要 uv 与 Python 3.12，在仓库根目录执行：

```bash
cd python-service
uv sync --locked
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

访问 `/health`、`/api/v1/info`、`/docs`，运行 `uv run pytest` 验证。配置与响应示例见 [Python README](python-service/README.md)。

Java 与 Python 联调可查阅 [API 契约与双向调用草案](python-service/docs/API_DESIGN.md)。已实现接口与候选报文在文档中分别标注。

## 协作约定

各团队维护自己的服务目录。使用个人分支与 PR，提交 uv.lock，不提交 .env、凭据、缓存、虚拟环境或个人上下文。首次初始化 main 推送需明确确认。开发前阅读 [AGENTS.md](AGENTS.md)，架构和进度见 [共享文档](other/docs/PROJECT_CONTEXT.md)。
