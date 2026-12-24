# Python 服务发布与部署

> 状态：工程配置已实现，生产待审核和验收 ｜ 更新：2026-12-10 ｜ 对象：仓库维护者与服务器管理员

## 自动部署链路

```mermaid
flowchart LR
    Main["主仓库 main 的 Python 相关更新或手动发布"] --> CI["Python service pytest"]
    CI --> Image["构建 linux/amd64 并发布 GHCR"]
    Image --> Runner["Actions Runner 按 SHA 拉取、压缩和签名"]
    Runner -->|SFTP 续传与 SSH| Server["服务器验证并导入镜像"]
    Server --> Compose["Compose 更新现有 Python 容器"]
    Compose --> Health["Docker healthy 且 /health HTTP 200"]
    Health -->|通过| State["原子记录已验证 SHA 和镜像 ID"]
    Health -->|失败| Restore["用本地上一版镜像恢复并重新探活"]
```

- [Python image](../../.github/workflows/python-image.yml) 在主仓库 `main` 的 Python 应用、测试、镜像输入、发布工作流、部署文件、版本检查或 .gitattributes 变化时，以及手动发布时复用 [Python service](../../.github/workflows/python-service.yml) 的锁定环境与 pytest，再发布完整 Git SHA 和 `latest`。镜像发布前的测试针对实际合入提交，PR 的测试检查继续独立运行。
- [Deploy Python](../../.github/workflows/deploy-python.yml) 只接受主仓库 `main` 上成功的 Python image 推送或手动发布。部署任务排队串行，服务器另用 `flock` 排斥自动与手动脚本同时更新。Runner 在准备前和切换前检查 `main`，跳过已被后续 Python 相关提交替代的构建。
- [候选检查](../../.github/scripts/check-version.sh) 在构建前、部署准备前及传输后获取完整 main 历史，要求候选属于 main，按第一父链检查后续相关改动。单独 Java、前端或普通文档提交不会淘汰排队中的 Python 镜像。fetch 或历史检查失败时停止。工作流使用不持久化凭据的 checkout，需保证 runner 可以读取 origin。调整构建上下文时同步更新 paths、检查脚本和测试。
- **启用前置条件**：签名清单新增 allowed-versions，包含候选及全部祖先 SHA。服务器在 flock 内验签后核对已有版本，拒绝覆盖更新或分叉的已部署版本。手动回退接口不变。维护者需在合入前协调暂停发布并审核同步服务器 cd/deploy.sh，确认当前版本属于 main 历史后再恢复。新旧上传格式不兼容，模板不匹配会安全中止。本次未操作服务器。
- Runner 用作业的 `GITHUB_TOKEN` 读取 GHCR，核对镜像中的 Git revision，按完整 SHA 导出 tar.gz，并签名归档、Compose 模板及脚本的 SHA-256 清单。镜像使用 SFTP 续传到当前尝试的 `.part` 文件，小文件使用 SCP。Runner 验证归档及元数据后通过同目录原子改名提交归档。服务器独立核验签名和哈希，检查 gzip 完整性后执行 `docker load`，并使用 `--pull never` 运行 Compose。服务器访问 GHCR 的 TLS 超时不影响这条部署路径。
- Runner 在 `RUNNER_TEMP` 下创建仅当前用户可访问的临时目录，写入私钥并用 `ssh-keygen -y` 无交互验证。写入时统一 CRLF 换行并去除开头的 UTF-8 BOM。签名使用从该私钥派生的公钥文件定位同一把私钥，SSH、SFTP 和 SCP 使用该私钥认证。密钥内容不进入日志，步骤退出时清理临时目录。
- 服务器按已批准的 Compose 项目和服务标签更新原容器，只覆盖镜像与拉取策略。容器名称为 `teaching-aid-python`，绑定 `127.0.0.1:18000:8000`，使用 `restart: unless-stopped` 和 `init: true`。[仓库 Compose 模板](../../deploy/python-service/compose.yaml)
- [部署脚本](../../deploy/python-service/deploy.sh) 从健康的现有容器初始化回滚版本，之后从 `cd/image.env` 读取最近一次验证的 SHA 和镜像 ID。两重健康检查通过后，以同一文件系统内的临时文件原子替换版本记录。失败时用本地原镜像重建、再次探活，并把失败退出码传给 Actions。镜像保留供后续回滚。单容器重建期间可能短暂中断。

