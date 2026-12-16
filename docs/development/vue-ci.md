# Vue 构建与持续集成 V1.1

> 状态：已完成本地验证，远程待验收 ｜ 2026-12-16 ｜ 供前端开发者与 CI 维护者复现检查、定位失败

## 触发和验收

[Vue CI](../../.github/workflows/vue-ci.yml) 提供 `workflow_call` 和手动触发。main 相关 PR 或推送由 [Vue image](vue-image.md) 按路径触发源码检查并继续镜像冒烟。默认分支收录后可单独手动运行 Vue CI。同事件同 PR 或分支取消旧运行，限时 20 分钟。沿用 Java CI 的 Ubuntu 24.04、完整 Action SHA、只读仓库权限与七天产物保留期。按锁文件缓存 pnpm store，每次冻结安装。

2026-12-15 查询 main 分支 API，保护关闭，必需检查列表为空。GitHub [路径过滤规则](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushpull_requestpull_request_targetpathspaths-ignore)可能让未触发的必需检查一直 Pending。保持路径隔离时不要把 Vue verify 单独设为必需。若需强制门禁，可改为所有 PR 启动轻量工作流，在作业内判断变更，仅相关改动运行 Vue，并要求统一汇总作业通过。变更检测失败也应阻止合并。

## 本地复现

使用 [Node.js 24 LTS](https://nodejs.org/en/about/previous-releases) 的 24.24.0 和 [pnpm 9.3.0](../../frontend/package.json)。项目未声明 engines，锁定的 Vite 5.2.11 接受 Node 18 或 20 以上版本。干净检出后在 Bash 中逐项执行。

```bash
cd frontend
export CI=true
SKIP_INSTALL_SIMPLE_GIT_HOOKS=1 pnpm install --frozen-lockfile
node scripts/eslint-baseline-check.test.mjs
work=$(mktemp -d)
node scripts/eslint-baseline-check.mjs --report "$work/report.json"
pnpm typecheck
export VITE_BASE=/ VITE_API_PREFIX=/api VITE_API_BASE_URL=https://api.invalid
export VITE_CLIENT_ID=ci-public VITE_BUILD_MOCK=false VITE_OPEN_DEVTOOLS=false
pnpm build
```

simple-git-hooks 2.14.0 识别该开关，仅停止写入本地钩子。保留依赖生命周期脚本。build 已串联 vue-tsc 与 Vite，CI 单独执行 typecheck 后用 `pnpm exec vite build --manifest` 生成清单。校验 HTML 的入口脚本和样式引用、清单内各分块及其 CSS 和资源非空。基线检查失败时阻止后续类型检查、打包和 dist 上传，已生成的诊断报告仍可上传。

## V1.1 质量门禁与产物

冻结安装后运行 [15 个门禁用例](../../frontend/scripts/eslint-baseline-check.test.mjs)，再对整个前端运行 ESLint。原始 `pnpm lint` 仍报告存量，CI 以完整诊断与版本化基线及第一父提交的两次比对结果判定。新增错误、新增警告、无法可靠匹配的记录、未登记的动态执行及工具错误均阻止通过。详见[基线格式、更新审批、安全登记与故障排查](eslint-baseline.md)。

| Artifact | 内容 | 上传条件 |
| --- | --- | --- |
| vue-eslint-report | vue-eslint.json，包括修复、新增、移除路径和安全记录 | 已生成报告，即使发现新增诊断也保留 |
| vue-dist | frontend/dist 静态文件，不含隐藏清单 | 门禁、类型、构建与清单校验全部通过 |

仅保留七天。工作流没有发布或部署步骤。Python 和 Java 工作流保持各自触发规则，Python service 原有 pull_request 可能独立运行。


[Vite 配置](../../frontend/vite.config.ts)指定 Terser。原锁文件通过 Vite 可解析 5.31.0，现直接声明同版本开发依赖，避免依赖可选包的间接解析，未新增包或更换压缩器。升级 Vite 时同步验证 Terser 兼容性。

## 配置边界

无受版本控制的环境文件。无变量也能打包，但请求前缀回退到 /dev-api，登录缺少客户端标识。CI 使用公开占位值，关闭 Mock 和开发工具，不验证实际登录。envPrefix 匹配所有以 VITE 或 FILE 开头的名称，包括没有下划线的名称。[客户端变量](https://vite.dev/guide/env-and-mode)可能进入静态资源，禁止注入凭据。当前代码未找到 FILE 变量引用。工作流不读取生产 Secrets，不连接数据库，不部署。

## 2026-12-16 本地验收

在独立检出中使用 99399a5 源码及本次 CI 文件，冻结安装通过。原始 lint 用时约 10 秒并退出 1，统计 72,912 错误、618 警告，146 个问题文件。全部 15 个用例通过。提取 HEAD 第一父 ca68bd8 的前端作对照，版本化基线和父版本各新增 0 错误、0 警告，两个历史 no-new-func 明示待评审。

- 在临时副本引入 Vue 文件，新增 no-var、no-new-func 和 vue/attributes-order，脚本识别 2 错误与 1 警告并退出 1。CI 生成候选尝试退出 2，未写文件。
- 回放两批空白修改识别为修复 7 条、新增 0 条。反向将已修复版本用作父版本时，尽管仍匹配初始基线，脚本识别重新引入 7 条并退出 1。
- pnpm typecheck、pnpm build 和工作流实际清单构建、入口及资源校验均通过。actionlint 与路径匹配样例通过。两个本地 ZIP 完整性通过，dist 有 69 个非空文件，报告包有 1 个 JSON。未推送本次改动，尚未验证 GitHub 上传、下载或 PR 实际状态。无页面回归结果。
- 远程评审时核对触发 SHA、门禁日志与两个 Artifact，并在失败样例中确认没有 dist。当前版本的测试覆盖门禁，不代表已有业务测试套件。

## V1.0 历史验证及问题清单

基线 ca68bd8 在 Node 24.22.2、空 store、未设项目变量下运行。复测使用 24.24.0、新检出、复用 store 和上述变量。耗时按秒取整。

| 命令 | 基线 | 复测 |
| --- | --- | --- |
| pnpm install --frozen-lockfile | 104 秒，49 次 ECONNRESET 重试后成功 | 2 秒，通过 |
| pnpm lint | 10 秒，退出 1 | 9 秒，退出 1 |
| pnpm typecheck | 1 秒，通过 | 1 秒，通过 |
| pnpm build | 4 秒，通过 | 4 秒，通过 |
| pnpm exec vite build --manifest | 未执行 | 4 秒，通过 |

- 两次 lint 均涉及 146 个文件，72,912 个错误、618 个警告。69,757 个错误标记为可能自动修复。24 个 common.js 合计 52,183 个错误。优先核对重复脚本来源，再分批处理间距、分号等格式问题。另需人工评审 [protoRuntime.ts](../../frontend/src/utils/protoRuntime.ts) 第 79、90 行的 no-new-func。
- vue-tsc 沿用 [现有范围](../../frontend/tsconfig.json)，明确排除独立 JS 文件。未发现测试脚本或独立测试套件。Vite 提示 CJS Node API 已弃用，后续排查插件调用来源。
- 普通构建输出 69 个文件，包含 index.html、35 个 JS 和 30 个 CSS。清单构建另生成隐藏清单，仅用于校验。远程验收以 [Actions 记录](https://github.com/nanxun00/TeachingAidSystem/actions/workflows/vue-ci.yml) 为准。
