# Vue 生产部署准备与验收清单

> 状态：仓库审计和远程 CI 验收完成，现场参数待确认 ｜ 2026-12-23 ｜ 供项目负责人、Java 维护者、GitHub 管理员及服务器管理员填写

## 已核对的交付

[PR #21](https://github.com/nanxun00/TeachingAidSystem/pull/21)已合入 main，合并 SHA 为 `f93c15349515952e23735de9220671b2862548e4`。[main 推送运行 #49796782259](https://github.com/nanxun00/TeachingAidSystem/actions/runs/49796782259)完成源码检查和容器冒烟，发布作业跳过。此运行的产物为 `vue-dist` 和 `vue-eslint-report`。未从该运行取得可部署的 Vue GHCR Digest。第三步的[隔离测试](vue-docker.md#第-3-步--隔离冒烟测试)证明代理契约可在替身环境运行。真实服务器状态、域名和认证参数仍需对应负责人确认。

## 已确认的部署边界

- Vue 站点入口端口为 **5005**。本地开发仍使用 `127.0.0.1:18002`。生产 Vue 容器的回环绑定可沿用该候选值，现场需检查是否空闲。域名和 TLS 终止位置待确认。
- 镜像经 **SSH 离线传输**。候选流程由 Runner 按已验证的 OCI Digest 从 GHCR 取包，生成签名清单并发给目标服务器。服务器核对来源、完整 Git SHA、OCI Digest 和归档 SHA-256 后导入。
- 生产公网入口默认关闭 API 文档。教师或开发人员调试时使用经过身份认证和角色授权的独立入口。文档页面、OpenAPI JSON 和关联资源统一受控。

## 现场参数及负责人

| 待确认项 | 仓库依据或候选值 | 确认证据与负责人 |
| --- | --- | --- |
| 生产域名、HTTPS 源及证书 | 站点部署于根路径，设 `VITE_BASE=/`。由现有入口终止 TLS | 管理员确认域名、TLS 终止位置、证书管理方式和变更窗口。若浏览器直接访问 5005，正式源为 `https://<域名>:5005`。若有上游 TLS 代理，使用浏览器实际看到的源 |
| 宿主机和端口 | 推荐宿主机 Nginx 同源入口。Vue 候选为 `127.0.0.1:18002 → 容器 8080`。Java Compose 为 `127.0.0.1:18001 → 8080`，Python 模板记录 `127.0.0.1:18000 → 8000` | 管理员确认三者在实际环境的位置、监听地址及端口冲突。Vue 站点入口采用已确认的 5005，覆盖 Java 架构里的 5000 占位规划 |
| 管理端登录客户端 | 构建时 `VUE_RELEASE_CLIENT_ID`。Java `/auth/login` 校验客户端存在、启用、允许 `ACCOUNT` | Java 负责人确认有效的公开标识及启用状态。账号和凭据走已批准渠道 |
| Java 登录续期 | 生产配置设置 Secure 的 `__Host-refresh_token`，Path 为 `/`，允许的请求来源由 `application.url` 决定 | Java 负责人核对 `APPLICATION_URL` 是否为站点实际 HTTPS 源，验证登录、刷新、退出和 Origin 拒绝场景 |
| API 代理与上传 | 浏览器前缀 `/api`，Java servlet context path 为 `/`。源码缺省上传为单文件 10 MB、整个请求 20 MB | Java 负责人确认现场上限。网关的请求体限制需容纳批准的请求体和 multipart 封装，测试限制边界。代理保留状态、方法、查询、请求体及鉴权头 |
| API 文档 | 管理页面依赖 `VUE_RELEASE_API_DOC_BASE_URL` 后追加 `/doc.html`。Java OpenAPI 为 `/v3/api-docs` | 默认关闭公网访问。负责人确认受保护地址、教师和开发角色授权规则及 iframe 策略。正式地址获批后再填入镜像公开配置 |
| 镜像交付 | 已实现发布架构为 `linux/amd64`，建议沿用独立的 Vue 运行状态及部署身份 | 采用 SSH 离线传输。管理员确认架构、Docker 版本、目标主机指纹、入口账号及存储容量。Runner 侧确认 GHCR 读取权限 |

源配置见 [Java 生产 Compose](../../deploy/java-backend/compose.yaml)、[Java 基础配置](../../java-backend/continew-server/src/main/resources/config/application.yml)、[Java 生产登录配置](../../java-backend/continew-server/src/main/resources/config/application-prod.yml)、[Java 登录校验](../../java-backend/continew-system/main/java/top/continew/admin/manage/login/service/impl/AuthServiceImpl.java)和 [Vue 生产配置审计](vue-cd-architecture.md#生产配置审计)。

### 管理员只读核对

在经确认的目标机或其管理控制台检查以下项目。只记录结果和作用域，避免带出环境文件、证书私钥或仓库凭据。

```bash
uname -m
docker version
docker compose version
ss -lnt '( sport = :443 or sport = :5005 or sport = :18000 or sport = :18001 or sport = :18002 )'
curl --noproxy '*' --fail --max-time 5 http://127.0.0.1:18001/actuator/health/liveness
curl --noproxy '*' --fail --max-time 5 http://127.0.0.1:18001/actuator/health/readiness
```

如果现场端口与候选值不同，先记录实际监听及占用服务，由管理员决定入口配置。GHCR 连接与权限在 Runner 验证，生产主机需具备 SSH 收件和离线导入条件。

## HTTPS 入口约定

| 路径或行为 | 候选规则与验收 |
| --- | --- |
| `/`、前端页面及静态资源 | 转发给 Vue 同一路径。History 路由响应入口 HTML。缺失资源保留 404，入口 HTML 重新验证，带哈希 JS/CSS 保留原有缓存规则 |
| `/api` | 可用 308 重定向到 `/api/`，保留方法和查询字符串 |
| `/api/` | 转发给 Java 并只去掉一个前缀。以 Nginx 为例，匹配 `location /api/` 后使用带尾斜杠的 `proxy_pass http://127.0.0.1:18001/;`。API 错误保留 Java 状态或网关 502/504，缓存禁用 |
| 健康及管理接口 | 内部从回环直接探测 Vue `/healthz` 和 Java liveness、readiness。公网限制 Actuator 和内部管理路径。默认关闭 `/doc.html`、`/api/v3/api-docs`、Swagger 路径及其关联资源，授权入口另行核对范围 |
| 转发头与会话 | 使用经确认的 Host 与原始 HTTPS scheme。网关只信任已配置的上游地址，覆盖客户端提供的转发头。保留 Java 的 Set-Cookie 和浏览器 Origin，验收 HTTPS 下的 Secure Cookie |

首次接入会涉及入口配置。管理员应先保留经过确认的原站点配置和入口恢复方式，再检查语法并在变更窗口重载。阶段 6 的 Vue 容器版本回滚与入口配置恢复分别演练。代理路径语义见 [Nginx proxy_pass 文档](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)。

## 镜像发布及传输选择

### 取得第一份可部署镜像

1. Java 确认公开客户端标识后，经 GitHub 管理员配置 `VUE_RELEASE_CLIENT_ID`。如有正式文档地址，另配置 `VUE_RELEASE_API_DOC_BASE_URL`。包的关联仓库具备发布权限后，再批准将 `VUE_IMAGE_PUBLISH_ENABLED` 设为 `true`。配置项清单见 [Vue 镜像检查与发布](vue-image.md#发布参数)。
2. 让一个经评审、匹配 Vue 路径的变更合入主仓库 main，触发新的 `push` 运行。仅改本页及索引不会命中路径过滤。手动运行 `Vue image` 用于冒烟，发布条件依赖 `push` 事件。
3. 验收源码检查、同一镜像冒烟、镜像归档和发布作业全部成功。记录运行链接、完整 Git SHA、`ghcr.io/nanxun00/teaching-aid-vue@sha256:…`、平台及公开配置 SHA-256。核对目标平台和摘要后再交给部署步骤。参见 [Docker 按摘要拉取](https://docs.docker.com/reference/cli/docker/image/pull/#pull-an-image-by-digest-immutable-identifier)。

### SSH 收件边界

Runner 拉取同一工作流发布并核验的 Digest，生成镜像归档和签名清单。清单记录仓库、Git SHA、OCI Digest、归档 SHA-256、平台及任务标识。服务器使用 Vue 专属身份、经确认的主机公钥和受限入口验证后离线导入。第 6 步在 Docker Engine 29.9.2 的 containerd image store 上验证了归档离线导入后按原 Digest 查找。参见[服务器初始化](vue-deployment.md)。Vue 使用独立的 SSH 登录凭据、签名信任和部署状态。使用仅允许 main 分支的 `vue-production` 环境，生产审批人为可选配置。参见 [Java 签名协议](java-cd-protocol.md)。

## 登录与续期待核对

1. Java 负责人在目标环境查询已启用且支持 `ACCOUNT` 的客户端标识，将该公开标识交给发布管理员。管理员登录请求会使用它。
2. 确认用户实际访问的 HTTPS 源。直连 5005 时把端口算入源，核对生产的 `APPLICATION_URL`。在隔离或获准联调环境用验收帐号验证该源下的刷新 Cookie 和 `POST /api/auth/refresh`。
3. 单独验证浏览器过期行为。[Vue 请求客户端](../../frontend/src/api/request.ts)收到 401 会清理本地 Token。审计未找到管理端自动调用刷新接口的逻辑，需在真实页面验证重新登录或续期流程。如果产品要求自动续期，前端改动另行确认。

## 后续验收记录

| 检查点 | 通过条件 |
| --- | --- |
| 第 6 步 · 生产变更前 | 按 SSH 传输实现，确认 main 分支部署权限、目标平台和网关参数。隔离演练正常部署、重复提交、并发、错误摘要及健康失败。记录当前和上一版 Digest |
| 第 7 步 · 入口与业务联调 | 域名和证书正确，刷新 History 页面成功。对三端登录及续期、上传下载、401/403、上游错误和健康探针保留证据 |
| 第 7 步 · 恢复演练 | Vue 切换回上一版已验 Digest，首页、静态资源和 Java 代理仍通过探针。入口配置有独立恢复路径。检查旧标签页懒加载及换页行为 |
