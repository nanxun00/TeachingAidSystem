# Vue 持续交付架构设计

> 状态：待确认 ｜ 2026-12-23 ｜ 供前端维护者、Java 接口负责人及服务器管理员评审

本设计覆盖前端配置、镜像发布、生产入口和回滚。实现基线为 `origin/main` 的 `fee96d3ad5718165d96a5deb8f60ae847ba0bc24`。Vue CI V1.1 已随 PR #16 合入，[远程运行](https://github.com/nanxun00/TeachingAidSystem/actions/runs/49738469935)上传了 `vue-dist` 和 `vue-eslint-report`。现有工作流用 `https://api.invalid` 和 `ci-public` 构建，该产物供 CI 验证。

## 生产配置审计

Vite 在生产构建时替换客户端环境变量。容器启动时修改环境变量不会改变已打包的 JavaScript。当前 `envPrefix` 为 `['VITE', 'FILE']`，源码审计未找到实际的 `FILE_` 变量引用。两类前缀均按公开配置处理。相关实现见 [Vite 配置](../../frontend/vite.config.ts)及 [Vite 环境变量说明](https://vite.dev/guide/env-and-mode)。

| 配置 | 源码用途 | V1 建议 |
| --- | --- | --- |
| `VITE_BASE` | 静态资源公共路径 | 固定为 `/`，与根路径站点一致 |
| `VITE_API_PREFIX` | 浏览器 API 请求前缀，缺省为 `/dev-api` | 构建时固定为 `/api`，代理去掉此前缀 |
| `VITE_CLIENT_ID` | 管理员登录请求中的 `clientId` | 发布时由 Java 负责人提供实际启用且支持 `ACCOUNT` 的客户端标识。放在 GitHub Actions Variables。为空或为 CI 占位值时停止发布 |
| `VITE_API_BASE_URL` | 开发服务器代理目标，以及管理员 API 文档 iframe 的地址前缀 | 将两个用途分别核对。生产 API 调用由 `VITE_API_PREFIX` 决定。API 文档可使用经批准的可访问地址，是否开放待确认 |
| `VITE_BUILD_MOCK` | 打包时引入 Mock 的开关 | 固定为 `false` |
| `VITE_OPEN_DEVTOOLS` | 开发工具插件开关 | 固定为 `false` |

本地镜像冒烟可用合成客户端标识和受控接口替身。发布镜像在构建时注入公开值，按目标配置生成一次并记录来源提交、配置版本和镜像摘要。配置变化产生新镜像。若今后需要同一摘要在具有不同客户端配置的环境之间晋升，再评审运行时配置文件以及加载、缓存和回滚方式。公开配置与凭据分开管理。登录密码、Token、数据库凭据、SSH 和签名密钥禁止进入 Vite 构建环境、镜像层、产物和日志。

### API 路由与登录

| 浏览器请求 | Java 收到的路径 | 源码依据 |
| --- | --- | --- |
| `POST /api/auth/login` | `/auth/login` | [系统 API](../../frontend/src/api/system.ts)及 [AuthController](../../java-backend/continew-system/main/java/top/continew/admin/manage/login/controller/AuthController.java) |
| `POST /api/edu/auth/login` | `/edu/auth/login` | [教学 API](../../frontend/src/api/edu.ts)及 [TeacherAuthController](../../java-backend/continew-system/main/java/top/continew/admin/teacher/login/controller/TeacherAuthController.java) |
| `POST /api/edu/student/auth/login` | `/edu/student/auth/login` | [教学 API](../../frontend/src/api/edu.ts)及 [StudentAuthController](../../java-backend/continew-system/main/java/top/continew/admin/student/login/controller/StudentAuthController.java) |

[请求客户端](../../frontend/src/api/request.ts)拼接前缀，支持 Bearer、查询参数、JSON、FormData 和文件下载。代理应保留方法、查询、请求体、鉴权及后端状态码。按受信入口设置转发头。上传限额和超时需对照 Java 约定，后续在联调环境验证。Java [登录服务](../../java-backend/continew-system/main/java/top/continew/admin/manage/login/service/impl/AuthServiceImpl.java)校验客户端是否存在、启用并支持所请求的认证类型。

[管理员 API 文档页](../../frontend/src/admin/api-doc.vue)将 `/doc.html` 拼到配置地址，没有配置时使用页面同源地址。生产公网默认关闭文档。教师和开发人员通过受保护入口调试，需核验文档关联资源路径、角色授权和 iframe 策略。单独代理 `/doc.html` 可能不足以使文档加载。普通登录、页面可用性与 API 文档分别验收。

## 容器和入口

| 方案 | 对现有部署的影响 | 适用条件 |
| --- | --- | --- |
| 宿主机网关统一 HTTPS 入口，Vue 容器提供静态文件 | 沿用 Java 的回环端口，Vue 与 Java 可独立部署 | 同一宿主机上有可配置的入口，或可由管理员安排 |
| 容器网关与 Java、Vue 接入专用共享网络 | 需要协调 Java 和网关的 Compose 与网络权限 | 现有入口运行于容器，并由团队共同管理网络 |
| Vue 单独对外发布 | 需要另行设置 TLS、同源入口或跨域及鉴权策略 | 作为现有端口规划的备选，需团队确认 |

**建议采用宿主机网关方案。** Vue 容器内部 Nginx 监听非特权端口 8080，宿主机暂定 `127.0.0.1:18002`。生产站点入口端口确认为 `5005`。入口把 `/` 交给 Vue，把 `/api/` 交给 `127.0.0.1:18001` 并去掉单个前缀。后端由宿主机入口访问。容器内的回环地址只指向该容器。Nginx 转发的路径替换与 `proxy_pass` 是否带 URI 有关，测试覆盖尾斜杠、查询字符串以及 `/api` 的精确处理。参见 [Nginx proxy_pass 文档](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)。

[Java 当前 Compose](../../deploy/java-backend/compose.yaml)使用 `127.0.0.1:18001:8080`，[Python 部署说明](python-deployment.md)记录了回环端口 18000。Java [架构文档](java-cd-architecture.md#运行目标)另有 Vue 公网 5000 到容器 80 的占位规划，该占位规划由本次确认的站点入口 5005 替代。回环绑定、生产域名和 TLS 终止位置待管理员复核。

```text
浏览器 → HTTPS 入口
          /       → Vue 静态容器
          /api/   → Java 回环端口 → Python 及其他后端依赖
```

本地容器文件拟放在 `deploy/frontend/`，以仓库根作为镜像构建上下文并限制拷入范围。使用 Node.js 24.24.0 与 pnpm 9.3.0 冻结依赖的构建阶段，再将 `dist` 拷到固定版本的 Nginx 运行阶段。检查非 root UID、可写临时目录、日志以及镜像架构。Compose 先提供本地演练，使用独立项目名和回环端口。通过容器健康检查探测精确的 `GET /healthz`，使用部署后入口探测确认首页、实际引用的静态文件和发布版本。Java 可达性单独验证，Vue 存活检查只判断自身静态服务。

- [Vue Router](../../frontend/src/router/index.ts) 使用 History 模式。页面直达和刷新应回退至 `index.html`。API、健康检查及静态文件路径优先匹配，缺失资源返回 404。Java 失败时保持后端状态或代理失败状态。
- `index.html` 允许重新验证。仅对确认带内容哈希的产物使用长期缓存。当前 [public](../../frontend/public/) 中含未带哈希的 `static/css/loading.css`，需按短缓存处理。健康检查与鉴权 API 默认不缓存。
- 发布切换需验证旧标签页仍能加载懒加载分块。若首版单容器替换不保留旧分块，生产验收前需评审旧静态资源保留或客户端刷新策略，并测试升级与回滚时的行为。

开发镜像及容器配置见 [Vue 本地容器化](vue-docker.md)。隔离的测试网关和后端替身用于验收静态服务与代理契约，详见[冒烟测试](vue-docker.md#第-3-步--隔离冒烟测试)。生产入口和发布机制仍按后续阶段评审。

## 镜像发布、部署和回滚

1. [Vue 镜像检查与发布](vue-image.md)复用 Vue CI V1.1，在同一提交的源码检查成功后构建候选镜像，并运行容器冒烟。第 4 步已完成 PR 和 main 冒烟验收。首次 GHCR 发布及现场接入见[生产部署准备清单](vue-server-prep.md)。
2. 只有主仓库 main 的受信任工作流可写 GHCR。PR 只做验证，发布镜像打完整提交 SHA 标签，生产按已核对的 Digest 部署。发布记录包含提交、工作流运行、镜像摘要和公开配置版本。构建、推送与生产交付分配各自权限。发布工具链沿用固定 Action SHA。
3. Vue 使用独立生产环境、部署身份、Compose 项目和状态目录。2026-12-23 策略调整为仅允许主仓库 main 推送的自动部署，生产环境审批人为可选配置，首装仍需与本次 SHA 和 Digest 匹配的服务器许可。镜像采用 SSH 离线传输，参照 [Java 签名交付协议](java-cd-protocol.md)设计 Vue 的独立信任、校验来源及摘要。实际部署身份、主机指纹和 Runner 的仓库权限待确认。
4. 部署在独占锁下更新镜像，保留上一份可用 Digest 和对应配置。容器健康、静态入口和网关探测通过后记录当前版本。失败时恢复上一版并复验，首装失败时清理本次实例。单独测试代理故障、缺失静态资源和失败版本回滚。Vue 的回滚只操作自身容器和发布状态。第 6 步实现和本地验收见[服务器初始化与回滚](vue-deployment.md)。

## 实施顺序和验收

| 步骤 | 交付 | 验收 |
| --- | --- | --- |
| 2 · 本地容器化 | Dockerfile、Nginx、Compose、公开配置样例 | 本地构建启动，检查首页、History 路径和静态资源 |
| 3 · 容器自动化测试 | 可重复的本地冒烟与受控接口替身 | 验证 API 路径转发、错误响应、缓存、健康检查与缺失资源 |
| 4 · 镜像 CI 与 GHCR | PR 镜像检查、main 发布及 SHA/Digest 记录 | 核验源码、CI、最终镜像和摘要对应关系 |
| 5 · 服务器部署准备 | 入口配置、服务器身份及配置清单 | 确认网关、端口、域名、TLS、登录客户端和传输方案 |
| 6 · 部署及回滚 | main-only 授权、部署锁、探针及回滚 | 在隔离环境演练成功、失败、并发和恢复 |
| 7 · 联调 | 受控生产验收记录 | 验证三端登录、接口及资源、HTTPS 和升级回滚 |

生产站点域名与登录客户端的实际值、TLS 入口、5005 及回环端口可用性待确认。开发环境与自动化测试使用回环端口及合成配置。后续阶段单独确认后执行。
