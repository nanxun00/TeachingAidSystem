# Java CD 安全边界与验收

> 2026-12-17 · 生产授权未启用。参见[初始化表](java-server-bootstrap.md)和[协议](java-cd-protocol.md)。

## 信任链

- 维护者需保护 main、工作流、镜像构建、部署代码和批准模板的合并权限。只有主仓库 main push 依次通过 verify、smoke、publish 并输出匹配版本才可进入 CD。可复用工作流还校验调用者路径、提交、仓库 ID 与 main。禁止把部署 Secret 放在仓库或组织作用域。
- 部署清单绑定仓库 ID、GitHub Workflow Run/Attempt 与部署目标 `java-production`，全部身份字段与其余字段一并受 Ed25519 签名保护。Runner 从 Actions 可信环境变量取值并校验来源；服务器用 root 安装、受签名代码哈希约束的常量以及 `deployment_id` 解析结果比对，不依赖清单自述。签名有效期 60 分钟，容忍 60 秒时钟偏差。
- root 加载项目代码前先完成可信检查：`deploy.sh` 以清空环境的内联纯标准库 Python 校验固定路径链、`deploy.sh`/`engine.py` 及受信代码/配置的 root 属主、非符号链接、硬链接数为 1、无组/其他写与无扩展 ACL，然后以 `-I -B` 启动 `engine.py`；`engine.py` 在导入 `database`/`image`/`protocol` 前仅用标准库 `installation()` 复查全部安装文件、状态文件、`consumed/`、`incoming`（属主必须为 `hit`、精确 0700、无扩展 ACL；不要求 root 属主）与业务 `data`/`logs`（保持 10001 属主），并拒绝 `__pycache__`、`.pyc` 和未知顶层条目以防模块路径遮蔽；导入后校验模块来源。
- 服务器端部署授权 `authorization.json`（root:root 0600，默认缺失即关闭）与 GitHub `JAVA_CD_ENABLED` 双闸门：Actions 在环境策略验证后与每次 runner 调用时检查该作业收到的开关值，作业环境变量并非实时查询；服务器在消费前、导入前、导入后、候选启动前、健康检查后提交前检查授权。缺失/关闭/非法/权限异常拒绝新部署；撤销只在下一个检查点生效，不终止已在执行的 Docker 命令、不回滚已提交版本、不阻止已开始事务的恢复与回滚。
- 无环境作业只判断六个同名 Secret 是否存在。授权作业用 actions 只读权限查询[环境保护](https://docs.github.com/en/rest/deployments/environments#get-an-environment)和[部署分支策略](https://docs.github.com/en/rest/deployments/branch-policies#list-deployment-branch-policies)。要求环境存在且唯一策略为 Branch main。接口不可读或无法确认策略类型时阻断。Java 不再要求逐次人工部署审批，合并 main 即可触发交付。管理员应保护 main，禁止未经审核直接推送，重点审核工作流及部署脚本。
- release 只有 contents 与 packages 读权限。拉取受测镜像使用临时 GITHUB_TOKEN。登录和签名各用独立临时 Ed25519 文件，分别注入，比较公钥指纹。与 Python 指纹比对由管理员完成。任一受信 Runner 被控制仍可能危及两种身份。禁用调试追踪，禁止记录配置展开结果和原始环境。
- Java 登录公钥单独绑定 `restrict,command="/opt/teaching-aid/java-backend/cd/receive"`。只约束该密钥。Python 和管理员也使用 hit，拥有相同 UID、组和 sudo 策略。其他 hit 会话可改写 incoming、影响同用户进程、直接调用受限入口。验签和服务器授权仍由 root 检查。能取得管理员权限的人可以改变这些信任锚，必须纳入受信管理员范围。检查所有登录来源、用户可改的 shell 启动文件和环境注入，禁止给 Java 密钥其他登录路径。

## 威胁与剩余风险

| 关注项 | 本地约束 | 仍需确认 |
| --- | --- | --- |
| 任意命令和提权 | 完整匹配请求，固定参数数组，sudoers 参数正则、双参数和 SUDO_USER 校验，清空环境，隔离 Python 导入路径；root 加载任何项目模块前由 `deploy.sh` 内联纯标准库检查与 `engine.py` 标准库 `installation()` 两段验证路径、代码、状态文件、硬链接/符号链接/ACL、字节码缓存与未知顶层条目 | sshd、sudo 实现、系统插件、宿主 root 与系统 Python 可信；持有 Docker socket 等同高度特权。`deploy.sh` 自身与固定路径的 root 所有权是最终锚点 |
| 服务器部署授权与撤销 | 独立 `authorization.json`（root:root 0600，默认关闭）与 GitHub `JAVA_CD_ENABLED` 双闸门；缺失、关闭、非法、非 root 属主或权限异常拒绝新部署；消费前、导入前、导入后、候选启动前、健康后提交前复查；恢复/回滚不依赖授权开启 | 撤销在下一检查点生效，不能瞬间终止已执行的 Docker 命令或撤销已提交版本；管理员应同时关闭仓库变量，并在恢复后按手册核对状态 |
| 目录穿越与覆盖 | 独占任务目录、匿名暂存、root 仅从 stdin 重读，固定名排他创建，禁止上传可执行部署脚本 | 父路径由 root 控制，禁止共享可写挂载。异常断电可能遗留目录 |
| 伪造或篡改 | SSHSIG 主体、namespace、完整清单及文件、安装代码与模板哈希，GHCR 原始 manifest 和层摘要，运行容器身份 | 签名方和审核人员可信。签名不证明业务代码无害，压缩层解包由 Docker 负责 |
| 旧包、身份与并发 | 首装单次 SHA 与摘要钉住，后续签名祖先检查；清单绑定 repository_id、workflow run/attempt、target_id 且全部验签；签名 60 分钟有效、容忍 60 秒时钟偏差；锁内检查并写入 root:root 0700/0600 的 consumed/<deployment_id> 消费记录，先于 Docker 导入经 fsync 与原子替换持久化；非阻塞 flock 与独立并发组 | 不可手工删除消费记录或任务目录。离线服务器无法获知刚产生的更新，发送前版本检查与切换存在时间差；持有 Docker socket 或 root 的宿主特权账户仍可绕过本地文件约束 |
| 中断与恢复 | 原子状态文件、日志、备份、事务标记，失败复验旧镜像；`pending.json` 先于 `result`、容器切换与首装 `bootstrap.sha` 删除持久化，删除 journal 时目录 fsync；恢复仅依据 pending.json 与磁盘状态，不要求原签名仍有效或授权仍开启，也不撤销消费记录；触发恢复的新请求不被消费 | 硬中断须再次提交有效包触发恢复。磁盘损坏、旧镜像丢失、共享配置变化或数据库故障可能阻止回滚。单实例重建有短暂停机。Docker 导入后、pending.json 写入前中断会留下已消费任务，可能残留 release 目录或本地镜像，须人工核对后以新任务重试 |
| 资源耗尽 | 单包上限、读取超时、独立锁、应用内存与 CPU 限制 | 多路 SSH、镜像解压和发布历史仍可能耗尽磁盘，管理员配置并发、配额、监控、保留与备份策略。禁止全局 prune |
| Python 隔离 | 身份、签名、锁、目标、版本、服务目录均独立，Java 只操作 backend | 共用 Docker 主机和未来共享网络仍需访问控制。禁止把生产 Python 接入测试网络 |

## 异常处置

遇到怀疑泄露、主机指纹变化、未审模板或签名失败，暂停开关和待批运行，撤销受影响公钥与访问权，保留日志并核对当前版本、候选和签名链。紧急停止部署时先撤销服务器 `authorization.json`（写 `{"enabled":false}` 或删除）并关闭 GitHub 变量 `JAVA_CD_ENABLED`；已开始事务仍由下一有效签名请求恢复或回滚，不得以删除 `pending.json`、`consumed/` 记录或伪造回执解除事务。主机指纹只能经独立可信渠道更新。轮换签名公钥后保留旧版离线审计材料，不保留失陷密钥的在线授权。禁止以关闭验签、放宽 sudo、删除 `consumed/` 消费记录或回退 latest 恢复服务。
