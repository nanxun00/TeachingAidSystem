# Python AI 服务架构

> 状态：运行现状与目标设计说明 ｜ 更新：2026-12-09 ｜ 对象：Python 开发与联调人员

本文说明当前 FastAPI 请求经过哪些模块，以及后续教学能力应如何划分职责。按规划，Python 负责教学资料处理、检索、分析和生成，Java 持有用户、课程、考试与成绩的权威数据并决定读写权限。教师在页面上看到一份 AI 生成的报告时，应能区分 Java 提供的考试数据、Python 算出的指标和模型撰写的建议。

本文按下列状态区分运行能力与目标设计。正式需求摘要见 [需求基线](../requirements/python-scope.md)，跨服务接口以双方联调确认为准。

| 状态 | 含义 |
| --- | --- |
| 已实现 | 当前工作区有运行代码和验证依据，可通过服务入口或测试复核 |
| 已确定待开发 | 已明确 Python 需要承担的能力或约束。所列验收样例用于后续开发 |
| 候选方案 | 用于讨论的路径、字段、算法、基础设施或排期，尚待评审或实验 |

本页的早期领域示意用于理解数据流。当前目录归属和离线装配以[成员接入](../../python-service/README.md#成员接入)为准；已审定的平台技术方向见[公共规范索引](../decisions/python-platform-baseline.md)。

## 当前请求如何执行（已实现）

Uvicorn 加载 `app.main:app`。应用工厂可接收一个 `Settings` 对象，默认实例在启动时校验环境变量和服务目录的 `.env`。生命周期管理应用日志。两个系统路由直接返回 Pydantic 模型；Document 内部路由只有显式 `include_document_routes=True` 时才装配。

| 位置 | 目前承担的职责 |
| --- | --- |
| `app/main.py` | 组装路由、配置和异常处理，在 OpenAPI 声明统一的错误模型 |
| `app/api/routes.py` | `GET /health` 报告进程存活，`GET /api/v1/info` 返回服务名称、版本和环境 |
| `app/api/v1/document.py` | opt-in 的 Document 任务创建 202、状态查询和 SSE 事件重放 |
| `app/workers/document_tasks.py` | 消费 taskId，调用 Document Service 的幂等执行流程 |
| `app/core/` | 校验启动配置，管理 `teaching_aid` 日志。Java 地址目前仅有配置项 |
| `app/schemas/response.py` | 定义成功响应、错误响应和两个系统接口的数据类型 |
| `app/platform/model_gateway.py`、`app/integrations/java_client.py` | 文本与向量的有界调用、已授权 Java 资源读取协议，通过 FastAPI Depends 或构造参数注入 |
| `tests/` | 用隔离配置验证 HTTP、Worker、SQLite 持久化和端到端链路 |

## 本地容器运行

[Python Dockerfile](../../python-service/Dockerfile) 在构建阶段使用 uv 0.13.1 从 `uv.lock` 安装生产依赖。运行阶段使用 Python 3.12，以非 root 用户启动相同的 `app.main:app`，监听 `0.0.0.0:8000`。Docker 通过容器内的 `GET /health` 判断进程是否可用，服务配置由运行时环境变量提供。[构建与检查命令](../../python-service/README.md#docker-本地运行)

发布工作流按相同 Dockerfile 从 `main` 构建镜像，使用提交 SHA 和 `latest` 标记 GHCR 版本。[GHCR 镜像说明](../../python-service/README.md#ghcr-镜像)

## 服务器自动部署（配置已实现，生产待验收）

主仓库 `main` 通过 pytest 后构建并发布镜像。GitHub Actions Runner 从 GHCR 按完整 SHA 拉取 Linux amd64 镜像，把签名归档经 SCP 传到服务器。服务器在本地导入镜像，由 Compose 更新现有 Python 服务，继续监听 `127.0.0.1:18000`。容器进入 `healthy` 且宿主请求 `/health` 得到 HTTP 200 后记录版本，失败则恢复上一经验证的本地版本。[部署与回滚手册](../development/python-deployment.md)

## 领域与依赖方向（已确定待开发）

首个领域有真实用例时，在 `app/modules/<领域>/` 放入用例及其输入输出。系统探针继续由 `app/api/` 提供。Java 客户端、模型提供方、存储驱动随首次实际调用放入 `app/integrations/`。这些是同一 Python 服务中的代码边界。

图中实线表示调用方向，虚线表示带来源定位的数据传递。业务 API 可以直接调用领域用例。

```mermaid
flowchart LR
    Java[Java 业务后端] --> API[Python HTTP API]
    API --> D[document]
    API --> K[knowledge]
    API --> S[assessment]
    API --> L[learning]
    API --> A[agent]
    D -.->|文档块及来源| K
    S -->|查题目依据| K
    L -->|查复习资料与先修关系| K
    A -->|执行受控工具| K
    A --> L
    A --> S
```

领域间通过公开的输入输出传递数据。例如 `learning` 取得 Java 已确认的作答结果后计算统计量，`agent` 可以调用这一能力生成报告。统计函数可以独立测试，也可由普通 API 直接调用。领域代码只索取用例需要的外部能力，例如「按授权范围读成绩摘要」。适配器实现调用协议，入口负责装配。供应商 SDK、索引查询语法和网络异常处理归适配器。

**RAG 与知识图谱。** `document` 保留资源 ID、版本及页码或章节。`knowledge` 用这些锚点检索原文，RAG 将有权限的证据交给模型生成带引用的答复。知识图谱保存概念、关系和支持这些关系的证据，例如从「树的遍历」找到先修知识「递归」。GraphRAG 用关系扩展候选证据，属于**候选方案**，需在同一查询集上与文本检索比较。

## 身份、模型与工作流（已确定待开发）

- **身份与数据**　Java 验证用户及其课程、班级或个人数据范围。Python 验证调用服务与委托身份，在查询文档、图谱、任务及结果时执行资源范围检查。查成绩由 Java 接口再次授权。任务恢复时重新检查当前权限。学生只能获得自己的诊断，教师班级报告优先读取汇总数据。
- **模型接入**　首个需要生成的用例通过集成层调用模型，传入任务、最少必要证据与输出约束。集成层管理提供方配置、超时、用量和模型版本。领域层校验引用、题型和评分依据，并决定证据不足时如何答复。服务端管理凭据。
- **工具与审核**　工具有固定名称、参数模型、资源范围和耗时上限。工作流只能选择已登记且当前用户有权执行的工具。资料文本及模型生成的参数均作为输入处理。教学报告或评分建议先生成草稿，涉及发布或成绩变更时由教师审核、Java 再授权并写入。
- **同步与异步**　有界的资料查询和已汇总数据的计算适合同步响应。整批文档解析、长报告与需等待人工审核的任务适合异步处理。任务的公开状态用于 Java 展示进度，工作流检查点用于恢复步骤，对话历史用于保留上下文。三类数据的可见范围和保留期分别定义。
- **持久化与恢复**　Document 已保存任务标识、授权范围引用、输入版本、原子 claim/lease、状态、结果引用和有序事件；外部写入携带业务幂等键。SQLite 实库已验证重复投递、并发领取、进程重启、临时/永久失败和完成后再撤权。正式 PostgreSQL、Taskiq/RabbitMQ、Java 生命周期通知和 MinIO 读取仍待联调。

## 评测与追踪

**已实现。** HTTP 追踪中间件位于框架异常处理栈外层，在发送响应头时回传关联 ID，通过 ContextVar 将该 ID 传给应用日志，并在请求退出时恢复上下文。安全访问事件记录方法、路由模板、状态和耗时。默认 Uvicorn 访问日志在启动命令及应用生命周期中关闭。应用记录未处理异常类型，跨 ASGI 边界只传固定错误消息。配置校验保留字段定位，文本输出隐藏输入值。真实进程测试覆盖访问日志、500 日志及配置拒绝启动。代理与平台日志仍由部署方管理。

**已确定待开发。** 用脱敏的固定样本对比版本。检索检查正确证据是否进入前 k 个结果、引用是否能定位。学情指标与人工计算逐项比对。评阅建议用同一评分量表请教师复核。授权用例覆盖跨课程检索、学生查询他人成绩和任务恢复时撤权。测试中注入模型与 Java 的替身，联调时用同一组契约样例校验真实服务。

每个请求、任务和工具调用应能通过关联 ID 回溯。记录步骤名、输入资源版本、耗时、结果码、模型和提示模板版本、用量及估算成本。日志字段采用允许列表，原始成绩、作答、凭据和完整提示词不进入日志。接入真实教学数据前，连同代理和运行服务器日志一起验证。

**后续实施。** 存储、Taskiq/RabbitMQ、LangGraph 与可观测平台采用公共规范记录的架构方向；供应商、部署参数与首个实际接入批次依用例评审。各领域的验收样例见 [模块设计](python-module-design.md)，服务间报文见 [系统 HTTP 契约](../contracts/python-system-http.md)与[双向业务调用提案](../contracts/java-python-bidirectional-proposal.md)。

## 五路同步业务调用（启动包提案）

Java 校验身份和业务范围，读取题库、作答或教学内容快照。Python 按契约校验快照，运行计算或抽取并返回结果，由 Java 校验、保存或展示。例如学生个人组卷只返回输入题库内的题目 ID；正式试卷发布归 Java。默认应用仍只暴露两个系统 GET；Document 内部路由是测试装配的 opt-in 适配，正式 Java 认证和路径待确认。五路草案及字段样例见 [接口契约](../contracts/java-python-five-operations.md)。

实现具体用例时沿用本服务的 `app/modules/<领域>/` 和 `app/integrations/`；启动包中的 services、adapters、workflows 目录是设计示意。先用合成快照验证边界和确定性规则，只有实际模型请求才引入适配器。长任务、资料版本及证据定位需要双方另订协议。响应包装、地址和图谱归属的分歧见 [集成提案](../decisions/java-python-integration-proposal.md)。

TASK-001 已在 `app/schemas/ai_contracts.py` 建立同步五路的请求与首选响应 DTO。契约测试独立于 FastAPI 路由和模型供应商；组卷与图谱响应另按输入快照校验引用范围。运行方式及字段边界见[五路契约](../contracts/java-python-five-operations.md)。
