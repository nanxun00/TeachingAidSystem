# TeachingAidSystem 项目指令

教学辅助系统面向高校教学、考试与学情反馈。目标调用链为 Web → Java → Python。Java 管理正式业务数据和授权，Python 提供 AI 与算法能力。当前仓库可运行 Python 3.12、FastAPI、Pydantic 和 Uvicorn，使用 uv 锁定依赖。Java 和前端目录目前是占位，具体技术建议见[系统架构](docs/architecture/system.md)。

| 目录 | 团队职责 |
| --- | --- |
| [frontend/](frontend/) | 前端界面与交互 |
| [java-backend/](java-backend/) | 身份权限、课程、题库、考试、正式成绩和业务状态 |
| [python-service/](python-service/) | AI 与算法服务，按[局部指令](python-service/AGENTS.md)开发 |
| [docs/](docs/README.md) | 需求映射、架构、契约、开发、分工、决策和归档 |

## 开工与范围

1. 检查分支、HEAD、工作区和暂存区，保留用户已有修改；按[文档索引](docs/README.md)定位[团队职责](docs/team/responsibilities.md)、[原始需求与映射](docs/requirements/python-scope.md)及本任务的设计、契约和任务卡。
2. 修改前阅读目标路径上根目录至目标所在目录的局部 `AGENTS.md`。从根目录启动 Codex 时也要显式打开目标服务指令。普通设计、任务和归档文件按链接查阅。
3. 限于授权目录和任务。跨团队改动需明确任务授权，未经授权不初始化其他团队工程。需求、已确认架构、代码实现和候选方案分别核对；缺少正式来源或出现冲突时记为待确认。

## 工程与验证

- 保持变更聚焦。引入依赖需解释业务问题、现有方案限制、简单替代、维护成本和收益。功能改动执行相关测试，服务基础设施改动实际启动并检查接口和 OpenAPI。
- 按实际结果记录验证，交付时同步受影响的契约、架构、路线图和开发日志。文档状态、命名和链接见[维护约定](docs/README.md#维护)。

## Git 与协作

- 只在仓库根维护 Git。提交、推送或合并需获用户授权。提交前检查完整暂存清单与 diff，消息格式为 `type(scope): description`。
- 首次初始化 main 的远程推送须明确确认。之后从个人分支通过 PR 合入 main。禁止强制推送、覆盖他人提交、删除远程分支或擅自改权限。远端状态未知时记录未知。
- 真实凭据、真实环境配置、虚拟环境和私人资料不进入提交或共享文档。个人资料放在 Git 忽略的 `.codex-local/`，授权需要时显式读取。
