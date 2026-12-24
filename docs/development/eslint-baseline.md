# Vue ESLint 基线使用与评审

> 状态：本地已验证，待负责人审核及 GitHub Actions 验收 ｜ 2026-12-16 ｜ 供前端开发者、代码评审人及 CI 维护者使用

## 门禁如何判定

[Vue CI V1.1](vue-ci.md) 保留全量扫描。[基线文件](eslint-baseline.json)记录提交 `99399a5fef31ea87cc16dc07b0a388a8ef4cda27` 的 72,912 个错误和 618 个警告。此前两批试点的七处空白修改已撤回，起点与[存量审计](vue-eslint-audit.md)一致。大规模格式治理暂停。团队可逐步修复存量，每次修改都须保证没有新增错误或警告。

[比对程序](../../frontend/scripts/eslint-baseline-check.mjs)用项目已锁定的 ESLint Node API 对整个 frontend 执行 lintFiles，按 JSON formatter 的实际输出读取诊断。未修改规则、忽略项或业务接口。脚本按 CI 环境加载配置，避免编辑器模式少报未使用的导入。原始 JSON 含源代码，仅在内存解析。

1. 版本 1 记录生成时间、Git SHA、ESLint 版本和两类总数。groups 按相对 frontend 的路径、ruleId、severity（2 错误、1 警告）和原始消息分组。contexts 将代码指纹映射到正整数出现次数。首版覆盖 146 个问题文件、6,704 组、72,159 个组内指纹。
2. 将换行符统一，按诊断覆盖行截取上下文，去掉行边空白。仅在内存中按 ESLint 的十类间距建议规范化水平空白，检查建议前后非空白内容一致。结合节点类型和诊断在行内的非空白字符偏移，计算 SHA-256 前 128 位。绝对行号不参与匹配。一个逗号修好后，同一行其他诊断可继续匹配。把错误移到另一个逗号会产生新指纹。
3. 每条历史记录只能抵扣同一组、同一指纹的一次命中。多出的次数为新增，未消耗的次数为修复。总数相同也可能失败。文件内部整行移动一般通过，修改表达式、换行拆句或上下文无法对应时保守失败。完全相同的文本、锚点及诊断在同一路径内等量替换无法区分。
4. 已删除路径记入 removedPaths，原诊断计入 resolved。重命名按旧路径消失、新路径重新检查处理。有遗留诊断的重命名需人工处理，不能把旧路径额度转给新路径。该字段表示本次扫描没有该路径，须检查 Git 差异排除意外漏扫。
5. CI 还会从 HEAD 第一父提交提取前端源码和配置，复用本次冻结安装的依赖，在临时目录独立扫描。PR 合并提交的第一父为目标分支快照，push 和手动运行为当前提交的第一父。两次比较都须通过。已在父提交修复的问题，即使旧基线仍有额度，重新出现也会失败。父提交无法提取或扫描时停止。多提交 push 不等同于对比推送前的全部变化，仍须通过 PR 评审。

## 本地运行

使用 Node.js 24.24.0 和 pnpm 9.3.0，在仓库根执行。每次用新临时目录保存输出，避免覆盖已有文件。

```bash
cd frontend
SKIP_INSTALL_SIMPLE_GIT_HOOKS=1 pnpm install --frozen-lockfile
node scripts/eslint-baseline-check.test.mjs
work=$(mktemp -d)
node scripts/eslint-baseline-check.mjs --report "$work/report.json"
```

验证未提交的改动相对当前 HEAD 是否倒退，可继续运行以下命令。复现合并提交的 CI 时将 HEAD 换成 HEAD^1。

```bash
mkdir "$work/parent"
git -C .. archive HEAD:frontend | tar -x -C "$work/parent"
ln -s "$PWD/node_modules" "$work/parent/node_modules"
node scripts/eslint-baseline-check.mjs --report "$work/comparison.json" "$work/parent"
```

单独运行 `CI=true pnpm lint` 仍会因历史错误退出 1。若需原始定位数据，单独执行 `CI=true pnpm exec eslint . -f json -o "$work/raw.json"`。原始报告留在本机。CI 只上传比对报告和通过校验的 dist。

