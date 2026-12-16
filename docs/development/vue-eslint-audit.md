# Vue ESLint 存量审计

> 状态：已完成审计，后续采用增量检查 ｜ 2026-12-15 ｜ 面向项目负责人、前端开发者和 CI 维护者

## 结论与复测

审计时，Vue CI V1.0 仅 ESLint 步骤失败。24 份公共脚本占错误的 71.57%，其中只有 3 份不同内容。即使按每端只计一份的假设，仍有 26,716 个错误。后续暂停批量格式治理，采用 [Vue CI V1.1 的增量检查](eslint-baseline.md)。

分支 `feature/vue-ci`，HEAD 与 [PR #16](https://github.com/nanxun00/TeachingAidSystem/pull/16) 头提交均为 `99399a5fef31ea87cc16dc07b0a388a8ef4cda27`。审计前工作区和暂存区干净。使用同一提交的独立检出、Node 24.24.0、pnpm 9.3.0、[CI 公开变量](vue-ci.md)与已有 pnpm store，在 frontend 目录依次执行。时间取整。

| 命令 | 用时 | 退出码及证据 |
| --- | ---: | --- |
| `pnpm install --frozen-lockfile` | 约 2 秒 | 0，prepare 识别 SKIP_INSTALL_SIMPLE_GIT_HOOKS=1 |
| `pnpm lint` | 10 秒 | 1，73,530 条诊断 |
| `pnpm typecheck` | 1 秒 | 0，vue-tsc 无报错 |
| `pnpm build` | 5 秒 | 0，148 个模块转换，Vite 3.42 秒，CJS Node API 弃用警告 |
| `pnpm exec eslint . -f json -o ../eslint-report.json` | 9 秒 | 1，保留 JSON 分析，无修复参数 |

[远程作业 #152486517721](https://github.com/nanxun00/TeachingAidSystem/actions/runs/49528575536/job/152486517721)的安装、类型、构建、产物检查及上传成功，ESLint 失败。下表历史值来自任务书和 [CI 基线](vue-ci.md)，本次值独立统计 JSON。183 个结果中 146 个有诊断，其余 37 个没有诊断。无仅警告文件。

| 指标 | PR 历史 | 本次 | 差值 |
| --- | ---: | ---: | ---: |
| 错误 | 72,912 | 72,912 | 0 |
| 警告 | 618 | 618 | 0 |
| 涉及文件 | 146 | 146 | 0 |
| 带 fix 的错误 | 69,757 | 69,757 | 0 |
| 不带 fix 的错误 | 3,155 | 3,155 | 0 |
| 公共脚本错误（含 stu-common.js） | 52,183 | 52,183 | 0 |

所有警告均带 fix。候选以 messages 中是否存在 fix 字段为准，不计仅有 suggestions 的条目。多个修复可能重叠，诊断数不等于独立缺陷数或一次运行的净降幅。未执行自动修复或浏览器回归。

## 错误为什么集中

[lint 脚本](../../frontend/package.json)执行 eslint .，[规则](../../frontend/eslint.config.js)覆盖原型 JS、Vue 和嵌套目录。[tsconfig](../../frontend/tsconfig.json)显式排除独立 JS，类型检查与 lint 覆盖范围不同。原型脚本把对象、函数和多条语句写在同一行，每个逗号、冒号和运算符都可能产生独立诊断。例如管理端 [load 与 save](../../frontend/src/admin/index/common.js#L12) 两行同时包含 var、异常处理和多条语句。仅 comma-spacing、key-spacing、space-infix-ops 就合计 40,257 条。相同源码又在不同页面重复计数。不能从提交方式推断是谁复制或由何工具生成。

调用 Vite 生产 build({build:{write:false}})，读取输出 chunk.modules，去除查询串后有 62 个 src 路径。35 个 JS 块与本次 pnpm build 的磁盘输出逐一同名同内容。匹配到 35 个问题文件（1,425 错误、70 警告），另 111 个文件有 71,487 错误、548 警告。[当前路由](../../frontend/src/router/index.ts)指向角色目录下的页面 .vue，旧 .html 地址做重定向。未匹配到原型子目录 index.vue、?raw、protoRuntime.ts 或 src/src/。此结论限于此次生产入口，不能排除独立原型、外部引用和其他构建方式。

| 文件组（相对 frontend） | 文件 | 错误 | 警告 | 可修错误 | 无直接修复 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 公共admin | 11 | 33726 | 0 | 33099 | 627 |
| 公共student | 7 | 6517 | 0 | 6272 | 245 |
| 公共teacher | 6 | 11940 | 0 | 11178 | 762 |
| 原型组件 | 29 | 283 | 429 | 283 | 0 |
| 原型页面脚本 | 27 | 18215 | 0 | 17064 | 1151 |
| 嵌套副本候选 | 30 | 802 | 119 | 645 | 157 |
| 构建图内admin | 10 | 231 | 7 | 178 | 53 |
| 构建图内api | 5 | 27 | 0 | 20 | 7 |
| 构建图内router | 1 | 1 | 0 | 1 | 0 |
| 构建图内stores | 1 | 34 | 0 | 34 | 0 |
| 构建图内student | 12 | 951 | 38 | 853 | 98 |
| 构建图内teacher | 6 | 181 | 25 | 128 | 53 |
| 运行时 | 1 | 4 | 0 | 2 | 2 |

嵌套副本候选指 src/src/。30 个问题文件与去掉一层 src 的路径对比，字节相同数为 0，需逐项确认维护来源。29 个原型页面都导入 page.js，其中学生 ai-report-demo 和 paper-gen 的 page.js 是空文件，故问题表只出现 27 个。其余 122 个文件中错误最多的是学生端 learning-analysis/page.js（2,108）、knowledge/page.js（1,908）和 question-bank/page.js（1,804）。

## 公共脚本逐个核对

精确 basename 为 common.js 的 17 个文件共 45,666 个错误，另 7 个 stu-common.js 共 6,517 个。下表为原始字节数、物理行数（含空行，去尾部空白）、函数声明、函数表达式及箭头函数总数（含外层立即执行函数和匿名回调）。导出均为立即执行函数挂载 window 属性，不是 ES 模块导出。前三项规则省略 style/。此处字母仅表示重复性，A 为端内完全相同，附加 E 表示同目录 index.vue 未导入，仍待确认。

| 路径（相对 frontend） | 字节 | 行 | 函数 | 全局属性 | 错误 | 前三规则 | 组与分类 |
| --- | ---: | ---: | ---: | --- | ---: | --- | --- |
| `src/admin/analysis/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/api-doc/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/config/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/file/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/index/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/log/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/login/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/message/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/notice/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/profile/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/admin/user/common.js` | 27249 | 283 | 44 | ADM | 3066 | key-spacing×914、comma-spacing×875、space-infix-ops×369 | 管 A |
| `src/student/graph/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A＋E |
| `src/student/knowledge/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A＋E |
| `src/student/paper-gen/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A＋E |
| `src/student/profile/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A |
| `src/student/question-bank/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A |
| `src/student/test-center/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A |
| `src/student/test-result/stu-common.js` | 8276 | 144 | 31 | STU | 931 | key-spacing×212、comma-spacing×166、space-infix-ops×114 | 生 A |
| `src/teacher/classes/common.js` | 16134 | 312 | 97 | T | 1990 | space-infix-ops×354、comma-spacing×252、semi×226 | 师 A |
| `src/teacher/index/common.js` | 16134 | 312 | 97 | T | 1990 | space-infix-ops×354、comma-spacing×252、semi×226 | 师 A |
| `src/teacher/knowledge/common.js` | 16134 | 312 | 97 | T | 1990 | space-infix-ops×354、comma-spacing×252、semi×226 | 师 A |
| `src/teacher/login/common.js` | 16134 | 312 | 97 | T | 1990 | space-infix-ops×354、comma-spacing×252、semi×226 | 师 A＋E |
| `src/teacher/profile/common.js` | 16134 | 312 | 97 | T | 1990 | space-infix-ops×354、comma-spacing×252、semi×226 | 师 A |
| `src/teacher/question-bank/common.js` | 16134 | 312 | 97 | T | 1990 | space-infix-ops×354、comma-spacing×252、semi×226 | 师 A |

### 重复性证据

对原始字节和规范化文本（CRLF 转 LF、去行尾空白及末尾空行）分别计算 SHA-256。再用已锁定的 TypeScript 5.0.4 createSourceFile 解析 JS，以 forEachChild 顺序递归序列化节点种类和叶子原文，保留标识符、运算符与字面量。三种方法均得到同样的三组，无解析失败。完整原始摘要和两个复核摘要的前 12 位如下。

| 组 | 原始 SHA-256 | 文本 | AST |
| --- | --- | --- | --- |
| admin | 3f7206f96aafe0bc7fc889f4d71fd71a31c4fd66cde0050fcce803a452ae84a6 | b19c4ab9a188 | 74a479a2d89f |
| teacher | df34cb60de7a45f6e5530121251981c185f210fe1f67c76704751b9dd8b34c30 | dc821ebbdecd | 0c038e4e086a |
| student | 44fa9abc3dbb51086a8b8c74560ab89ec54deb2c9d9bbf8caaed6a3695df9cbd | 2d1dcf06025d | d3ddbefe5901 |

端内同组连 Mock 数据和存储键都一样。以每个函数子树的同一算法求去重指纹，管、师、生分别有 44、94、21 种。管师共有 11 种（并集 127），管生和师生各共有 2 种（并集分别 63、113），包括 esc 和内部回调。管师同名同结构的 load、save、p2、fmtDate、$、requireLogin 仍依赖不同上下文。没有证据支持把整份文件判为只改少数字段的 B 类或仅数据不同的 C 类。跨端业务分别独立，按 D 类边界保留，不能跨端合并。按每端只计一份，重复贡献为 10×3,066＋5×1,990＋6×931＝46,196 个错误。该值仅为反事实估算。

### 调用及数据边界

29 个原型 index.vue 通过 onMounted 调用 runProtoPage，20 个先导入同目录公共脚本字符串，29 个都导入 page.js 字符串。公共脚本未检出 fetch、XMLHttpRequest、axios 或 $.ajax 调用。正式 [request(method, path, options)](../../frontend/src/api/request.ts#L67) 和 [课程查询](../../frontend/src/api/edu.ts#L26) 走另一条链，不可用本地存储函数替代。

- 管理端 11 个入口均导入。见[工作台组件](../../frontend/src/admin/index/index.vue#L7)和[页面脚本](../../frontend/src/admin/index/page.js#L2)。[公共脚本](../../frontend/src/admin/index/common.js#L63)使用 ca_* 键，login(username,password) 返回带 ok 的对象，含原型固定账号逻辑。get(n) 按 K[n] 读取，内部 saveData(n,v) 转键，导出的 saveData 却指向 save(k,v)，后者直接按键写入并返回布尔值。不能未经消费者确认统一两者。第 150 行仍有演示 seed 定义，未见直接调用，末尾注释不足以说明代码已清除。
- 教师端 5 个入口导入，login 只执行自己的 page.js。[班级脚本](../../frontend/src/teacher/classes/page.js#L64)消费 [publishToStudents()](../../frontend/src/teacher/index/common.js#L122) 的计数返回值。它从教师存储读取，构造知识库、题库及试卷后写到学生键。importStudentRecords(classId,studentId) 按记录 id 去重并返回新增数。第 306 行有条件触发 seedDemo。需验证重复发布、同名课程和不同学生记录的隔离。
- 学生端 4 个入口导入。[个人资料](../../frontend/src/student/profile/page.js#L3)读取 STU.currentUser()。[loadKB()](../../frontend/src/student/profile/stu-common.js#L88)读取教师发布使用的 edu_kb_v1，返回 courses、chapters、cats、mats，缺数据时创建示例并可能迁移写回。saveKB(d) 未返回写入成功标记。graph 和 knowledge 的入口未导入公共脚本，[图谱](../../frontend/src/student/graph/page.js#L5)与[知识库](../../frontend/src/student/knowledge/page.js#L6)却引用 STU，原型冷启动可能失败。paper-gen 没有对应导入，page.js 为空。四个 E 标记均不能作为删除依据。

**没有一份公共脚本能仅靠格式化清零。** 管、师、生单份分别有 57、127、35 个无直接修复错误。先明确每端的入口和存储契约，再考虑在端内共享原始模块。保留页面调用顺序，禁止在格式批次改登录、演示数据、全局属性或发布行为。

## 其余 122 个文件的分类

以下 A–E 表示问题类型。每条诊断只归一类，同一文件可跨类。E 优先，Vue 规则归 D，作用域、未使用项、正则和混合运算等归 C，其余按下方逐规则表分配。A 含断行等需要人工处理的布局要求。

| 类别 | 涉及文件 | 错误 | 警告 | 可修错误 | 无直接修复 | 可修警告 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 119 | 16797 | 0 | 15819 | 978 | 0 |
| B | 102 | 2216 | 0 | 1850 | 366 | 0 |
| C | 34 | 188 | 0 | 13 | 175 | 0 |
| D | 77 | 1526 | 618 | 1526 | 0 | 618 |
| E | 1 | 2 | 0 | 0 | 2 | 0 |

合计 20,729 个错误（19,208 个带 fix）、618 个警告，另有 1,521 个错误无直接修复。公共组的 1,634 个无直接修复错误另计。

- **A 格式**。全体文件中只有以下 8 个仅命中 A 类。它们可先评估格式治理，但仍须检查分号、自动分号插入和换行。没有文件仅靠以下空白白名单即可清零。
  - `src/admin/index.vue`
  - `src/src/admin/login.vue`
  - `src/src/stores/demoData.ts`
  - `src/src/student/index.vue`
  - `src/src/teacher/login.vue`
  - `src/stores/demoData.ts`
  - `src/student/index.vue`
  - `src/teacher/login.vue`
- **B 规范**。var、声明合并、回调、属性简写及字符串拼接可能影响提升、闭包和隐式转换。应按函数审查，不能一键替换。
- **C 逻辑候选**。[验证码绘制](../../frontend/src/student/index/page.js#L15)多次使用 var i，涉及作用域和重声明。[日志过滤](../../frontend/src/admin/log.vue#L88)的 computed 回调引用后声明的 match，需确认首次求值时机，不能据此认定已发生运行错误。第 93 行对回退字段调用 toLowerCase，若两字段都缺失可能异常，接口是否允许缺失待确认。删除未用导入前检查模块副作用。
- **D Vue**。检查结果主要集中在模板缩进、表达式间距、属性顺序、元素换行和组件名。未发现直接针对 Props 或 emit、生命周期的诊断。[管理外壳](../../frontend/src/components/AdminShell.vue#L38)要求 title，[教师外壳](../../frontend/src/components/TeacherShell.vue#L21)允许省略。回归须覆盖父子传值、透传属性和点击事件。[考试页](../../frontend/src/student/test-take.vue#L29)将选项点击及 v-model 绑定到答案，挂载启动、卸载清理计时器。日志页另有 watch 与轮询。属性排序、模板空白或回调变动需检查实际 DOM 和响应式状态，未做运行时验收。
- **E 人工评审**。仅 [protoRuntime.ts](../../frontend/src/utils/protoRuntime.ts#L73) 的 79 和 90 行。详见下节。

### 自动修复边界

全体 146 个文件共 65,139 条 A 类错误。以下十项 style/ 规则的 55,637 条 fix 分布在 57 个文件。用 Node 按 UTF-16 偏移截取 source.slice(...fix.range)，分别去掉原片段与 fix.text 的空格、制表符后比较，差异为零。此检查只支持将它们列为低风险候选，未执行替换。原型按字符串执行，仍须验证注释、字符串和运行时重写。其余 14,120 条带 fix 的错误和 618 条警告不纳入首轮自动范围。

`style/array-bracket-spacing`、`style/block-spacing`、`style/comma-spacing`、`style/key-spacing`、`style/keyword-spacing`、`style/object-curly-spacing`、`style/semi-spacing`、`style/space-before-blocks`、`style/space-before-function-paren`、`style/space-infix-ops`

### 动态执行与登录边界

[运行时](../../frontend/src/utils/protoRuntime.ts#L73)在公共分支按 loaded[end] 首次执行 commonJs，随后每次执行 pageJs。两个字符串来自仓库内静态 ?raw 导入，经 String 和 rewriteUrls 处理后交给 Function 构造器。未发现调用方直接将接口响应、URL 参数或表单作为脚本文本输入。location.hash 决定角色，重写函数只改部分跳转，不校验代码内容。未来若传入外部文本就会在页面上下文执行。当前没有证据认定线上已发生注入或后端鉴权被绕过。

运行时还会写入演示登录态、覆盖 ADM/T.requireLogin、拦截链接。即便首次传空公共脚本或捕获异常，仍设置 loaded[end]，可能使后续页面无法初始化。正式路由使用 createWebHistory 与 token 守卫，原型依靠 hash 判断角色，接入主路径可能错选角色或污染浏览器存储。建议保留静态导入，把每端初始化和页面挂载改为显式函数，传入路由、存储和页面根节点，返回清理函数。仅在成功后标记初始化；演示身份使用隔离适配器。迁移前需确认原型保留范围，迁移后证明无动态编译且守卫仍生效。

## 全量逐规则统计

以下覆盖全部 146 个文件的 67 条规则，按诊断量降序。无直接修复列仅统计错误，警告全部可修。逐文件诊断可通过上文的 ESLint JSON 命令复现。复核时按 filePath 去前缀，按 ruleId 和 severity（2 错误、1 警告）分组，再按有无 fix 交叉汇总。

| 类 | 规则 | 错误 | 警告 | 可修错误 | 无直接修复 |
| --- | --- | ---: | ---: | ---: | ---: |
| A | style/comma-spacing | 14082 | 0 | 14082 | 0 |
| A | style/key-spacing | 13619 | 0 | 13619 | 0 |
| A | style/space-infix-ops | 12556 | 0 | 12556 | 0 |
| A | style/semi | 5320 | 0 | 5320 | 0 |
| A | style/object-curly-spacing | 4666 | 0 | 4666 | 0 |
| A | style/block-spacing | 3563 | 0 | 3563 | 0 |
| A | style/space-before-blocks | 2578 | 0 | 2578 | 0 |
| A | style/max-statements-per-line | 1990 | 0 | 0 | 1990 |
| A | style/keyword-spacing | 1822 | 0 | 1822 | 0 |
| B | no-var | 1725 | 0 | 1703 | 22 |
| A | style/semi-spacing | 1457 | 0 | 1457 | 0 |
| A | style/space-before-function-paren | 1290 | 0 | 1290 | 0 |
| B | prefer-arrow-callback | 1058 | 0 | 1058 | 0 |
| B | vars-on-top | 954 | 0 | 0 | 954 |
| A | antfu/consistent-list-newline | 906 | 0 | 906 | 0 |
| B | prefer-template | 787 | 0 | 787 | 0 |
| B | object-shorthand | 686 | 0 | 686 | 0 |
| D | vue/html-indent | 686 | 0 | 686 | 0 |
| B | style/quote-props | 491 | 0 | 491 | 0 |
| D | vue/space-infix-ops | 483 | 0 | 483 | 0 |
| A | style/operator-linebreak | 458 | 0 | 458 | 0 |
| A | style/comma-dangle | 325 | 0 | 325 | 0 |
| D | vue/attributes-order | 0 | 225 | 0 | 0 |
| D | vue/html-closing-bracket-spacing | 0 | 192 | 0 | 0 |
| B | one-var | 179 | 0 | 179 | 0 |
| D | vue/multiline-html-element-content-newline | 0 | 172 | 0 | 0 |
| D | vue/object-curly-spacing | 148 | 0 | 148 | 0 |
| A | style/member-delimiter-style | 116 | 0 | 116 | 0 |
| A | style/indent-binary-ops | 110 | 0 | 110 | 0 |
| C | block-scoped-var | 93 | 0 | 0 | 93 |
| D | vue/comma-spacing | 89 | 0 | 89 | 0 |
| D | vue/key-spacing | 84 | 0 | 84 | 0 |
| A | style/brace-style | 74 | 0 | 74 | 0 |
| A | style/no-trailing-spaces | 71 | 0 | 71 | 0 |
| B | unicorn/prefer-includes | 49 | 0 | 49 | 0 |
| B | sort-imports | 41 | 0 | 41 | 0 |
| A | style/no-multiple-empty-lines | 38 | 0 | 38 | 0 |
| C | ts/no-use-before-define | 34 | 0 | 0 | 34 |
| B | import/order | 32 | 0 | 32 | 0 |
| A | style/multiline-ternary | 31 | 0 | 31 | 0 |
| D | vue/prefer-template | 29 | 0 | 29 | 0 |
| D | vue/component-definition-name-casing | 0 | 29 | 0 | 0 |
| A | style/eol-last | 27 | 0 | 27 | 0 |
| B | style/quotes | 24 | 0 | 24 | 0 |
| A | style/indent | 20 | 0 | 20 | 0 |
| C | unused-imports/no-unused-vars | 19 | 0 | 0 | 19 |
| C | no-alert | 19 | 0 | 0 | 19 |
| B | style/no-floating-decimal | 15 | 0 | 15 | 0 |
| C | style/no-mixed-operators | 10 | 0 | 0 | 10 |
| A | style/padded-blocks | 9 | 0 | 9 | 0 |
| A | import/newline-after-import | 7 | 0 | 7 | 0 |
| C | ts/no-redeclare | 7 | 0 | 0 | 7 |
| C | regexp/use-ignore-case | 5 | 0 | 5 | 0 |
| C | unused-imports/no-unused-imports | 4 | 0 | 4 | 0 |
| D | vue/arrow-spacing | 4 | 0 | 4 | 0 |
| A | style/array-bracket-spacing | 4 | 0 | 4 | 0 |
| C | unicorn/prefer-number-properties | 3 | 0 | 1 | 2 |
| B | unicorn/escape-case | 3 | 0 | 3 | 0 |
| D | vue/block-tag-newline | 3 | 0 | 3 | 0 |
| E | no-new-func | 2 | 0 | 0 | 2 |
| B | prefer-rest-params | 1 | 0 | 0 | 1 |
| B | ts/consistent-type-definitions | 1 | 0 | 1 | 0 |
| C | prefer-regex-literals | 1 | 0 | 0 | 1 |
| C | regexp/prefer-character-class | 1 | 0 | 1 | 0 |
| C | regexp/prefer-d | 1 | 0 | 1 | 0 |
| C | regexp/no-useless-character-class | 1 | 0 | 1 | 0 |
| C | ts/no-this-alias | 1 | 0 | 0 | 1 |
