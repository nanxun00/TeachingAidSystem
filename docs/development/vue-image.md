# Vue 镜像检查与 GHCR 发布

> 状态：源码检查、镜像冒烟及 GHCR 发布已远程通过，生产部署待验收 ｜ 2026-12-23 ｜ 供前端、仓库维护者及发布人员使用

[Vue image 工作流](../../.github/workflows/vue-image.yml)按同一提交运行 Vue CI V1.1，基于 [Dockerfile](../../deploy/frontend/Dockerfile)构建 Linux amd64 镜像，再用[隔离冒烟测试](vue-docker.md#第-3-步--隔离冒烟测试)验证镜像。发布作业接收已经测试的镜像归档并验证 SHA-256，加载后核对来源、提交、平台和公开配置摘要，按完整 Git SHA 发布。流程以镜像摘要作为结果，部署准备见[架构设计](vue-cd-architecture.md)。

## 触发与权限

| 触发 | 源码 CI 与容器冒烟 | GHCR |
| --- | --- | --- |
| 目标为 main 的 PR | 按路径运行，使用合成配置 | 跳过发布作业，工作流默认只读 |
| 主仓库 main 推送 | 按路径运行，启用发布后使用正式公开配置 | 仅在发布开关开启、当前工作流源码检查和冒烟均成功时运行 |
| 手动运行 Vue image | 测试所选分支上的提交，使用合成配置 | 跳过发布作业 |
| 手动运行 Vue CI | 仅运行 V1.1 源码检查和 CI 产物 | 无发布作业 |

路径包含 `frontend/**`、`deploy/frontend/**`、ESLint 基线、两个 Vue 工作流及 `.gitattributes`。Vue CI 由镜像工作流复用，避免 PR 或 main 推送重复触发源码检查。文档和后端目录的独立变更不匹配 Vue 路径。若将 Vue 作业设为全局必需检查，需先按[现有分支保护说明](vue-ci.md#触发和验收)评估被路径过滤的 PR。

只有发布作业获得 `packages: write`。它使用 Actions 的 `GITHUB_TOKEN` 登录 GHCR，Docker 登录文件在临时目录内。仓库若已存在关联软件包，仓库管理员需确认该仓库有 Actions 写权限。参见 [GHCR 权限说明](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)。

## 发布参数

在 GitHub 仓库的 Actions Variables 设置以下公开参数。浏览器可以读取构建参数中的客户端配置。

| 变量 | 行为 |
| --- | --- |
| `VUE_IMAGE_PUBLISH_ENABLED` | 设为 `true` 才启用主仓库 main 推送发布。未设置或其他值时，仅进行 CI 和合成配置冒烟 |
| `VUE_RELEASE_CLIENT_ID` | 启用发布后必填。由 Java 管理员确认已启用并支持 `ACCOUNT`。空值及已知 CI 或本地占位值会使构建步骤失败 |
| `VUE_RELEASE_API_DOC_BASE_URL` | 可留空，让页面沿用同源地址。填写时使用经批准的公开 HTTPS 地址。文档入口和鉴权仍由后续联调确定 |

发布镜像为 `ghcr.io/nanxun00/teaching-aid-vue:<完整提交 SHA>`。发布作业串行执行，并校验 GHCR 返回的 manifest 摘要和镜像配置。已有 SHA 标签指向同一镜像时复用，指向不同镜像时失败。同一次 main push 的重新运行通过 actions: read 查找最早成功发布作业的唯一回执，核对 SHA、平台、公开配置摘要及 GHCR 实际 Digest。匹配时沿用原 Digest，即使重建的 config ID 改变也不重推。已有成功记录但日志不可用、回执歧义或摘要变化时停止。工作流不写 `latest`。正式配置发生变化时，通过新的受审提交触发发布，已有 SHA 标签的内容保留。工作流摘要及作业输出记录 Git SHA、镜像 Digest，摘要同时记录架构、配置摘要和运行编号。发布模式的镜像归档保留一天。

## PR 与发布验收

1. 分支推送后创建目标为 main 的 PR，在 Checks 中确认 **Vue image** 的源码检查与镜像冒烟均通过，且发布作业显示跳过。镜像冒烟会运行发布边界的离线单元测试。
2. 在确认真实公开参数和包权限后开启发布。主仓库 main 的相关推送应先通过源码检查和镜像冒烟，再完成归档校验及发布。在摘要中核对完整 SHA、Digest 和公开配置摘要，后续部署按 Digest 使用。
3. 本地可按 [容器测试文档](vue-docker.md#第-3-步--隔离冒烟测试)验证任意已构建的候选镜像。发布逻辑单测命令为 `python3 -B -m unittest discover -s deploy/frontend/ci -v`。

## 2026-12-16 本地验证

- actionlint 1.7.12 校验两个 Vue 工作流通过。事件路径、依赖顺序和作业权限检查通过。
- Node.js 24.24.0 和 pnpm 9.3.0 下，Vue CI 的 15 项基线用例、完整 ESLint 扫描、类型检查、生产构建及清单校验通过。相对版本化基线和父版本均无新增错误或警告。
- 通过与工作流相同的命令构建 Linux amd64 候选，8 项容器冒烟通过。真实 Docker 镜像归档经 SHA-256 校验后重新加载，来源、提交、平台及配置标签匹配。人工改动归档后校验失败。
- 发布防护的 6 项离线用例通过，覆盖非 main 事件、归档元数据、同 SHA 冲突及注册表清单校验。空值、合成客户端及无效文档域名在构建前被拒绝。此轮远程作业和 GHCR 推送由后续 PR 与 main 运行验收。

PR #21 和 main 的源码检查与镜像冒烟已通过。main 发布作业跳过，尚未取得该运行的可部署 Digest。详见[生产部署准备与验收清单](vue-server-prep.md#已核对的交付)。

如另行启用 `VUE_CD_ENABLED`，main 发布成功会通过独立 Vue 生产环境的 main 分支授权后执行 SSH 自动交付。Runner 使用 containerd 导出 OCI 归档，服务器支持 containerd 和传统 overlay2。参见 [Docker containerd image store](https://docs.docker.com/engine/storage/containerd/)及[Vue 自动部署](vue-deployment.md)。
