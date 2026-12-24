# 开发日志

> 状态：持续维护 ｜ 更新：2026-12-15 ｜ 对象：各团队开发者与项目维护者

本日志按日期记录各轮工程变更、实际执行的验证和当时待解决的问题，供团队交接时追溯。当前启动方法见 [Python README](../../python-service/README.md)，后续阶段安排见 [Python 服务路线图](../architecture/python-delivery-roadmap.md)。

## 2026-11-19 — Day 1 基础工程

### 环境与前提

工作目录起初为空；WSL2 Ubuntu 26.04，系统 Python 3.14.4，uv 0.13.1，Git 2.53.0，Git 用户名与邮箱已配置。选用已安装的 Python 3.12.15，无系统安装或全局配置修改。没有找到正式需求文档，未宣称完成需求基线审阅。

### 已完成与文件范围

- 根 AGENTS.md、README.md、.gitignore；前端和 Java 仅 .gitkeep。
- python-service/AGENTS.md 与独立 uv 项目，app/ 中实现配置、日志、响应、路由和异常处理，tests/ 中实现接口与配置测试。
- other/docs/ 中建立项目背景、架构、阶段路线图与本日志。
- 个人上下文在 Git 忽略的本地目录中，共享文档未纳入个人背景和私人规划。

### 执行与结果

1. 环境检查：pwd、ls、uname、os-release、python3 --version、uv --version、uv python list --only-installed、git --version、git config、git status、git remote、需求文件搜索。
2. uv sync：成功，以 Python 3.12.15 创建服务 .venv，生成 uv.lock。另执行 uv sync --locked 成功。
3. uv run pytest：最终 7 passed，无警告。覆盖接口、HTTP 错误与协议头、参数错误、500、配置优先级、URL 校验、OpenAPI、日志幂等。
4. uv run uvicorn app.main:app --host 127.0.0.1 --port 8000：启动成功；curl 实测 /health 与 /api/v1/info 返回 200 且正文符合契约。
5. httpx 实际 HTTP 检查：/openapi.json 返回 200 且两条业务路径存在；/docs 返回 200 且包含 Swagger UI HTML；未知路径返回统一 404。未执行浏览器端 CDN 资源加载验证。
6. 验证完成后停止 Uvicorn，完成正常应用关闭。
7. git init -b main 与 git remote add origin：仅根目录存在 .git，无嵌套仓库。git check-ignore 验证个人上下文、.env、虚拟环境和缓存被忽略，.env.example 不被忽略。

### 遇到的问题与处理

- 新版 Starlette 对 TestClient 的 httpx 兼容方式给出弃用警告；改用 httpx.AsyncClient + ASGITransport，AnyIO 作为显式测试依赖，重新测试无警告。测试显式运行应用生命周期。
- git ls-remote https://github.com/nanxun00/TeachingAidSystem.git 失败：`could not read Username for 'https://github.com': No such device or address`。GitHub 连接器查分支返回 `Repository not found`。无法确认仓库存在性、可见性、写权限或远程提交状态，不能断言远程为空。

### Git 交接状态与下一步

本地 main 已初始化并准备首次暂存清单，尚无提交或远程推送。首次提交前由用户审阅完整清单；推送前须获得明确确认，并恢复认证、重新检查远程状态。若发现远程已有提交，先拉取并保留团队历史，不直接覆盖。推送 main 成功后再创建 dev/python。后续补充正式需求，并与 Java 团队确定首个接口契约。

## 2026-11-19 — Python 服务架构审查与契约完善

**已实现。** 保留应用工厂和两个系统 GET。FastAPI 的异常处理与 OpenAPI 共用 `ErrorResponse`，声明了必填的 `code`、`message` 和 `data: null`。补充应用模块和核心函数的中文职责说明，运行时服务版本与项目元数据由测试核对。

**问题与处理。** 注入无效环境值后，旧测试在收集阶段导入 `app.main` 时即触发配置校验。pytest 现在在收集前屏蔽宿主服务变量和默认 dotenv，配置优先级用例仍可显式读取临时文件。原日志断言只有「找不到原始输入」这一条件，现在还必须捕获应用记录器输出的 ERROR 及异常类型。