## 首次配置

### 1. 核对 SSH 与 Docker 权限

由管理员在确认身份的服务器控制台读取启用的 SSH 主机公钥和指纹。下方使用 Ed25519 主机密钥，实际启用的算法以服务器配置为准。

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
sudo cat /etc/ssh/ssh_host_ed25519_key.pub
```

在可信客户端核对同一公钥的 SHA256 指纹。生成 known_hosts 时，用部署地址对应的 `[部署地址]:8848` 作为第一列，后续列填写已验证的密钥类型和 Base64 公钥。若从 `ssh-keyscan` 取得候选条目，先与可信指纹逐一比对，通过后再保存。Runner 启用 `StrictHostKeyChecking=yes`。

生成一对专用 Ed25519 部署密钥，用于无人值守 SSH 和归档签名。只将公钥加入 `hit` 的 `authorized_keys`，这条公钥可加 `restrict`，保留 SSH 命令和 SFTP，同时限用转发与 PTY。私钥使用无口令的专用密钥，并存入指定 GitHub Secret。切换密钥时同步更新服务器的 `authorized_keys` 与 `cd/allowed_signers`。

使用已核验的 known_hosts 和专用密钥从非交互 SSH 会话执行以下只读检查。以 `docker info` 的退出码判断 `hit` 是否已经能访问系统 Docker socket。

```bash
ssh -p 8848 -i "$DEPLOY_KEY_FILE" -o IdentitiesOnly=yes -o BatchMode=yes \
  -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$VERIFIED_KNOWN_HOSTS" \
  "hit@$DEPLOY_HOST" 'id; docker compose version; docker --host unix:///var/run/docker.sock info >/dev/null'