| 比对程序退出码 | 含义 | 处置 |
| --- | --- | --- |
| 0 | 无新增，独立安全检查通过 | 继续类型检查及构建，复核待评审项 |
| 1 | 新增诊断、无法匹配的上下文或专项拦截 | 查看 added、security 和 parent，逐条修复或人工核对 |
| 2 | 扫描或解析失败、元数据不兼容、计数错误或输出文件已存在等 | 排查依赖版本、父提交、源码语法、文件权限和输出路径，修复后重跑 |

日志只展示前 30 组新增项。完整报告列出所有新增组的出现位置、超额次数、消失的诊断和安全状态。多个相同指纹的位置都列为候选，不能仅凭第一行判定新增来源。parent 记录与父提交的独立比较。即使主表 new 为零，parent 或专项检查仍可导致失败。

## 安全专项登记

[原型运行时](../../frontend/src/utils/protoRuntime.ts#L73)将静态 ?raw 导入的脚本文本经过 rewriteUrls 处理后交给 Function 构造器。原型还会注入演示身份并覆盖登录检查。未来若接入外部文本，可能在页面上下文执行不可信代码。本次未验证浏览器行为，也未获得安全批准。

| 源码位置 | 规则与输入 | 审查证据 | 人工评审及批准状态 |
| --- | --- | --- | --- |
| [protoRuntime.ts 第 79 行](../../frontend/src/utils/protoRuntime.ts#L79) | no-new-func，commonJs，每端首次初始化 | [静态审计](vue-eslint-audit.md#动态执行与登录边界) | 未见人工评审完成记录，待评审，未批准安全豁免 |
| [protoRuntime.ts 第 90 行](../../frontend/src/utils/protoRuntime.ts#L90) | no-new-func，pageJs，页面挂载 | [静态审计](vue-eslint-audit.md#动态执行与登录边界) | 未见人工评审完成记录，待评审，未批准安全豁免 |

两条历史记录仅按待评审存量报告。除了正常指纹匹配，还独立限定文件、规则、错误级别、调用行原文和每处最多一次。重复、异地或修改调用会被拦截。no-eval、no-implied-eval 等受保护规则即使写入普通基线也不能放行。检查依赖 ESLint 实际报告，不能识别所有间接执行或上游数据流变更。涉及原型输入、规则、脚本或工作流的 PR 需人工核对。建议逐步迁移到静态模块和显式初始化函数，修复时同步移除相应专项登记代码。

## 债务减少及基线更新

- 正常修复只改源码。先查看新增和已修复项，再运行类型、构建和相关页面回归。已修复的条目可在后续审核中清理，无需每次覆盖基线。
- 仅在本地、前端源码与指定提交一致时生成候选。使用新的输出路径，CI 模式拒绝生成。命令记录当前 HEAD，不会自动验证本地改动是否已提交，评审者应先核对 git status 和 SHA。
- 项目负责人审核新旧规则、数量、路径迁移、指纹及原因。安全项另需安全评审。未经批准不得扩充额度。工具版本变化时先在同一源码上对照新旧报告，明确迁移影响。重命名保留旧问题时，优先先修复再迁移。仅改基线不能绕过父提交检查。
- 批准后由维护者在独立变更中替换 JSON，附对照报告和提交依据，再复跑测试和完整门禁。CI 不写入基线。回滚时按版本配套恢复脚本和数据，不能通过降低规则级别处理失败。

```bash
# 在 frontend 下，使用上面创建的 work 目录
git status --short -- .
git rev-parse HEAD
node scripts/eslint-baseline-check.mjs --candidate "$work/candidate.json"
git diff --no-index -- ../docs/development/eslint-baseline.json "$work/candidate.json"
```

## 测试依据

[自动化用例](../../frontend/scripts/eslint-baseline-check.test.mjs)用独立临时目录、真实 ESLint 及本地配置执行。A–I 覆盖完全匹配、新增错误、修复、删除、行位移、跨文件转移、新增警告、重复计数和动态执行。J–O 覆盖同文件等量替换、重命名、安全调用重复、损坏数据和解析失败、同一行修复与逗号错误迁移。任一断言失败即退出非零，临时文件在结束时清理。