| 验证 | 本轮实际结果 |
| --- | --- |
| `uv sync --locked`、`uv run --locked pytest` | Python 3.12.15，锁定依赖同步成功，全部 9 项通过 |
| 临时副本同时含无效 `.env` 和宿主变量 | 同一套 9 项通过。脱离 pytest 直接加载 ASGI 入口时按预期拒绝无效配置 |
| 独立 Uvicorn 进程与真实 HTTP 请求 | `/health`、`/api/v1/info` 正文匹配且均为 200。`/openapi.json` 仅含两个系统操作，两者的 `4XX`、`500` 均引用统一错误模型。`/docs`、`/redoc` 返回 200 HTML，未知路径返回 404，`POST /health` 返回 405 并保留 `Allow: GET`。验证进程正常关闭 |

**已确定待开发。** 优先用一门课程的脱敏资料验证带出处检索，业务代码随首个用例引入。各领域的使用者、数据流和验收样例见 [模块设计](../architecture/python-module-design.md)。

**候选方案。** Java 双向调用路径、委托凭据和异步协议已写入 [API 草案](../contracts/python-system-http.md)，待双方联调确认。模型、索引、图存储与工作流技术按 [分阶段路线](../architecture/ai-use-case-roadmap.md) 评估。

## 2026-11-26 — Python 请求追踪与日志安全

Python 服务从单个合法的 `X-Request-ID` 取得关联 ID，其余请求生成 UUIDv4。响应头、请求中的应用日志与安全访问日志使用同一 ID。访问事件采用路由模板和字段白名单。启动命令关闭默认 Uvicorn 访问日志，配置错误文本保留字段名和校验原因。

在 Python 3.12.15 执行 `uv run --locked pytest`，全量 19 项通过。应用测试覆盖并发上下文、无效及重复 ID、422 和 500 响应。独立 Uvicorn 进程分别验证文档启动参数和默认访问日志开关，检查系统接口、OpenAPI、文档页面、404、动态路由 500 和日志中的合成敏感标记。另一个启动进程同时接收两个无效配置值，非零退出，输出含字段名且未出现标记。

## 2026-11-30 — TASK-000 五路 AI 接口核查

对照需求原件、启动包与分支 c71bf7a，已将需求摘要、合成样例、契约草案和任务卡合并到 Python 服务文档。本地既有回归 19 项通过，五路业务 POST 探针均返回 404。当前分支的 Java 目录只有占位文件，双端联调待取得 Java 调用方。逐路差异与下一阶段验收见 [TASK-000 回执](python-progress.md)。

## 2026-11-30 — TASK-001 Python 工程与离线数据契约

Java 对接说明中的五组请求与首选响应均通过 Python 模型校验。本机锁定环境及全新临时环境全量测试各 36 项通过。Uvicorn 在 8000 与对接文档端口 8001 实际启动并完成探活。五路 HTTP 业务处理与 Java 端到端联调仍待后续任务。证据见[评测账本](python-evaluation.md)。

## 2026-12-02 — Python 公共工程底座交付

本地分支基线 e6e598a 的 71 项测试通过。新增 PR 检查、可注入的模型网关、Java 资源元数据接口、合成替身和 Service 示例，统一四位成员的开发入口与共享路线。空包缓存与全新虚拟环境完成锁定安装，84 项测试全部通过，独立进程的四个检查地址均返回 200。工作流通过本地 actionlint，远端运行待首次 PR 核验。公共类型、成员起点、文件清单及联调依赖见[交付报告](python-progress.md)与[验收记录](python-evaluation.md)。

## 2026-12-02 — Markdown 文档治理

建立[项目文档索引](../README.md)，将共享 Markdown 按工程类别迁到根 `docs/`，保留根目录与 Python 服务两层指令。系统 HTTP、五路离线契约和待确认提案沿用各自适用范围，历史草案单独归档。锁定环境全量测试 84 项通过，迁移映射、冲突和待确认项见[文档盘点](documentation-audit.md)。

## 2026-12-08 — Python 服务本地镜像

