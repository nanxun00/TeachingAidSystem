# 教学辅助系统 · 系统整体架构与目录导览

> 面向新成员、跨团队协作者及 Codex。Vue 构建入口更新于 2026-12-15。

## 1. 从哪里开始

TeachingAidSystem 面向高校教师、学生、教研审核员和管理员，目标是串联课程内容、知识图谱、题库、组卷、在线考试、阅卷成绩和学情反馈。第一次运行项目可直接进入 Python 服务。要找某项业务的实现或设计，跳到[功能与代码位置](#6-功能与代码位置)。产品范围和验收指标见[需求原件与映射](../requirements/python-scope.md)。

## 2. 系统整体架构

下图表示团队约定的目标调用方向。当前工作区包含可独立运行的 Python 服务及 Java Maven 多模块工程，前端为 [Vue 3 + Vite 工程](../development/vue-ci.md)。跨服务凭据、实际 URL、超时降级、网关路由与 SSE 转发方式仍待联调确认。[Java 构建与持续集成](../development/java-ci.md) · [Java 本地容器化](../development/java-docker.md)

```mermaid
flowchart LR
    User["教师、学生、审核员、管理员"] --> Web["Web 前端"]
    Web --> Java["Java 业务后端"]
    Java -->|"授权范围内的请求与数据快照"| Python["Python AI 与算法服务"]
    Python -->|"候选结果、建议与证据"| Java
    Java --> Business[("正式教学业务数据")]
```

以组卷为例，目标流程由 Java 提供授权范围内的候选题，Python 在候选范围内计算，Java 负责试卷审核与发布。目前可直接验证的是 Python 侧的报文模型、候选题快照和输出 ID 校验。教师正式组卷与学生练习组卷的接口范围仍需双方确认。[五路契约](../contracts/java-python-five-operations.md) · [集成提案](../decisions/java-python-integration-proposal.md)

Python 侧已评审的存储方向包括 PostgreSQL、Milvus、Neo4j 和 MinIO，可靠任务方向为 Taskiq 与 RabbitMQ。当前已有任务和事件的数据类型，持久化、独立 Worker 和 SSE 传输属于后续实施范围。[平台决策](../decisions/python-platform-baseline.md) · [交付路线图](python-delivery-roadmap.md)

## 3. 仓库根目录

```text
TeachingAidSystem/
├── README.md                 项目介绍、快速启动命令
├── AGENTS.md                 仓库级开发与协作规则
├── docs/                     跨团队文档、契约与任务回执
├── frontend/                 Vue 3、TypeScript、Vite 与 pnpm
├── java-backend/             Java Maven 多模块工程，入口为 pom.xml
├── python-service/           可运行的 Python AI 服务
├── .github/workflows/        按服务维护的 CI 及 Python 发布部署工作流
└── .gitignore                本地配置、环境及私人资料的忽略规则
```

前端负责教学页面、考试作答、图谱交互与结果展示。Java 负责身份权限、课程资源、正式题库与试卷、考试、客观题规则判分及正式成绩。Java 打包模块与本地构建命令见开发指南。[团队职责与目录](../team/responsibilities.md) · [Java 构建与持续集成](../development/java-ci.md)

## 4. docs/ 文档目录

| 要找什么 | 从哪里读 |
| --- | --- |
| 系统边界、模块如何协作、各阶段做什么 | `architecture/` 下的[运行现状](python-runtime.md)与[模块设计](python-module-design.md) |
| 可调用 HTTP、离线报文、内部 Service 或待评审接口 | `contracts/` 下的[系统 HTTP 契约](../contracts/python-system-http.md)和[其他契约入口](../README.md#contracts) |
| 需求编号、原件与验收指标 | `requirements/` 下的[需求映射](../requirements/python-scope.md) |
| 谁负责、某项任务交付了什么 | `team/` 下的[团队分工](../team/responsibilities.md)与[任务回执](../team/tasks/) |
| 开发规则、测试覆盖和交付记录 | `development/` 下的[开发规范](../development/python-standards.md)与[评测账本](../development/python-evaluation.md) |
| 方案是否已经确认、哪些事项待双方决定 | `decisions/` 下的[架构基线](../decisions/python-platform-baseline.md)与[集成提案](../decisions/java-python-integration-proposal.md) |
| 旧方案当时的背景和取舍 | [archive/](../archive/) 中保留的历史快照和分工草案 |

## 5. Python 服务目录

Python 3.12 应用由 FastAPI 和 Uvicorn 提供 HTTP 服务，Pydantic 校验报文和配置，uv 锁定依赖，pytest 与 httpx 验证接口行为。下面列出开发时最常用的位置。

```text
python-service/
├── README.md、AGENTS.md         本地启动指南与服务开发规则
├── pyproject.toml、uv.lock      项目配置与锁定依赖
├── app/
│   ├── main.py                 应用工厂、异常处理与路由注册
│   ├── api/                    系统路由、平台响应与依赖注入
│   ├── core/                   配置、日志、请求追踪、异常与授权检查
│   ├── contracts/              公共身份、资源、分页、任务和事件类型
│   ├── schemas/                系统响应与 Java 五路请求/响应模型
│   ├── platform/               文本生成与向量模型网关
│   ├── integrations/           Java 资源元数据读取协议
│   └── modules/
│       └── paper_generation/   候选题库快照与确定性校验
├── examples/                   可注入依赖的 Service 接入示例
├── tests/                      服务测试、契约测试及离线替身
└── docs/                       需求与分工原件、评审稿及测试用报文样本
```

追踪一次真实请求时，可从 `app/main.py` 的 `create_app()` 找到注册的路由，再到 `app/api/routes.py` 查看 `GET /health` 和 `GET /api/v1/info`。联调时用 `X-Request-ID` 对应响应与日志。五路业务请求目前可离线校验，HTTP 路由待接入。模型网关和 Java 读取协议可在测试中注入替身，真实 Provider、Java HTTP 与生产鉴权待接入。[应用入口](../../python-service/app/main.py) · [系统路由](../../python-service/app/api/routes.py) · [接入示例](../../python-service/examples/service_integration.py)

## 6. 功能与代码位置

| 想找的功能 | 代码或设计入口 | 当前能做什么 |
| --- | --- | --- |
| 学情分析、组卷、题目解析、资料解析、图谱摘要五路报文 | [报文模型](../../python-service/app/schemas/ai_contracts.py) · [合成样例](../../python-service/docs/fixtures/contracts.json) | 本地解析请求并序列化响应，核对字段和引用范围 |
| 组卷候选题校验 | [候选快照实现](../../python-service/app/modules/paper_generation/candidate_validation.py) · [测试](../../python-service/tests/test_candidate_validation.py) | 定位空 ID、重复题、内容冲突，校验输出是否来自原快照。完整求解器待实现 |
| 模型调用、读取授权资源 | [模型网关](../../python-service/app/platform/model_gateway.py) · [Java 读取协议](../../python-service/app/integrations/java_client.py) | 用合成输入和替身验证调用、超时和错误映射 |
| 资源解析、检索与图谱 | [模块设计](python-module-design.md) · [目录分工](../team/responsibilities.md#python-成员与目录) | A 负责文档与检索，B 负责图谱。公共资源与出处类型已可用，业务 Service 待实现 |
| 智能出题、主观题评分建议、学情诊断 | [Service 设计](../contracts/python-services.md) · [团队分工](../team/responsibilities.md) | C 负责题库与评阅，D 负责学情与组卷。相应业务 Service 待实现 |
| 正式题库、考试、审核发布与成绩展示 | [Java 与前端职责](../team/responsibilities.md#服务分工) | 业务状态和正式结果归 Java，交互与展示归前端，完整功能待按业务验收 |

## 7. 阅读顺序与后续更新

新成员先从[根 README](../../README.md)启动服务，阅读[根 AGENTS.md](../../AGENTS.md)和[团队分工](../team/responsibilities.md)确认任务范围，再按功能表打开代码或契约。进入 Python 开发时查阅[服务局部指令](../../python-service/AGENTS.md)与[启动及接入指南](../../python-service/README.md)。

新增模块时，在同一次变更里把实际目录加入目录树，并在功能表补上入口、可验证的行为和对应测试。只有设计的能力先链接设计文档，接通 HTTP、存储或外部服务后再更新状态。跨团队调用方向发生变化时，同步更新架构图和双方确认的契约。