```

如果直接检查成功，脚本可用 `hit` 已有权限运行。否则由管理员安装下节的受控入口，只为该入口配置非交互 sudo。Docker socket 和 docker 组具有 root 级能力，范围大于该部署任务。[Docker Linux 权限说明](https://docs.docker.com/engine/install/linux-postinstall/)

### 2. 安装受控入口并登记现有服务

管理员先从当前健康容器读取实际的 Compose 标签、项目目录、配置文件来源和运行版本。下列命令在管理员会话中执行。

```bash
sudo docker inspect --format '{{.Config.Image}} / {{.Image}} / {{.State.Health.Status}}' teaching-aid-python
sudo docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' teaching-aid-python
sudo docker inspect --format '{{index .Config.Labels "com.docker.compose.service"}}' teaching-aid-python
sudo docker inspect --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' teaching-aid-python
sudo docker inspect --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}' teaching-aid-python
curl --noproxy '*' --fail http://127.0.0.1:18000/health
```

在 `/opt/teaching-aid/python-service/cd` 安装以下文件。若采用 sudo，`cd`、其父级路径、运行配置及其引用的文件均须由管理员控制，确保 `hit` 无法替换这些文件或路径。只有 `incoming/` 需要 `hit` 可写。可用 `namei -l` 和 ACL 检查每级路径。若直接使用已有 Docker 权限，确保 `hit` 能运行脚本、读取配置并写入 `cd` 的锁和版本记录。

| 路径 | 安装内容 |
| --- | --- |
| `cd/deploy.sh` | 本次审核通过的脚本，保留执行权限 |
| `cd/release-compose.yaml` | 本次审核通过的仓库 Compose 模板原件 |
| `cd/compose.yaml` | 现有生效 Compose 配置的审核副本，保留原服务键、参数、环境与挂载。核对项目目录、相对路径和多个 Compose 文件叠加的效果。与仓库模板完全一致时，可用同一模板安装此文件 |
| `cd/compose.env` | 用于 Compose 变量插值的现有配置副本，按需要创建并限制读取权限 |
| `cd/target` | 两行纯文本，第一行为当前容器的 Compose 项目名，第二行为服务名 |
| `cd/allowed_signers` | 一行 `python-deploy namespaces="teaching-aid-python-deploy" ssh-ed25519 <部署公钥Base64>` |
| `cd/incoming/` | 归档暂存目录，建议权限 0700、属主 `hit` |

首次安装时保留原有 Compose、运行环境及容器，由脚本按当前健康容器生成 `cd/image.env`。若现有容器缺少 Compose 标签，或实际项目目录与约定目录不同，先由管理员核对接管方案。每次变更仓库部署脚本或模板时，先同步审核过的 `cd/deploy.sh` 和 `cd/release-compose.yaml`，再运行该提交的部署。

若需要受控 sudo，由管理员用 `visudo -f /etc/sudoers.d/teaching-aid-python-cd` 安装该规则。

```sudoers
hit ALL=(root) NOPASSWD: NOSETENV: /opt/teaching-aid/python-service/cd/deploy.sh ^[0-9a-f]{40}[[:blank:]]gha-[0-9]+-[0-9]+$
```

此规则要求支持参数正则的 sudoers。将 `TARGET_SHA` 设为完整提交 SHA，以 `hit` 运行 `sudo -n -l /opt/teaching-aid/python-service/cd/deploy.sh "$TARGET_SHA" gha-1-1` 可查看授权。受控入口以调用者身份读取暂存文件，核对 Runner 签名和服务器上的已审核版本，再用 Docker 权限执行。sudo 密码及通用 Docker 或 sudo 权限无需交给 Runner。[Ubuntu 24.04 sudoers 手册](https://manpages.ubuntu.com/manpages/noble/man5/sudoers.5.html)

### 3. 配置 GitHub 生产环境

1. 在仓库 **Settings → Environments → New environment** 输入 `python-production`，点击 **Configure environment**。
2. 在 **Deployment branches and tags** 选择 **Selected branches and tags**。点击 **Add deployment branch or tag rule**，选择 **Branch**，填写 `main` 并保存。保留这一条规则，部署权限即限定为 `main` 分支。首次上线需要人工确认时，可在该环境配置 **Required reviewers**。[GitHub 环境配置](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
3. 在同一环境页面的 **Environment secrets** 中逐项点击 **Add Secret**，填写下表的名称和值。检查仓库 **Settings → Secrets and variables → Actions**，并核对组织级 Secrets 是否向本仓库开放同名项。生产凭据只保存在 `python-production`。部署前的独立作业会在环境外检查五个名称是否可用，只把布尔结果传给检查脚本。若发现任何同名的仓库级或组织级 Secret，部署会在取用生产凭据前停止。[GitHub Secrets 作用域](https://docs.github.com/en/actions/reference/security/secrets)
4. 在仓库 **Settings → Branches → Add branch protection rule** 为 `main` 配置规则。启用 **Require a pull request before merging** 和 **Require status checks to pass before merging**，选择已有的 `Python service tests` 检查并保存。如果仓库已通过分支保护或 Ruleset 实施相同要求，核对现有规则即可。[GitHub 分支保护配置](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule)

| Secret | 内容 |
| --- | --- |
| `DEPLOY_HOST` | 服务器 DNS 名称或 IP，使用已核验 known_hosts 中对应的地址 |
| `DEPLOY_PORT` | `8848` |
| `DEPLOY_USER` | `hit` |
| `DEPLOY_SSH_PRIVATE_KEY` | 无口令的专用部署私钥全文，包含原始换行和头尾行 |
| `DEPLOY_KNOWN_HOSTS` | 经过指纹核验的完整 known_hosts 条目 |

如 GHCR 包单独管理访问权限，在 **Package settings → Manage Actions access** 为该仓库保留发布写权限，并核对部署作业使用 GitHub 自动提供的 `GITHUB_TOKEN` 能按 SHA 拉取镜像。服务器 SSH 入口需要 GitHub-hosted Runner 可达。审核通过并完成首次配置后再启用生产 Secrets。

## 手动发布、部署及回滚

- 手动部署当前 `main`，在 **Actions → Python image → Run workflow** 选择 `main`。pytest 和发布成功后会触发 **Deploy Python**。重试当前 `main` 的 **Deploy Python** 时，选择 **Re-run all jobs**，让凭据作用域检查与部署在同一次尝试中执行。[GitHub 重跑工作流](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)

经管理员批准，可在服务器用已导入的完整 SHA 手动换版或回滚。将 `TARGET_SHA` 设为目标 SHA，并使用与自动部署相同的执行身份。脚本以执行者身份原子替换 `cd/image.env`，该文件的默认权限为 `0600`。直接 Docker 模式若用 root 回滚，下一次以 `hit` 自动部署时将无法读取版本记录。两种模式都使用同一把锁、同一份 Compose 和两重健康检查。若要在观察期内固定回滚版本，可先在 GitHub 暂停 **Deploy Python**。

**直接 Docker 模式。** 自动部署以 `hit` 运行，手动操作也在 `hit` 的会话中执行。管理员从自己的会话操作时，可用 `sudo -u hit -- "$cd_dir/deploy.sh" "$TARGET_SHA"` 以同一身份运行脚本。

```bash
cd_dir=/opt/teaching-aid/python-service/cd
docker --host unix:///var/run/docker.sock image inspect "ghcr.io/nanxun00/teaching-aid-python:$TARGET_SHA"
"$cd_dir/deploy.sh" "$TARGET_SHA"
```

**受控 sudo 模式。** 自动部署通过受控入口以 root 运行。手动回滚由有相应 sudo 权限的管理员在交互会话中执行。给 `hit` 的非交互规则仅授权带上传目录参数的自动部署，单参数回滚使用管理员权限。

```bash
cd_dir=/opt/teaching-aid/python-service/cd
sudo docker --host unix:///var/run/docker.sock image inspect "ghcr.io/nanxun00/teaching-aid-python:$TARGET_SHA"
sudo "$cd_dir/deploy.sh" "$TARGET_SHA"
```

换版后，确认容器镜像和健康状态，再核对宿主 HTTP 响应。

```bash
sudo docker inspect --format '{{.Config.Image}} / {{.State.Health.Status}}' teaching-aid-python
curl --noproxy '*' --fail http://127.0.0.1:18000/health
curl --noproxy '*' --fail http://127.0.0.1:18000/api/v1/info
```

## 常见故障

| 现象 | 排查 |
| --- | --- |
| pytest 或镜像发布失败 | 查看 **Python image** 的 tests 和 publish 作业。发布失败时部署作业会跳过 |
| **Check production SSH secret scope** 失败 | 检查五个生产凭据是否有仓库级或对本仓库开放的组织级同名项。将这些名称限定在 `python-production` 的 **Environment secrets** |
| `DEPLOY_SSH_PRIVATE_KEY must contain a valid, unencrypted SSH private key` | SSH 连接前的私钥解析失败。核对 Secret 来自完整的无口令私钥文件，保留真实换行并避免把密钥打印到日志 |
| SSH 超时、主机密钥验证失败 | 核对 Runner 到 8848 的可达性、地址格式与指纹。主机密钥轮换后重新核验并更新 Secret |
| `Docker is unavailable` 或 `sudo: a password is required` | 以 `hit` 重做非交互 Docker 检查与 `sudo -n -l`。确认受控命令路径和参数规则 |
| 签名、校验和或模板不匹配 | 核对签名公钥、上传完整性、空间，以及服务器上审核过的模板与脚本是否和本次提交逐字节一致 |
| Compose 配置验证失败 | 核对当前 Compose 项目与服务标签、配置副本、插值环境、容器名及回环绑定。避免在 Actions 日志公开完整配置 |
| 候选失败，日志含 `Rollback verified` | 查看原失败原因。旧版本已恢复，Workflow 保持失败状态 |
| 回滚失败或部署进程被强制终止 | 对照 `cd/image.env`、本地镜像 ID 和容器状态，由管理员重跑上一已验证 SHA 并检查两重健康。保留相关镜像及日志 |
| SFTP 上传中断且暂存目录仍在 | 在同一次运行尝试中，Runner 核对残片前缀 SHA256 后从对应偏移继续。任务结束后若有残留，按日志中的任务号核对，待管理员批准后清理。部署前为压缩包、脚本私有副本及 Docker 镜像预留磁盘空间 |
| 日志出现 `Python deployment UNKNOWN` | 记录 Run ID、Attempt ID 和 SHA。保留暂存文件，先核对服务器部署锁、容器健康和版本记录，再决定是否另发部署 |

续传最多四次尝试，退避 5、10、15 秒。只有当前 Runner 成功认领的 Run/Attempt 目录会用于续传。损坏或超长残片最多重建一次。归档改名需要目标机 Linux 文件系统支持 `renameat2(RENAME_NOREPLACE)`，不支持时交付失败。改名响应丢失时检查正式归档的长度、哈希及 `.part` 是否已消失。发布前仍复核候选 SHA，部署入口只调用一次。

上传命令受同一总预算约束，外层生产工作流仍为 30 分钟。隔离测试可通过 `PYTHON_UPLOAD_BUDGET_SECONDS` 设置较短的值，也可用 1200 秒验证拟议的 20 分钟预算。

在 Linux 的仓库根目录运行 `bash .github/scripts/test-deploy-python.sh` 可离线验证 Runner 的签名、命令、故障分支及部署调用次数。测试生成临时密钥并替代 SSH、SFTP、SCP 和 Git 网络调用。`Python service` 工作流也运行这一检查。

在隔离 Linux 环境中，安装 OpenSSH 客户端、`sshd` 和 `sftp-server` 后运行 `python3 .github/scripts/test-deploy-python-sftp.py`。测试只监听回环地址并生成临时身份。它用约 275 MB 的随机数据测试正常上传，拒绝错误主机密钥，在约 65,280,000 字节处重置 TCP，并用真实 SFTP 服务端的写入偏移和最终 SHA256 验证续传。若使用解包的 OpenSSH，可通过 `--sshd`、`--sftp-server`、`--sshd-session` 和 `--sshd-auth` 指定二进制路径。该入口验证实际 SFTP 协议，Runner 调用顺序由前述离线测试覆盖。

### Runner 和部署脚本的隔离联调

以普通用户在本地隔离 Linux 运行 `python3.12 -B .github/scripts/test-deploy-python-e2e.py`。需要 Python 3.11 以上、Git、GNU coreutils、OpenSSH 客户端与服务端、可执行的临时文件系统以及约 1.5 GiB 空间。默认用 `/var/tmp`，可通过 `--scratch` 选择另一块本地测试文件系统。用 `--help` 查看解包的 OpenSSH 二进制路径选项。夹具创建临时密钥、独立 Git 历史、仅允许本地 file 协议的 origin 和回环 sshd。无需传入工作流凭据。

测试工作副本只替换 Runner 中的暂存根路径。真实 SFTP 上传镜像，现代 SCP 上传其余五个文件，生产候选检查脚本从夹具的 Git 历史复核候选。ForceCommand 检查 `sudo -n` 请求的固定脚本路径、SHA 和任务号，并以测试用户调用仓库已审核的 deploy.sh 副本。未经批准的签名和进入入口前被改写的归档由原部署脚本拒绝。测试用封闭 PATH 中的本地替身提供 Docker 和 HTTP 状态，无需连接 Docker socket。测试按事件断言调用次数、实际 flock、版本祖先、验签、文件校验、版本记录、健康失败回滚及回执丢失后的 UNKNOWN。临时目录在结束时销毁。

该测试覆盖普通用户执行路径。系统 sudo 授权、root 以 SUDO_USER 身份复制文件的路径、真实 Docker/Compose、服务健康和跨网性能需要在预先配置好的授权环境另行验证。遇到清理告警应保留原退出码；收到 UNKNOWN 时先查版本记录再人工决定下一步。
