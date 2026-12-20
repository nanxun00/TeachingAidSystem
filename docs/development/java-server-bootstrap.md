# Java CD 服务器初始化与独立部署身份

> 状态：Python 仓库审计已完成，Java 设计待管理员确认，本地脚本已实现，生产未启用 ｜ 2026-12-17 ｜ 对象：GitHub 维护者、服务器管理员和 Xshell 操作员

**仅供后续授权窗口使用。** Python 审计基线为 GitHub [main 的 ca68bd8](https://github.com/nanxun00/TeachingAidSystem/tree/ca68bd88964e24e924a654e8e073ae631267e459)。下列 Java 清单对应[第二阶段实现](java-cd-architecture.md)。负责人提供的环境为 Ubuntu 24.04.4 LTS，hit UID 1002，属于 sudo 组。实际权限和配置待现场核验。

## 一、Python 现状审计

以下是固定版本的代码行为。未登录服务器，未读取任何私钥或 Secret 值，未核实线上文件、账户、权限或 GitHub 环境保护设置。

| 环节 | main 中可确认的行为 |
| --- | --- |
| 镜像 | [Python image](https://github.com/nanxun00/TeachingAidSystem/blob/ca68bd88964e24e924a654e8e073ae631267e459/.github/workflows/python-image.yml) 处理 main 相关推送或手动发布，测试后用 GITHUB_TOKEN 发布 linux/amd64 的完整 SHA 和 latest，镜像并发组为 `python-image-main`。 |
| 部署入口 | [Deploy Python](https://github.com/nanxun00/TeachingAidSystem/blob/ca68bd88964e24e924a654e8e073ae631267e459/.github/workflows/deploy-python.yml) 只接受本仓库、指定工作流路径、main、成功且来源为 push 或 workflow_dispatch 的 workflow_run。环境外先检查五个同名 Secret 是否意外可用，并绑定同一次运行尝试。部署作业使用 `python-production`，凭据名为 `DEPLOY_HOST`、`DEPLOY_PORT`、`DEPLOY_USER`、`DEPLOY_SSH_PRIVATE_KEY`、`DEPLOY_KNOWN_HOSTS`。GHCR 读取另用自动令牌。 |
| 登录与签名 | [Runner 脚本](https://github.com/nanxun00/TeachingAidSystem/blob/ca68bd88964e24e924a654e8e073ae631267e459/.github/scripts/deploy-python.sh#L16-L85) 使用临时目录、umask 077、禁用 agent、指定身份和已核验 known_hosts，开启 BatchMode、IdentitiesOnly、StrictHostKeyChecking。SSH/SCP 登录和 OpenSSH 签名共用一把无口令私钥。签名时传入对应的 .pub，实际由同名私钥签名。SSH 别名 python-deploy 与系统登录名分开。 |
| 传输与验签 | 按完整 SHA 拉取并核对 OCI revision，导出压缩镜像。对归档、compose.yaml、deploy.sh、allowed-versions 顺序计算 SHA256SUMS，使用 `ssh-keygen -Y sign` 和 namespace `teaching-aid-python-deploy`。SCP 上传到 Python 专属 `cd/incoming/gha-<run_id>-<attempt>`。服务器以 `-I python-deploy` 和相同 namespace 验签，重算清单、核对锁定版本的祖先关系、脚本及模板的逐字节一致性和 gzip 完整性。 |
| 提权路径 | SSH 会话先测试系统 Docker socket，成功则直接调用既有脚本，否则调用 `sudo -n`。服务器安装路径为 `/opt/teaching-aid/python-service/cd/deploy.sh`。sudo 路径用调用者身份读取上传文件，实际执行管理员安装的脚本。直接 Docker 权限和受控 sudo 是两种可能，线上采用哪种未知。 |
| 锁、版本与回退 | Actions 部署组 `teaching-aid-python-production` 排队且不取消进行中的部署。[版本检查](https://github.com/nanxun00/TeachingAidSystem/blob/ca68bd88964e24e924a654e8e073ae631267e459/.github/scripts/check-version.sh) 在镜像发布前、部署准备前和上传后核对 main 祖先及第一父链上的相关更新。[服务器脚本](https://github.com/nanxun00/TeachingAidSystem/blob/ca68bd88964e24e924a654e8e073ae631267e459/deploy/python-service/deploy.sh#L119-L226) 持有 `cd/deploy.lock` 的非阻塞 flock，核对项目、服务、目录、镜像 ID。带上传参数时验证签名清单中的 allowed-versions 包含已部署 SHA；单参数手动切换走本地镜像路径。 |
| 运行目标 | [Python Compose](https://github.com/nanxun00/TeachingAidSystem/blob/ca68bd88964e24e924a654e8e073ae631267e459/deploy/python-service/compose.yaml) 使用 teaching-aid-python、127.0.0.1:18000 → 8000、pull_policy never。实际项目和服务由服务器 cd/target 指定。首次接管要求已有健康容器，成功需镜像 ID 一致、Docker healthy 且 /health 返回 200，随后原子更新 cd/image.env。失败尝试恢复上一版并复验。 |

[Python 管理手册](python-deployment.md) 记录的配置样例为 `hit`、端口 `8848`、仅 main 的环境规则和可选审批。登录公钥登记在该用户的 authorized_keys，验签文件为 `/opt/teaching-aid/python-service/cd/allowed_signers`。以下两行转录其格式供审计，禁止据此修改 Python。

```text
python-deploy namespaces="teaching-aid-python-deploy" ssh-ed25519 <PYTHON_PUBLIC_BASE64>
hit ALL=(root) NOPASSWD: NOSETENV: /opt/teaching-aid/python-service/cd/deploy.sh ^[0-9a-f]{40}[[:blank:]]gha-[0-9]+-[0-9]+$
```

## 二、Java 信任边界与 GitHub 清单

Java 与 Python 共用 hit。仅 Java SSH 公钥受专属 forced command 约束。签名主体固定为 `java-deploy`。同 UID 共享文件访问与 sudo 规则，其他 hit 会话也可调用入口或干扰 incoming。信任持有管理员权限的人员，见[剩余风险](java-cd-security.md)。

| 用途 | 私钥归属 | 公钥去向 |
| --- | --- | --- |
| Java SSH 客户端认证 | `JAVA_DEPLOY_SSH_PRIVATE_KEY`，只供受限传输步骤 | 登录公钥 `java-login.pub` 仅登记到 hit 的 authorized_keys |
| Java 发布清单签名 | `JAVA_DEPLOY_SIGNING_PRIVATE_KEY`，只供签名步骤 | 签名公钥 `java-signing.pub` 仅登记到 Java 的 allowed_signers |
| 确认 SSH 服务器身份 | 主机私钥留在服务器，禁止获取 | 管理员从可信控制台核实已启用的主机公钥与 SHA256 指纹，完整条目进入 Java 自己的 known_hosts Secret |

后续由密钥保管人在受控设施独立生成两对专用 Ed25519 密钥，本阶段不生成。登记公钥用途、SHA256 指纹、负责人、启用和撤销日期。两把 Java 公钥必须互异，且不得与 Python 部署公钥或主机公钥相同。管理员只提供比对结论或公钥指纹。若共用同一物理 SSH 主机，主机指纹可以相同，仍须单独验证和配置。私钥不上传服务器、不进 Git、归档、日志或聊天。轮换时按用途分别增加新公钥、验证、撤销旧公钥；泄露时先暂停 Java 发布并立即撤销对应信任。

### GitHub 管理员待办

在仓库 Settings → Environments 规划 **java-production**，仅允许 Branch `main`，不添加同名 Tag 规则。选择 Selected branches and tags，仅添加 Branch main。自动部署不设置 Required reviewers、等待计时器或其他需人工放行的规则。仅在该环境配置下表六项，不复用 Python Secret，不向仓库级和组织级复制同名值。部署前的无环境作业应仅检查同名项是否意外可见并在发现时阻断。关闭管理员绕过。首装合并前先将仓库变量 JAVA_CD_ENABLED 设为 false，按[首装顺序](java-cd-operations.md#首次部署)准备授权后再开启。[GitHub 环境保护说明](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

| Environment Secret | 预期内容 |
| --- | --- |
| `JAVA_DEPLOY_HOST` | 经确认的主机名或 IP，与主机公钥条目匹配 |
| `JAVA_DEPLOY_PORT` | 实际 SSH 端口，1–65535，不能照抄 Python 示例 |
| `JAVA_DEPLOY_USER` | 固定为 `hit`，由 runner 校验 |
| `JAVA_DEPLOY_KNOWN_HOSTS` | 完整主机公钥行。默认端口用 `<host> <type> <base64>`，非默认用 `[<host>]:<port> <type> <base64>`。指纹字符串不能代替公钥行。 |
| `JAVA_DEPLOY_SSH_PRIVATE_KEY` | 专用 SSH 登录私钥，按原多行格式保存 |
| `JAVA_DEPLOY_SIGNING_PRIVATE_KEY` | 另一把专用 OpenSSH 签名私钥，按原多行格式保存 |

拟采用无人值守文件密钥时需管理员批准无口令存储和轮换策略，否则先设计受管签名方案。Runner 禁止命令跟踪、凭据输出与 agent 回退。签名、传输分别使用独立临时目录和步骤级 Secret，文件 0600，目录 0700，退出时清理。传输必须固定主机公钥并限制登录身份。若两个步骤共享同一 Runner 和 Environment，两把密钥只能隔离用途，无法抵御整个受信作业被控制；需更强隔离时另审独立签名服务。GHCR 读取使用作业自动提供的 GITHUB_TOKEN，权限限 contents: read 和 packages: read。PR、Java image 构建作业和 Python 作业均不得取得 Java 部署密钥。

## 三、服务器目录和文件权限目标

以下是管理员待确认的目标值。用 `J` 表示 `/opt/teaching-aid/java-backend`，`C` 表示 `J/cd`。所有者按用户和组列出，模式为八进制。检查 ACL、符号链接、挂载点及所有父路径，禁止对共享父目录递归改权。

| 目录或文件 | 所有者 | 模式 | 创建者及用途 |
| --- | --- | --- | --- |
| `/`、`/opt`、`/opt/teaching-aid`、`/home` | root:root 或等效管理员控制 | 0755 参考 | root 只核实已有路径，不改 Python 共享父目录。存在非受信写权限则暂停 |
| hit 家目录及 .ssh | 保留现场属主 | 核查 StrictModes | 不递归改权，检查 shell 启动文件 |
| hit 的有效 authorized_keys | 保留原属主 | 禁止组和其他人写 | 仅追加独立受限公钥，保留原有行 |
| `J`、`C` | root:hit | 0750 | root 建立，hit 不可替换入口或配置 |
| `C/receive`、`C/deploy.sh` | root:hit | 0750 | root 安装经审计的非特权接收器和受控入口 |
| `C/protocol.py`、`C/engine.py`、`C/image.py` | root:hit | 0640 | root 安装同一提交的模块，保留 LF。runner.py 只在 Actions 使用 |
| `C/allowed_signers`、`C/target` | root:root | 0600 | root 安装独立验签文件及两行项目名、服务名 |
| `C/compose.yaml`、`C/release-compose.yaml` | root:root | 0600 | root 安装生产生效配置与批准的发布模板，均来自同一份经批的 deploy/java-backend/compose.yaml |
| `J/java.env` | root:root | 0600 | root 或受控配置系统注入 Java 应用运行参数 |
| `C/incoming` | hit:hit | 0700 | root 初始化，接收器唯一可写的部署目录 |
| `C/incoming/gha-<run_id>-<attempt>` 及上传文件 | hit:hit | 目录 0700，文件 0600 | 接收器独占创建，限额、限时、拒绝重名并清理 |
| `C/.deploy.<随机值>` 及工作副本 | root:root | 目录 0700，文件 0600 | 受控入口创建，在同一文件系统内验签、校验和清理 |
| `C/deploy.lock`、`C/image.env`、`C/backups/image.env`、`C/database.cnf` | root:root | 0600 | 受控入口或管理员创建；存在时入口校验 root 属主、常规文件、硬链接 1、无扩展 ACL、无组/其他权限。不得预填假状态；`database.cnf` 见数据库准入 |
| `C/authorization.json` | root:root | 0600 | 管理员在首装版本核准后按[运行手册](java-cd-operations.md#服务器端部署授权启停与紧急停止)原子创建/撤销的服务器端独立部署授权，内容固定为单行 canonical `{"enabled":true}`。默认不存在即关闭；缺失、关闭、非法内容或权限异常均拒绝新部署；不得预建为开启 |
| `/etc/sudoers.d` | root:root | 0750 或系统安全默认值 | root 核实 include 及父目录，不更改系统默认权限 |
| `/etc/sudoers.d/teaching-aid-java-cd` | root:root | 0440 | 最终审查通过后仅由 root 安装 |
| `C/releases`、`C/backups`、`C/logs`、`C/consumed` | root:root | 0700 | root 建立。任务子目录 0700，包、版本备份、消费记录与任务结果 0600，由入口写入。`consumed/` 是防重放消费记录目录，缺少、非目录、符号链接或非 0700 时入口拒绝部署 |
| `C/pending.json`、`C/bootstrap.sha` | root:root | 0600 | 前者由入口维护，后者仅限管理员批准首次部署后创建；存在时同样接受 root 属主、常规文件、硬链接 1、无 ACL、无组/其他权限检查，不得预填假状态 |
| `C/consumed/<deployment_id>` | root:root | 0600 | 入口在导入 Docker 镜像前原子写入的永久消费记录；失败、回滚、恢复均不删除，重试须使用新的 deployment_id |
| `J/data`、`J/logs` 分别绑定 `/app/data/file`、`/app/logs` | 10001:10001 | 0750 | 后续由管理员验证容器内权限；不手改 Docker 数据目录，不挂载 Python 卷 |

生产应用文件 `J/java.env` 依据[变量模板](../../deploy/java-backend/java.env.example)和[入口校验](../../deploy/java-backend/check-env.sh)配置，使用 raw 单行值，禁止 shell source 或将模板空值直接上线。包括独立 MySQL、Redis、JWT 双密钥、字段加密材料、HTTPS Origin（[受控演示例外](#http-受控演示)）、AI 地址、日志与无效调度占位值。两组 profile 为 prod，固定 `SERVER_PORT=8080`、`SPRING_LIQUIBASE_ENABLED=false`、`SNAIL_JOB_ENABLED=false`、`DEBUG=false`、`LOGGING_FILE_PATH=/app/logs`。不得混入 CD 私钥。设置 `AI_PYTHON_URL=http://teaching-aid-python:8000`。生产 Compose 用 J 作为 --project-directory，读取 ./java.env，禁用隐式 .env，使用 `--env-file /dev/null`，不额外创建 compose.env。image.env 为 JSON，记录 Git SHA、注册表 digest、本地镜像 ID、任务号、时间和结果，禁止 source。

### 数据库准入文件

先核对 [MySQL 8.0.46 接入要求](java-database-deployment-risk.md#mysql-8046-首次接入)及[两种模式的配置示例](java-database-deployment-risk.md#mysql-传输策略)。从 #29 更新时，保持部署关闭，确认无未完成事务，将旧文件备份到 C 外。仅替换受签名保护的 `C/database.py`（root:root 0600，无 ACL），核对未变的 `database.sql` 和 `database.baseline`。在受信源码和安装目录分别运行 `sha256sum database.py database.sql database.baseline`，与批准的同一发布 SHA 逐项比较。应用入口和 JDBC 配置随新版 Java 镜像交付。核对 `C/database.cnf`、`J/java.env` 的现场值，不覆盖其他配置。回滚镜像不恢复外部配置，切换前核实回退版本的连接策略。

将同一发布提交的 `database.py`、`database.sql` 和 `database.baseline` 安装到 `C`，所有者为 root，禁止部署账号写入。三项文件的 SHA256 同时进入发布签名。另由 root 安装 `C/database.cnf`，权限 0600。该文件保存在服务器本地，详见[数据库准入与迁移流程](java-database-deployment-risk.md#数据库准入与迁移流程)。

## 四、公钥格式、受控入口及 sudoers

下列均为评审模板，尖括号内容无效。**只上传两份 Java 公钥**，通过可信管理通道交 root 校验并分别登记。不得修改 Python 密钥行、签名文件或 sudoers。

先核对 hit 的实际 AuthorizedKeysFile、StrictModes 和全部登录来源。确认新公钥未在任何位置重复授权，再由管理员独占编辑，在现有文件末尾单独追加以下一行，保留管理会话供验证。不得覆盖文件或对整个 hit 使用 Match User ForceCommand。[OpenSSH 公钥选项](https://man.openbsd.org/sshd#AUTHORIZED_KEYS_FILE_FORMAT)

```text
restrict,command="/opt/teaching-aid/java-backend/cd/receive" ssh-ed25519 <JAVA_LOGIN_PUBLIC_BASE64> java-login
```

Java 专属 `/opt/teaching-aid/java-backend/cd/allowed_signers` 仅含签名公钥。主体和 namespace 必须同时精确匹配。[OpenSSH 签名与验签格式](https://man.openbsd.org/ssh-keygen#ALLOWED_SIGNERS)

```text
java-deploy namespaces="teaching-aid-java-deploy" ssh-ed25519 <JAVA_SIGNING_PUBLIC_BASE64>
```

签名步骤通过标准输入执行 `ssh-keygen -Y sign -f "$SIGNING_KEY_FILE" -n teaching-aid-java-deploy < manifest.json > manifest.sig`。服务器在不可由登录账号改写的工作副本上执行以下验签，非零退出必须中止。

```bash
ssh-keygen -Y verify -f /opt/teaching-aid/java-backend/cd/allowed_signers \
  -I java-deploy -n teaching-aid-java-deploy -s manifest.sig < manifest.json
```

**最小 sudoers 候选**仅为 hit 增加固定入口和双参数免密规则。既有 sudo 组和 Python 权限仍生效。要求实际 sudo 实现支持参数正则，传统 sudo 自 1.9.10 起支持；其他实现另行验证。不支持时停止，禁止换成通配符。[sudoers 参数匹配](https://man7.org/linux/man-pages/man5/sudoers.5.html)

```sudoers
hit ALL=(root) NOPASSWD: NOSETENV: /opt/teaching-aid/java-backend/cd/deploy.sh ^[0-9a-f]{40}[[:blank:]]gha-[1-9][0-9]{0,19}-[1-9][0-9]{0,9}$
```

本规则仅拟安装在批准的目标主机。脚本还须复核准确参数个数、格式、调用者和路径；固定解释器、PATH、Docker socket、Compose 文件及项目，清除调用者的 Docker、Compose 和 shell 配置覆盖。不得授予 shell、任意 Docker、编辑器、复制命令、通用 sudo 或直接 socket 访问。[Docker 组具有 root 级权限](https://docs.docker.com/engine/install/linux-postinstall/)。本地传统 visudo 已解析最终候选文件，未检查目标机全局规则或生效权限。

### 受控安装与首装条件

- 安装来源固定为待发布提交的 [cd 目录](../../deploy/java-backend/cd/)和[生产模板](../../deploy/java-backend/compose.yaml)。核对每份文件 SHA256，不能使用工作区临时副本或本地 Compose。C/target 恰好两行，第一行 `teaching-aid-java`，第二行 `backend`。服务器需提供 /usr/bin/python3 3.11+、/usr/bin/ssh-keygen、/usr/bin/sudo、/usr/bin/docker、系统 Compose 插件（支持 raw env_file）、本机 Docker socket 与支持离线按摘要定位的镜像存储。确认 linux/amd64、空闲磁盘、持久化、10001 映射与日志轮转。
- root 核对 sshd 有效配置、shell 启动文件、AcceptEnv、PermitUserEnvironment 和其他公钥来源。若 Java 密钥可绕过固定入口、存在未受信启动脚本或环境注入，停止验收。仅在 Java 公钥行使用 restrict 和 command，保留 Python 与管理入口。
- 按[协议](java-cd-protocol.md)限制单次请求。sudoers 仅采用[同版文件](../../deploy/java-backend/cd/java.sudoers)，先 visudo -cf 校验候选，再核对全局策略和 sudo -l -U hit。部署入口不读取用户指定的路径。root 加载项目代码前，`deploy.sh` 与 `engine.py` 会先后以纯标准库检查安装链、受信代码/配置、可选状态文件、`consumed/`、`incoming`（属主必须为 `hit`、精确 0700、无扩展 ACL）与业务 `data`/`logs` 边界；`C` 下不得存在 `__pycache__`、`.pyc`、额外 `.py` 或未知顶层条目，受信文件不得有组/其他写、硬链接或扩展 ACL。按表预建 root:root 0700 的 C/consumed；不要预先创建空 image.env、pending.json、消费记录或 `authorization.json`（默认关闭）。
- 核实外部网络 teaching-aid-ai 和[独立 Redis 网络](#独立-redis-网络)均已就绪。Python 加网需另行评审，禁止顺带执行。核对 127.0.0.1:18001 未占用、现有数据库地址和 Redis 隔离。完成[数据库签核](java-database-deployment-risk.md)后才可批准首装。
- 首次发布须确认无同名容器、无现有版本、无未决事务。root 在开启 JAVA_CD_ENABLED 前将从可信 publish 记录核验的单行 `<40位SHA> sha256:<64位摘要>` 写入 C/bootstrap.sha，仅对此组合生效。首装事务先持久化 `pending.json` 再删除 `bootstrap.sha`；进入切换前消耗授权，失败或恢复后不得自动重用，须重新检查现场并另行审批，禁止自动接管现有实例或伪造健康基线。
- 服务器端授权与 GitHub `JAVA_CD_ENABLED` 必须同时为真才允许新部署。批准放行后由 root 按[运行手册](java-cd-operations.md#服务器端部署授权启停与紧急停止)启用 `C/authorization.json`，并确认仓库变量与分支策略生效；紧急停止时先关闭服务器授权再关闭仓库变量。撤销只在下个服务器检查点生效，不终止已执行中的 Docker 命令，也不阻止已开始事务的恢复/回滚。

### 独立 Redis 网络

由管理员在授权窗口核验已有资源。以下命令只展示网络成员、端口和文件摘要，不打印环境内容。

```bash
docker network inspect teaching-aid-ai teaching-aid-java-redis --format '{{.Name}} {{range .Containers}}{{.Name}} {{end}}'
docker port teaching-aid-redis
```

- Redis 应在 `teaching-aid-java-redis`，可通过 `teaching-aid-redis` 解析，端口映射输出应为空。确认无同名 DNS 别名。网络不存在或成员不符时先停止，不创建第二个 Redis，不把 Python 加入 Redis 网络。
- 核对 `J/java.env` 中 `REDIS_HOST=teaching-aid-redis`、`REDIS_PORT=6379`、分配的 `REDIS_DB` 和已配置的 `REDIS_PWD`。密码仅在 root 管理的 0600 文件中维护，不放入 Compose 或命令行。
- 关闭部署授权，确认无未决事务后，在 C 外备份现有模板。将批准发布 SHA 的 `deploy/java-backend/compose.yaml` 原样安装为 `C/compose.yaml` 和 `C/release-compose.yaml`（root:root 0600）。分别与发布源文件核对 SHA256。签名清单绑定批准模板摘要，生效模板也必须完全一致。禁止手工追加网络或只替换一份。镜像回滚仍使用当前安装模板及外部网络，确认旧版也能使用同一 Redis 配置。
- 经签名流程部署后，用下列命令检查 Java 同时连接项目默认网络、AI 网络和 Redis 网络，DNS 可解析且就绪探针为 UP。容器已存在时仅替换文件不会改变其网络，应由部署流程完成容器更新。

```bash
cd /opt/teaching-aid/java-backend/cd
sha256sum compose.yaml release-compose.yaml
docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}} {{end}}' teaching-aid-java-backend
docker exec teaching-aid-java-backend getent hosts teaching-aid-redis
curl -fsS --max-time 10 http://127.0.0.1:18001/actuator/health/readiness
```

## 五、Xshell 交接清单

以下只供后续授权窗口使用，本次未执行。先核对环境和操作员身份，任一前提不满足即停。

| 顺序 | 操作员 | 待办与停止条件 |
| --- | --- | --- |
| 1 | 管理员，经可信控制台 | 核对目标机、端口、已启用的主机公钥及指纹，通过独立渠道交付。Xshell 首次连接前核对指纹，变化时停止。不得仅凭网络扫描信任新密钥。 |
| 2 | hit，限已有授权 | 可在已授权会话执行下方只读盘点，记录可见的版本、属主、端口占用和权限不足项。若有明确批准的交接区，可转交两份公钥及指纹。不得代建目录、改 SSH 文件、打开环境文件、提权或试部署。 |
| 3 | root | 核实 hit 的 UID、家目录与 Shell、专用组、sshd 有效配置、ACL、sudo 实现和现有授权。确认非提权 hit 及其他用户无法替换 Java 路径。若共用主机且其他账号拥有 Docker 或 root 能力，需接受该主机级信任边界或另选主机。 |
| 4 | root，脚本审核通过后 | 按表逐级建立缺失的 Java 专属目录，已有目录先比对。安装受控脚本、模板、环境文件和验签公钥。核实固定路径和权限后再登记受限登录公钥。不得覆盖既有文件或改变共享父目录。 |
| 5 | root，授权批准后 | 用 visudo 校验候选及完整配置。核对 Java 新增免密规则只匹配合法双参数，不授权 Python 入口、额外参数或任意 Docker。单独审查既有 Python 规则及 sudo 组权限。不得通过真实部署验证权限。 |
| 6 | GitHub 管理员与 Java 维护者 | 双人复核六项名称、环境隔离、分支限制、轮换和撤销流程。先在隔离环境测试错误签名、错误主体或 namespace、Python 签名、调包、重放、并发与回退。通过前不启用生产 CD。 |
| 7 | 管理员与 GitHub 管理员 | 首装版本核准后按运行手册原子启用 `C/authorization.json` 并确认 `JAVA_CD_ENABLED=true`；紧急停止先撤销服务器授权再关闭仓库变量。确认可信加载检查（属主/权限/符号链接/硬链接/ACL/字节码缓存/未知条目）通过；不得删除 `pending.json` 或 `consumed/` 解锁。 |

hit 后续可用的只读检查示例，不列出密钥或环境文件内容。

```bash
id
getent passwd hit
getent group hit
ssh -V
sudo -V
namei -l /opt/teaching-aid/java-backend/cd
stat -c '%U:%G %a %n' /opt /opt/teaching-aid /var/run/docker.sock
ss -ltn 'sport = :18001'
```

## 六、管理员签核前的未决事项

- [ ] 确认共享 hit 账号、同名私有组、主机隔离、SSH 地址端口、主机指纹、强制命令可行性及目标机 OpenSSH、sudo、Docker Compose 版本。
- [ ] 确认两份 Java 公钥指纹、密钥托管和轮换责任人，核对 java-production 的分支与代码审核策略、Secrets 作用域、GHCR 读取权限和 Runner 到服务器的网络路径。
- [ ] 按最终提交逐项核对文件流、参数、锁、路径、权限和 sudoers。确认现有服务、卷、备份、首装、回退和故障演练计划。
- [ ] 另行审核[迁移风险](java-migration-audit.md)、[本地定时任务副作用与存储路径](java-docker.md)。禁用 Liquibase 和 SnailJob 仍无法阻止应用内日志清理及公告任务。未经批准不连接生产库、不启动生产容器。

## 七、hit 首装命令（仅供授权窗口使用）

先由 root 检查。将客户端地址和主机名设为真实验收来源，逐一检查可能命中的 Match 规则。若 hit 私有组、UID、父目录、已有免密权限或登录路径不符合预期，停止。不得对现有安装执行首装命令。

```bash
id hit
sudo -l -U hit
sshd -t
sshd -T -C "user=hit,host=${CLIENT_HOST:?},addr=${CLIENT_IP:?}" |
  grep -E 'authorizedkeys|strictmodes|forcecommand|permituser|acceptenv'
namei -l /opt/teaching-aid
getfacl -p / /opt /opt/teaching-aid
docker compose version
```

从 root 控制的同版审核副本 deploy/java-backend 目录执行。另备 root 专属 /root/java-approved 目录，含已核验的 allowed_signers、java.env 和 database.cnf。不要从 hit 可写位置安装。以下 Bash 块不登记登录密钥，不启用授权。

```bash
(
set -eu
umask 077
J=/opt/teaching-aid/java-backend
C=$J/cd
S=/etc/sudoers.d/teaching-aid-java-cd
A=/root/java-approved
test "$(id -u)" = 0
test "$(id -u hit)" = 1002
test "$(id -gn hit)" = hit
test -d /opt/teaching-aid
test ! -e "$S" && test ! -L "$S" || exit 1
visudo -cf cd/java.sudoers
mkdir "$J"
chgrp hit "$J"
chmod 0750 "$J"
install -d -g hit -m 0750 "$C"
install -d -o hit -g hit -m 0700 "$C/incoming"
install -d -m 0700 "$C"/{backups,logs,releases,consumed}
install -d -o 10001 -g 10001 -m 0750 "$J"/{data,logs}
install -g hit -m 0750 cd/{receive,deploy.sh} "$C/"
install -g hit -m 0640 cd/{protocol,engine,image}.py "$C/"
install -m 0600 cd/database.{py,sql,baseline} compose.yaml "$A"/{database.cnf,allowed_signers} "$C/"
install -m 0600 compose.yaml "$C/release-compose.yaml"
install -m 0600 "$A/java.env" "$J/"
printf '%s\n' teaching-aid-java backend > "$C/target"
getfacl -Rp "$J"
install -m 0440 cd/java.sudoers "$S"
visudo -c
sudo -l -U hit
)
```

复核权限及 ACL 后，按第四节逐行登记 Java 登录公钥。仅当实际路径确认是 /home/hit/.ssh/authorized_keys 且已存在时，管理员可用受信编辑器打开 `/home/hit/.ssh/authorized_keys` 追加。检查原有行未改变，验证 Java 密钥不能执行 id 或建立转发，保留管理会话直至确认其他入口可用。不得在此次初始化创建 bootstrap.sha 或 authorization.json。

## HTTP 受控演示

**仅限隔离网络、合成数据和测试账号。禁止真实敏感数据、公网正式用户登录。** HTTP 允许链路上的人读取或修改页面、口令和令牌。登录公钥加密无法保证页面本身可信。管理员必须先限制 5005 的监听地址与访问来源，确认公网不可达，使用独立演示主机名、数据库、Redis 和令牌密钥。Cookie 不按端口隔离。无法限制访问则保持 HTTPS 并停止演示部署。

### 变更与发布顺序

1. 保持部署授权关闭，确认无 pending 事务。以 #27 为起点，只需由 root 更新 `C/engine.py`（root:hit 0640，无 ACL），备份放在 C 外。与批准 SHA 的代码核对 SHA256，签名清单自动绑定新摘要。首次安装仍按上文安装同一版所有文件。保留 MySQL 8.0.46 准入、原数据库文件、SSH、sudoers、签名及状态记录。
2. 在 `J/java.env` 中明确设置下列两行，替换成浏览器实际使用的小写 DNS 名或 IPv4 地址，禁止通配符、路径、结尾斜杠和查询串。不要改为 dev profile。Java 容器入口和 CD 都校验该组合。仅更改 URL 无法启用 HTTP。

   ```dotenv
   JAVA_DEPLOY_MODE=http-demo
   APPLICATION_URL=http://demo.internal:5005
   ```

3. 发布前配置 Vue 的两个公开仓库变量。`VUE_RELEASE_CLIENT_ID` 对应已启用的 PC/ACCOUNT、COOKIE 客户端，`VUE_LOGIN_PUBLIC_KEY` 为匹配 Java `FIELD_ENCRYPT_PRIVATE_KEY` 的 RSA 公钥（与 `FIELD_ENCRYPT_PUBLIC_KEY` 一致，单行 SPKI DER 的 Base64）。变量由构建步骤传入 `VITE_LOGIN_PUBLIC_KEY` 并纳入镜像配置摘要。不设置时沿用旧前端公钥，不能保证匹配现场。绝不把私钥传入 Vue。更改公钥须重建 Vue 镜像。
4. 复用项目 Nginx 原有 5005 server 及[现有路由](../../deploy/frontend/cd/gateway.locations.conf)，不要创建第二个监听或覆盖其他虚拟主机。检查 server_name 和来源限制，保留 Host（含端口）、X-Forwarded-Proto 以及浏览器 Origin，禁止伪造 Origin 或重写 Cookie。根路径到 `127.0.0.1:18002`，`/api/` 去前缀到 `127.0.0.1:18001/`。不公开 Actuator。若确需调整站点，由管理员先 `nginx -t` 再按现场方式重载。当前登录不使用 WebSocket。Java 的 `/websocket` 和 CORS、Cookie 共用 application.url 来源限制，现有网关没有 WebSocket Upgrade 路由，不应视为已支持 WebSocket 代理。
5. 分别核对 Java 自动部署和 Vue 审批部署的镜像与签名。切换前确认回退版本支持目标模式。旧版 Java 拒绝 HTTP 配置，不能依赖镜像回滚恢复外部 java.env。已上线 HTTPS 的站点不要直接就地降级。

### 验收与退出

- 从允许的客户端打开 5005，用临时账号登录。管理端调用 `/api/auth/login`，Access Token 由 Vue 按角色保存并作为 Bearer 发送。检查 `/api/auth/user/info`，点击“续期”调用 `/api/auth/refresh`，确认 Access Token 和 HttpOnly Cookie 均轮换。点击“退出”调用 `/api/auth/logout` 并确认 Cookie 到期、对应本地令牌删除。其他 Origin 的续期和退出应被拒绝。不要保存含令牌的截图或请求日志。
- 教师和学生分别用 `/api/edu/auth/` 和 `/api/edu/student/auth/` 下的 login、refresh 和 logout。使用当前有效的 Sa-Token 手动续期，不依赖管理端 Cookie。学生在个人空间操作。过期后需重新登录。
- 管理端演示 Cookie 为 `demo_refresh_token`，HttpOnly、SameSite=Lax、Path=/，无 Secure。默认或显式 `JAVA_DEPLOY_MODE=https` 必须配精确 HTTPS Origin，使用 `__Host-refresh_token`、Secure、HttpOnly、SameSite=Lax、Path=/。两种模式都保留来源校验。禁止通过客户端请求头切换模式。
- 演示结束撤销测试会话、关闭 5005 的 HTTP 入口，清理测试浏览器数据。正式上线使用独立 HTTPS 站点与凭据，恢复 HTTPS 配置并重建容器，重新执行登录、续期、跨站拒绝和退出验收。
