# Vue 本地容器化

> 状态：已实现 ｜ 2026-12-16 ｜ 供前端开发者及容器验收人员使用

[架构设计](vue-cd-architecture.md)将静态服务和后端 API 路由分配给 Vue 容器及宿主机入口。第二步按此边界交付 [Dockerfile](../../deploy/frontend/Dockerfile)、[Nginx 配置](../../deploy/frontend/nginx.conf)、[本地 Compose](../../deploy/frontend/compose.local.yaml)和[公开配置样例](../../deploy/frontend/vue.env.example)。

## 本地启动

从仓库根执行。默认项目为 `teaching-aid-vue-local`，本地端口为 `127.0.0.1:18002`。端口冲突时可在命令环境中显式指定其他 `VUE_LOCAL_PORT`。

```bash
docker compose --env-file deploy/frontend/vue.env.example -f deploy/frontend/compose.local.yaml up --build --detach --wait
docker compose --env-file deploy/frontend/vue.env.example -f deploy/frontend/compose.local.yaml ps
curl --fail http://127.0.0.1:18002/healthz
curl --fail --head http://127.0.0.1:18002/student/test-take
```

浏览器使用 `http://127.0.0.1:18002/` 查看页面。要结束本地演练，执行以下命令。

```bash
docker compose --env-file deploy/frontend/vue.env.example -f deploy/frontend/compose.local.yaml down
```

## 构建、配置与运行

- 构建阶段采用 Node.js 24.24.0、pnpm 9.3.0 和 `pnpm install --frozen-lockfile`。`pnpm build` 执行类型检查和压缩打包。构建缓存按依赖清单和锁文件拆层。[Dockerfile 专用忽略规则](../../deploy/frontend/Dockerfile.dockerignore)只允许所需前端文件和 Nginx 配置进入构建上下文。参考 [Docker 构建上下文文档](https://docs.docker.com/build/concepts/context/#dockerignore-files)。
- 运行阶段采用固定摘要的 Nginx Alpine 镜像，仅拷贝静态产物和 Nginx 配置。以 UID/GID 101 运行，监听 8080，根文件系统只读，Nginx 进程文件及临时数据写入 `/tmp`。
- `VUE_LOCAL_CLIENT_ID` 是合成客户端标识，`VUE_LOCAL_API_DOC_BASE_URL` 默认留空。Compose 将两者作为 Vite 构建参数。修改参数后重新构建。前端构建值可被浏览器读取，样例只使用公开值。
- `/healthz` 精确返回 `ok`，容器健康检查同时确认 `index.html` 非空。页面路由回退到 `index.html`，根路径和页面回退使用 `no-cache`。带哈希的 JS 和 CSS 长期缓存，公共静态文件重新验证，缺失资源返回 404。参考 [Nginx try_files 文档](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files)。
- 本地静态容器对 `/api` 和 `/api/` 下的请求返回带 `no-store` 的 503 JSON。API 路由由后续的入口和受控后端替身验证。管理员文档入口依赖经批准的 API 文档服务，本地样例访问 `/doc.html` 返回 404。

## 2026-12-16 本地验收

使用 Docker Engine 29.9.2 和 Docker Compose v5.6.1 在 Linux amd64 运行。Dockerfile 静态检查、Compose 配置检查、锁定安装、类型检查和 Vite 构建通过。首次下载 Node 基础镜像约 4 分钟，依赖冻结安装约 2 分钟。构建产物包括 69 个文件，全部通过 HTTP 非空响应校验。

| 检查项 | 实测结果 |
| --- | --- |
| 容器配置 | `healthy`，UID/GID 101，根文件系统只读，仅发布回环端口 18002 |
| 首页与 History 路由 | 管理员登录、教师登录、学生首页与答题路径均返回相同入口 HTML 和 `no-cache` |
| 缓存与资源错误 | 入口 JS 和 CSS 均有正确 MIME 与 `immutable`。未带哈希的 loading.css 使用 `no-cache`。模拟缺失资源返回 404 |
| 健康和 API 边界 | `/healthz` 返回 200。API 和 OpenAPI 样例路径返回 503 JSON，符合直接访问静态容器的预期行为 |

本阶段验收覆盖 HTTP 与镜像运行状态。浏览器交互、受控后端转发和端到端登录分别纳入后续步骤。

## 第 3 步 · 隔离冒烟测试

运行器使用 Python 3.10+ 标准库、Docker 和 Docker Compose。它接受本地镜像名，先记录镜像 ID，再验证实际启动的容器使用同一个 ID。从仓库根执行。

```bash
docker build --file deploy/frontend/Dockerfile --tag teaching-aid-vue:smoke-candidate .
python3 -B deploy/frontend/smoke/run.py --image teaching-aid-vue:smoke-candidate
```

[运行器](../../deploy/frontend/smoke/run.py)按次生成 Compose 项目名并分配临时回环端口，可在开发容器仍运行时并行测试。[测试 Compose](../../deploy/frontend/smoke/compose.yaml)启动待测镜像、测试网关和 [Python 后端替身](../../deploy/frontend/smoke/backend.py)。测试结束时清理该项目的容器与网络，失败时输出容器日志并返回非零退出码。

| 用例 | 校验 |
| --- | --- |
| 镜像与健康 | 运行的镜像 ID、UID、只读根文件系统、容器及网关健康 |
| 页面路由 | 入口、三端页面直达、答题页刷新、类似 API 的普通页面路径 |
| 资源与缓存 | HTML 引用的真实 JS 和 CSS、公共资源、浏览器缓存头和缺失资源 404 |
| API 路径 | 直连静态容器返回 503，网关保留查询和编码，去掉单个 `/api` 前缀，精确处理无尾斜杠的 `/api` |
| 三端登录请求 | 从网关发送合成 JSON，验证目标路径、POST、Bearer 头、请求体和入口转发头 |
| 文件传输 | multipart 上传按字节比对，二进制下载和文件名响应头保留 |
| OpenAPI 与错误 | 替身 OpenAPI JSON 可达，404 和 500 保留原响应，API 缓存头为 `no-store` |
| 后端停机 | API 返回网关错误，静态页面及健康端点仍返回 200 |

[网关夹具](../../deploy/frontend/smoke/gateway.conf)使用 Compose 服务名模拟统一入口，按 `proxy_pass` 带 URI 的语义替换路径。真实服务器入口需单独配置和验证。三端登录用例验证请求转发，OpenAPI 用例验证替身路由。真实 Java 鉴权、生产 OpenAPI、浏览器交互和 HTTPS 保留为联调项目。参考 [Nginx proxy_pass 文档](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)。

在 Linux amd64 上实测，开发镜像与重新构建的候选镜像均通过 8 个用例。另在临时副本中移除 `proxy_pass` 的 URI 尾斜杠并与正例同时运行。反例捕获代理路径及登录、上传和 OpenAPI 请求的 404，退出码为 1。两次运行均清理各自的容器及网络，18002 上的开发容器保持 healthy。
