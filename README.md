# TeachingAidSystem 教学辅助系统

前端调用 Java 业务后端，Java 管理身份权限、课程、题库、考试和正式成绩。Python 以单个 FastAPI 服务提供 AI 能力。当前分支中 `frontend/` 与 `java-backend/` 仅有占位文件，可独立启动的工程位于 `python-service/`。

## 首次运行

准备 uv（本轮使用 0.13.1），在仓库根目录执行以下命令。uv 根据服务目录的 `.python-version` 选择 Python 3.12，并按提交的锁文件安装依赖。默认配置可直接运行。

```bash
cd python-service
uv sync --locked
uv run --locked pytest -q
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

打开 <http://127.0.0.1:8000/docs>，或在另一终端访问 `/health`、`/api/v1/info` 与 `/openapi.json`。项目的 PR 工作流执行同一套 pytest，包含独立 Uvicorn 进程的真实 HTTP 检查。

## 开始模块开发

- **运行与接入**。配置、A/B/C/D 的目录、可注入依赖、Service 示例和分组测试命令见 [Python README](python-service/README.md)。
- **现有能力**。系统提供两个 GET。五路 AI 报文可离线校验，候选题库可在本地校验。公共契约、授权入口、文本与向量模型网关及 Java 资源读取接口支持显式注入测试替身。真实 Provider、Java 鉴权与 HTTP 联调待接入。[公共规范与实现索引](python-service/docs/README_文档索引.md)
- **协作**。各团队维护各自目录，成员在个人分支开发，经 PR 合入 main。公共契约与平台改动由 Python 负责人审核。使用合成样例，真实配置与个人资料保存在 Git 忽略目录。[团队规范](AGENTS.md) · [共享路线图](other/docs/PYTHON_ROADMAP.md)