新增 Python 多阶段镜像和构建上下文过滤。锁定安装、非 root 启动、Docker 健康检查、系统 HTTP 及容器停机清理均已在本地验证。宿主回归 84 项通过。[运行方式](../../python-service/README.md#docker-本地运行) · [实测记录](python-evaluation.md)

## 2026-12-08 — Python 镜像发布工作流

为 Python 镜像添加独立的 GitHub Actions 构建与 GHCR 发布流程。YAML、Buildx 构建和容器 HTTP 检查通过，Python 回归 288 项通过。GHCR 发布待 `main` 实际运行验证。[发布方式](../../python-service/README.md#ghcr-镜像) · [实测记录](python-evaluation.md)

## 2026-12-09 — Python 服务自动部署

把 `main` 的 pytest、GHCR 镜像发布、Runner 归档传输和服务器 Compose 更新串联起来。服务器沿用现有 Python Compose 服务，并保留上一验证版本供自动回滚。生产启用前由管理员核对 SSH 主机公钥、`hit` 的非交互授权及现有 Compose 配置。[部署手册](python-deployment.md) · [本地验证](python-evaluation.md)

## 2026-12-14 — Java Maven 构建与 CI

补齐 Maven 3.9.16 Wrapper，接入系统模块源码、资源和测试目录，固定 JDK 17 兼容的 Checkstyle 版本及 Java 文件的 CRLF 换行检查。新增 Java CI 工作流，执行 Maven `clean verify` 并收集测试、覆盖率和打包文件。

本地 `clean test` 与 `clean verify` 的九个模块全部成功，37 项测试通过。系统模块覆盖率达标，已检查默认 thin-jar 与系统资源。Linux 与 Windows Wrapper 均已启动，GitHub Actions 首次运行待验收。[Java 构建与持续集成](java-ci.md)

## 2026-12-14 — Java CD 前置治理

基于 b8b2325，增加 [Java 探针与生产模板](java-cd-foundation.md)、Thin JAR 映射去重保护及[迁移审计](java-migration-audit.md)。prod 默认关闭 Liquibase。MySQL 8.4.13 空库在 edu-table-017 失败，历史 SQL 保持原样。隔离回环进程分别停 MySQL 和 Redis 7.4.12，存活 200、就绪 503，恢复后均 200。未做 Docker 或生产验证。

Java 完整 verify 通过 9 模块、40 项测试。生产模板检查通过。本阶段还对 Java 环境校验脚本和 Python 部署相关脚本执行了 ShellCheck 和 Bash 语法检查，均通过。

## 2026-12-14 — Python 镜像触发隔离与部署候选检查

在 #13 合并后的 c6a3bf5 上拆分 [Python 发布与部署](python-deployment.md) 改动。镜像发布按路径触发，构建前、部署准备前和传输后检查 main 历史。签名包增加 allowed-versions，服务器在锁内拒绝覆盖更新或分叉版本。合入前需协调服务器脚本切换，新旧协议不能混用。

本地 333 项 Python 测试、部署签名与传输测试、候选版本测试和 Bash 语法检查通过。用临时密钥和模拟包验证了新旧校验代码交叉拒绝、清单篡改拒绝与非祖先版本拒绝。actionlint 1.7.12 与基线一样，仅报告两处已有的 queue 字段。未连接生产服务器或执行真实部署。

## 2026-12-14 — Java 本地 Docker 验收

新增[Java 镜像、Compose 和验收记录](java-docker.md)。JDK 17 和 Wrapper 完整构建，40 项测试通过。非 root Thin JAR 容器完成启动、重启、停止、卷持久化及 MySQL、Redis 分别断连与恢复验证。仅使用临时空视图，未迁移或部署。OpenAPI 返回业务错误，真实上传和定时任务副作用需复核。

## 2026-12-15 — Java CD 身份与服务器初始化设计

核对 GitHub main 的 ca68bd8，记录 Python 登录与签名共用密钥的现状，提出[Java 专用账号、独立登录和签名密钥及初始化清单](java-server-bootstrap.md)。候选 sudoers 仅在本地检查语法，最终接口待 Java 生产脚本定稿。未操作服务器、密钥或 GitHub 环境。

## 2026-12-16 — Java CD 第二阶段本地验收

[独立发布链路](java-cd-architecture.md)接入已发布的 SHA 与 Digest，新增受限 SSH、签名校验、部署锁和应用回滚。Java 改为 127.0.0.1:18001 映射容器 8080。[本地测试与日志](java-cd-operations.md)记录 86 项测试通过，SSH 边界与 Docker 事务分开验收。生产开关默认关闭，仍需 GitHub 审批、Xshell 初始化、Python 网络变更授权及[数据库和后台任务签核](java-database-deployment-risk.md)。

## 2026-12-16 — Java 镜像构建的 Maven 下载修复

PR #19 两次在构建容器内下载 Maven 3.9.16 ZIP 失败，日志没有 HTTP 状态码。[镜像构建](java-docker.md)改为 Runner 预取并校验，Wrapper 3.3.4 在构建阶段复核 SHA256。本地已验证空 Wrapper 缓存下载、主地址故障切换、断网安装与损坏包拒绝。依赖缓存下 clean verify 通过 9 个模块、40 项测试。Buildx 镜像清单匹配 366 个依赖，冒烟和 18 项相关 Python 测试通过。未运行会生成 SSH 密钥的测试，修复仍待远端 Actions 验证。
## 2026-12-15 — Vue CI V1.0

[Vue CI](vue-ci.md) 增加前端路径过滤、冻结安装、ESLint、类型检查、生产构建和产物校验。干净检出复测安装、类型检查与构建通过，删除懒加载 JS 或 CSS 的反例均被拦截。原始基线与复测均有 72,912 个 ESLint 错误，待前端团队分批治理。未改动业务代码或后端工作流。

## 2026-12-15 — Vue ESLint 存量审计

[审计报告](vue-eslint-audit.md)复核了 PR #16 的 99399a5。ESLint 仍有 72,912 个错误、618 个警告，类型检查与构建通过。17 个 common.js 和 7 个 stu-common.js 按字节分为三组。审计阶段未执行修复。

## 2026-12-16 — Vue CI V1.1 增量检查

[Vue CI](vue-ci.md)撤回两批试点的七处空白修改，暂停批量治理。以 99399a5 的 72,912 个错误和 618 个警告建立[版本化 ESLint 基线](eslint-baseline.md)。完整扫描并对照第一父版本，新增错误和警告均为零，两个历史动态执行点待人工评审。15 项门禁测试、类型检查、生产构建、资源校验及本地打包通过。GitHub Actions 远程上传待验证。

## 2026-12-16 — Vue CD 第一阶段设计审计

[Vue 持续交付架构设计](vue-cd-architecture.md)核对 Vite 公开配置、Java 登录与 API 路径、宿主机端口及现有发布链路。建议宿主机同源入口和 Vue 独立容器。生产域名、端口及客户端标识待确认，本阶段完成仓库及文档验证。

## 2026-12-16 — Vue CD 本地容器化

[Vue 本地容器化](vue-docker.md)完成固定摘要的 Node 与 Nginx 多阶段镜像及本地 Compose。冻结安装、TypeScript、Vite 构建和容器健康检查通过。实测首页、四个 History 路径、69 个静态文件及 API 边界。受控后端转发与容器自动化测试进入下一步评审。

## 2026-12-16 — Vue CD 容器冒烟与代理验收

[隔离冒烟测试](vue-docker.md#第-3-步--隔离冒烟测试)通过 8 个真实容器用例，涵盖静态资源、History 路由、API 路径、鉴权头、上传下载、替身 OpenAPI 及后端停机。错误代理配置的反例如期退出 1，正反并行后各自清理。测试覆盖替身契约，真实后端和 GitHub Runner 待后续验收。

## 2026-12-16 — Vue CD 镜像工作流

[Vue image](vue-image.md)在 PR 复用源码 CI，再构建并测试 Vue 镜像。主仓库 main 按开关将已测试镜像归档交给 GHCR 发布作业，校验 SHA、配置和摘要。本地源码检查、8 项容器冒烟、6 项发布防护与归档校验通过。远程验收等待分支推送和 PR。

## 2026-12-16 — Vue 生产部署准备

[生产部署准备清单](vue-server-prep.md)记录 PR #21 合并后的 main 源码检查和镜像冒烟均通过，发布作业跳过。核对同源入口、Java 客户端与登录续期、上传边界及两种镜像交付方式。服务器现场参数与首份正式镜像 Digest 待确认。

部署准备期间确认 Vue 入口端口为 5005，镜像走 SSH 离线传输，生产公网默认关闭 API 文档。教师和开发人员可经受保护入口调试。正式 HTTPS 源、客户端标识和浏览器续期行为待核对。

## 2026-12-17 — Vue CD 自动部署与回滚

[Vue 自动部署与服务器初始化](vue-deployment.md)记录 main 按 Digest 签名及 SSH 传输、Vue 独立账号、审批、版本检查、5005 公网入口策略和 Compose 事务。17 项部署离线测试、6 项发布防护、真实 Docker 首装升级及回滚、隔离 SSH 和网关校验通过。生产开关与正式参数待管理员审批，远程发布和目标机未接入。

## 2026-12-17 — Vue CD V1.0 最终审计

复核主仓库 main 发布条件、同次 GHCR Digest 交接、SSH 与签名边界、收件及部署锁、版本防护、探活和回滚。收件锁提前到临时归档写入前，健康门要求入口 JS 和 CSS 均可访问。19 项部署离线测试、6 项发布防护、Compose 首装升级回滚、SSH 边界、15 项网关检查与 8 项镜像冒烟复测通过。[第 7 步交接清单](vue-deployment.md#v10-最终审计与第-7-步交接)记录生产参数、审批、首装和验收顺序，正式环境待现场确认。

## 2026-12-17 — Java CI 与数据库部署准入

Java Image #9 和 #10 因探针配置回归在 ProductionConfigurationTest 失败。恢复两个 Actuator 探针的鉴权、响应与日志例外，生产 Liquibase 和 SQL 初始化保持关闭。默认 changelog 保留历史身份，隔离八项清理，并独立补齐师生性别列。MySQL 8.4 以真实 5ff3dab 资源验证旧库，空库执行 38 项，复跑无变更。Java CD 从签名保护的基线验证结构和校验和，拒绝异常锁和缺失索引。上线步骤及剩余风险见[数据库部署准入](java-database-deployment-risk.md#数据库准入与迁移流程)。

## 2026-12-21 — Vue CD V1.1 离线导入与发布重试

基于本地 origin/main e2fd60b，参考 Java #31、#34。发布重试核对原运行成功回执和公开配置。传统 overlay2 按签名归档推导的 config ID 部署，containerd 保留 manifest 引用。新增脱敏阶段诊断和[初始化命令](vue-deployment.md#服务器初始化)。8 项发布、21 项部署专项检查通过。Docker 29.1.3 overlay2（Compose 5.0.0）及 29.9.2 containerd 均完成真实离线导入、升级、故障回滚和首装失败清理。GHCR 与 Git 历史使用替身。远端增量、GitHub 重试和生产 Compose 2.40.3 待验证，暂不发布。

## 2026-12-22 — Vue CD 部署端点配置

[部署清单](vue-deployment.md#github-配置清单)中的 SSH 主机和端口改为 vue-production 环境密钥。release 作业直接读取五项配置，调用方保留凭据隔离检查。YAML、绑定与审批边界检查及 29 项 Python 测试通过。未触发生产部署。


## 2026-12-23 — Vue main 分支自动部署策略

按项目负责人调整后的策略，[Vue 部署授权](vue-deployment.md#github-配置清单)不再要求 Required reviewers 或 Prevent self-review。保留受信任调用工作流、main push、开关、SHA/Digest、Environment 唯一 main Branch 规则，API 异常逐项报错。镜像签名、SSH、健康检查、回滚及首装 SHA/Digest 许可沿用原实现。首装先发布并保持 CD 关闭，管理员准备许可后启用并重跑原 main 发布。

本地 26 项部署测试（含 5 项授权回归，多个反例）及 8 项发布防护测试通过，三个 Vue 工作流 actionlint 1.7.12 检查通过，release 作业除显示名称外与原版一致。未重做前端构建或镜像发布，未修改 GitHub Environment、服务器文件或触发生产部署。PR CI 和真实生产 CD 待远程验收。


## 2026-12-23 — Vue 可复用工作流 Secret 绑定修复

[运行 51240539433](https://github.com/nanxun00/TeachingAidSystem/actions/runs/51240539433) 的源码、镜像、发布、作用域及 main 授权作业通过，release 在 READY=false 时停止。依据 GitHub 可复用工作流的 Environment Secret 绑定规则，调用方显式传递五项名称，被调用方声明必需参数，保持 release 的 vue-production 绑定。授权前检查五项环境外可见性，授权后逐项报告缺失或不可用名称，均只传递布尔诊断值。匿名 Secret 元数据 API 返回 401，实际名称清单需管理员核对；没有认定任何具体项漏配。未修改生产环境、服务器或凭据。

本地 31 项部署测试（含 5 项绑定与逐项诊断回归）及 8 项发布防护测试通过，三个 Vue 工作流 actionlint 检查通过。远程需在修复合入后的新 main 推送中验证绑定；旧提交的重跑仍会使用旧工作流。


## 2026-12-23 — Vue GHCR 推送后标签回查

[发布排障回执](vue-image.md#2026-12-23-发布回查故障)比对实际失败归档、前次成功运行、推送回执和 GHCR 只读清单，当前标签与完整 config/digest 一致。旧逻辑在 push 后只检查一次，以标签短暂不可见的模拟响应复现。新增最多六次只读回查、精确匹配 Docker 回执及测试归档摘要、错误分类和反例测试；保持已有标签及同一运行的成功发布记录复用规则。未修改工作流触发条件或 CD 安全机制，未删除或重推任何远端镜像。

本地 15 项发布测试、31 项部署测试及三个 Vue 工作流 actionlint 检查通过。以实际失败归档和 GHCR 当前 SHA 标签验证无推送复用路径，以两次真实 Docker push 日志验证回执解析。当前本地 Docker CLI 不可执行（I/O error），未重新建镜像或运行本地真实注册表推送。GHCR 包版本列表需要 read:packages，当前认证不包含该权限，未检查完整包历史；现在的 SHA 标签及摘要引用已经分别只读核对。

## 2026-12-24 — Vue 首装授权与事务脱敏诊断

[故障与部署前检查](vue-deployment.md#首装事务故障排查)核对运行 51266122258 第 2–4 次尝试。报告里的许可摘要与真实发布回执不同，可在首装匹配分支重现拒绝。现场许可文件内容仍待管理员以真实回执复核。部署引擎新增首装及事务阶段诊断，保留签名、摘要、版本检查、回滚及回执协议。离线覆盖双重解包、协议不兼容、缺少或不匹配的许可、首次启动、失败回滚与中断恢复。未操作生产服务器或运行生产部署。

本地 40 项部署测试及 15 项发布测试通过。服务器只读检查确认 Docker 29.1.3、Compose 2.40.3、Python 3.12.3 可用，overlay2 存储仍有可用空间及 inode，当前候选镜像与正式 Vue 容器均未出现。受信目录需管理员交互 sudo，当前安装哈希、首装许可的实际内容及持久事务记录待只读核查。未运行任何生产部署命令。

## 2026-12-24 — Python CD Runner 续传本地验证

[Python 部署排障与验证](python-deployment.md)记录 Runner 在同一任务内核验归档前缀后用 SFTP reput 续传、检查元数据并以不可覆盖的原子改名正式交付。部署连接中断时记录 UNKNOWN 和任务标识，保留现场，部署入口至多调用一次。服务端事务、生产工作流和超时配置沿用现有版本。

本地 Runner 回归与候选版本检查通过。在回环地址使用真实 OpenSSH 客户端、sshd 和 SFTP 子系统，传输 274,726,912 字节测试文件，中途主动重置 TCP。残片长 65,280,000 字节，续传首个服务端写偏移为 65,280,000，第二次共写入 209,446,912 字节，最终 SHA256 一致。正常上传与错误主机密钥拒绝通过。隔离测试的部署调用计数由替身记录。生产文件系统原子改名能力、真实链路耗时、完整部署和回滚待另行验证。

## 2026-12-24 — Python CD 完整 Runner 隔离联调

[隔离联调入口](../../.github/scripts/test-deploy-python-e2e.py) 在 WSL2 Linux 6.6、Python 3.12.15、glibc 2.43 和 ext4 上串联当前工作区 Runner、真实 OpenSSH、SFTP 与 SCP、临时 Git origin 和原版部署脚本。16 个运行场景全部通过，另验证 SSH 身份拒绝、多余参数拒绝和 renameat2 不覆盖已有目标。临时 ForceCommand 按精确命令分派普通用户部署入口。Docker 和 HTTP 使用本地替身。未验证系统 sudo 授权、root 权限切换、真实容器以及生产文件系统。

同一份 274,810,461 字节合成压缩包正常上传与 TCP 重置续传分别用时 5.909 秒和 12.356 秒（完整 Runner）。服务端 SFTP 活跃速度分别为 124.84 和 96.33 MiB/s，完整归档 SHA256 探测分别耗时 0.158 和 0.162 秒，五份元数据校验耗时 0.0048 和 0.0051 秒。第二次会话自 65,280,000 字节开始写入，实际只写 209,530,461 字节。16 场景套件用时 52.255 秒。测试预算 1200 秒，回环速度不能代表生产带宽。

异常注入覆盖缺件、校验失败、改名冲突、签名者未授权、入口前篡改、锁权限缺失、锁竞争、版本分叉、候选已过时、健康失败回滚、清理失败与响应丢失。响应丢失时部署调用一次，日志标记 UNKNOWN。健康和清理同时失败时仍保留部署退出码与旧版记录。Runner 离线回归及版本筛选复测通过。复验步骤见[部署手册](python-deployment.md#runner-和部署脚本的隔离联调)。
