# Java CD 运行与恢复手册

> 2026-12-27 · 运行前核对[初始化清单](java-server-bootstrap.md)、[安全边界](java-cd-security.md)与[数据库审批](java-database-deployment-risk.md)。下列服务器步骤须另行授权。

生产 SSH 用户固定为 hit。按[初始化清单](java-server-bootstrap.md)核查 UID、组和全部 sudo 规则。Java 密钥只执行 receive，接收器使用 `sudo -k -n` 忽略缓存凭据并禁止交互，root 入口复核 SUDO_USER。不要对整个 hit 账号设置 ForceCommand。撤销 Java 登录权限时只撤销该公钥，保留 Python 和管理入口。切换版本时须同步安装同版签名校验范围内的代码。

## 首次部署

1. 合并前将**仓库**变量 `JAVA_CD_ENABLED` 设为 `false`，确认没有在途交付，暂缓其他 Java 合并。管理员配置 java-production 仅允许 Branch main，不设置人工审批。保持服务器授权关闭。
2. 合并后等待新的 **main push** 的 Java image 完成 publish，确认 check-java-scope 和 deploy 跳过。核对该次 publish 的 linux/amd64、完整提交 SHA 及 GHCR manifest digest。不要使用 PR SHA、旧版本、latest 或 config digest。
3. 仅限首次安装。先复核服务器安装文件、数据库准入准备和备份。管理员在可信控制台执行以下命令，按提示粘贴核验值。任一步失败立即停止，已有授权或状态必须人工检查，不得覆盖。

```bash
sudo bash -euo pipefail <<'ROOT'
cd /opt/teaching-aid/java-backend/cd
for file in pending.json image.env backups/image.env bootstrap.sha; do
  [[ ! -e "$file" && ! -L "$file" ]]
done
existing=$(docker ps -a --filter 'name=^/teaching-aid-java-backend$' -q)
[[ -z "$existing" ]]
read -r -p 'Git SHA: ' sha </dev/tty
read -r -p 'GHCR digest: ' digest </dev/tty
[[ "$sha" =~ ^[0-9a-f]{40}$ && "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
umask 077
set -C
printf '%s %s\n' "$sha" "$digest" > bootstrap.sha
sync
stat -c '%U:%G %a %h %n' bootstrap.sha
cat bootstrap.sha
ROOT
```

4. 核对输出为 root:root、0600、单硬链接、无扩展 ACL，且内容与该次发布一致。按下文仅执行“启用”和“只读核对”段。最后将仓库变量 `JAVA_CD_ENABLED` 设为 `true`。
5. 在**同一次 main push** 上选择 **Re-run all jobs**。开关变更本身不触发部署。重跑会复核本次运行的首次发布记录和 GHCR 摘要，复用原版本。不要新推提交或点 Run workflow。若已出现更新的 Java 版本，停止并重新核准首装。核对 release 回执、容器健康及 image.env，成功后不再创建 bootstrap.sha。

## 交付操作

1. 管理员核对已安装脚本和批准模板、主机公钥、外部网络、应用配置与磁盘。仅首次安装需要 bootstrap.sha。后续版本须包含当前健康 SHA 的祖先证明。变更服务端脚本或模板时先独立审核、备份并安装同一提交的受信文件，确认旧版仍能按新配置启动。服务器端 `C/authorization.json` 初始不得创建（默认关闭），只在首装版本与现场核准后按下方“服务器端部署授权启停与紧急停止”启用；`C` 下不得有 `__pycache__`、`.pyc`、额外 `.py` 或未知顶层条目，受信文件/状态文件须满足 root 属主、非符号链接、硬链接 1、无扩展 ACL 与规定权限，否则入口在加载项目模块前拒绝。
2. 合并前审核更新范围、数据兼容、备份和变更窗口。主仓库 main 的 Java 变更在发布后自动交付，无需逐次人工部署审批。authorize 验证 java-production 存在且自定义策略仅允许 Branch main。环境策略不可读、版本过期、标识不一致时停止。release 作业在执行 prepare 前与交付前分别重查 `JAVA_CD_ENABLED=true`，`runner.py` 每次调用也校验该开关、仓库 ID、调用工作流、main 与发布输入；任一不满足即失败。
3. [部署入口](../../deploy/java-backend/cd/deploy.sh)先以清空环境的内联纯标准库 Python 校验固定路径链与受信代码/配置，再以 `-I -B` 启动[事务程序](../../deploy/java-backend/cd/engine.py)；`engine.py` 在导入本地模块前再用标准库 `installation()` 复查安装文件、状态文件、`consumed/`、`incoming` 与业务目录边界。随后在专用 deploy.lock 上非阻塞加锁，在 root 私有目录重新验签（签名 60 分钟有效、容忍 60 秒时钟偏差；repository_id、workflow run/attempt、target_id 须与服务器可信常量及请求一致）。存在 pending.json 时**先恢复事务并返回失败，不检查授权、不消费新请求**；否则锁内先拒绝 releases 或 consumed 中已存在的任务，再检查服务器端授权（缺失、关闭、非法或权限异常均拒绝），然后才在发起任何 Docker 操作前把 consumed/任务号 消费记录（临时文件 fsync、原子替换、目录 fsync）持久化到 root:root 0700 的 consumed/ 目录；记录写入失败或权限异常时立即停止部署。随后拒绝重复 SHA、分叉、异项目容器和不健康的旧版。核实 Docker Compose 解析后的生产配置。消费前、镜像导入前、导入后、候选容器启动前与健康检查后提交前分别复查服务器授权；签名有效期在验签时、导入前、导入后与候选容器启动前复查。加载时校验[发布摘要、配置摘要和本地镜像 ID](java-cd-protocol.md#离线镜像导入)，并核对有序层摘要。禁止现场构建、拉取或标签降级。
4. 保存 releases/任务号下的四个已验文件和 logs/任务号.json。image.env 与 backups/image.env 为 JSON 状态，包含版本和本地镜像 ID。切换前先原子持久化 pending.json（含旧版快照并 fsync 目录），随后才写 result 与删除首装 bootstrap.sha；成功/回滚/恢复删除 pending.json 时对目录 fsync。仅对 backend 执行 up --no-deps --no-build --pull never --force-recreate。全程不操作 Python。失败、回滚和恢复都不删除 consumed/ 记录。
5. 检查镜像引用与 ID、Compose 归属、运行状态、重启次数和 Docker healthy。Docker 存活检查启动宽限 90 秒，每 15 秒检查一次，超时 5 秒，重试三次。部署使用约 180 秒轮询窗口，单次调用可跨过截止时间。宿主机分别 GET `http://127.0.0.1:18001/actuator/health/liveness` 和 `/actuator/health/readiness`，均需 200 且 JSON 仅含 status=UP。前者仅看 livenessState，后者还要求 readinessState、db、redis。AI 不在其中。
6. 成功才原子写入健康状态、更新备份、记录上一版、清除事务并返回[精确回执](java-cd-protocol.md)。GitHub 必须同时取得零退出码和匹配回执。日志不得包含完整环境、令牌或凭据。

### 旧容器退出后的人工恢复

旧容器已退出且 image.env 存在时先停止排队交付。保留 image.env、backups/image.env、pending.json、consumed/、数据库、挂载和当前配置。存在 pending.json 时先走事务恢复。首次部署仅适用于没有当前记录和备份、没有同名容器且 bootstrap.sha 明确固定批准提交和镜像摘要的现场。禁止把故障版本当作首装处理。

由运维关闭 GitHub 入口并将服务器 authorization.json 原子设为仅含 `{"enabled":false}` 加 LF（root:root 0600），等在途任务退出。先按[安装手册](java-server-bootstrap.md)核验目录、清除已核准的多余 runner.py、核对现场版本及备份。在**升级前**从 root 专属审批副本使用与现场兼容的维护工具（管理工具和它导入的模块取自同一批准修复副本），独立核准旧发布的完整提交号、镜像 ID、签名记录、旧模板及镜像可用性。先调查退出原因，确认原配置和旧版支持当前 MySQL 地址、证书 SAN、信任库及库结构。旧版无法兼容时停止，另行审批配置恢复或兼容版本方案。

仅在运维明确同意重建已退出的旧 backend 容器后，由 root 执行以下命令。SRC 为批准的 deploy/java-backend 目录，两个参数来自独立的健康版本记录。命令会取得部署锁，要求当前及备份记录相同，校验 Compose 归属、退出状态、引用、本地镜像 ID、数据库只读准入，再以禁止拉取和构建的方式按原记录重建 backend。保留原始记录、持久化数据及配置。旧容器实例的本地可写层会被替换，事先保存所需诊断资料。

```bash
/usr/bin/python3 -IB "$SRC/admin.py" restore-exited "${APPROVED_COMMIT:?}" "${APPROVED_IMAGE_ID:?}"
```

失败时保持授权关闭，保留记录和日志。健康检查超时或重建失败后先检查实际容器状态，禁止自动重试或切换候选镜像。成功须再次确认 Docker healthy、重启数 0、liveness 与 readiness 均 UP。完成同版升级及双端 TLS 验收后再恢复授权和交付。正常提交和失败回滚仍由事务程序执行。

## 服务器端部署授权启停与紧急停止

服务器端授权独立于 GitHub 仓库变量 `JAVA_CD_ENABLED`，文件为 `/opt/teaching-aid/java-backend/cd/authorization.json`（root:root 0600）。默认不存在即关闭；必须同时满足 `JAVA_CD_ENABLED=true` 与服务器端 `{"enabled":true}` 才允许新部署。以下命令由 root 在可信控制台执行，写入同目录临时文件后原子替换并 `sync`（`.authorization.*` 临时名在受信清单允许范围内；残留时下次正常替换清理）。

```bash
cd /opt/teaching-aid/java-backend/cd

# 启用（仅在代码审核、版本复核、服务器现场核对全部通过后）
umask 077
tmp="$(mktemp .authorization.XXXXXX)"
printf '{"enabled":true}\n' > "$tmp"
chown root:root "$tmp"
chmod 600 "$tmp"
mv -f "$tmp" authorization.json
sync

# 只读核对（不读取、不输出任何 Secret）
stat -c '%U:%G %a %h %n' authorization.json
python3 -I -B -c 'import json, pathlib; p = pathlib.Path("/opt/teaching-aid/java-backend/cd/authorization.json"); print(json.loads(p.read_bytes()))'
```

仅在撤销授权时执行以下命令。

```bash
cd /opt/teaching-aid/java-backend/cd
umask 077
# 撤销 / 紧急停止：原子写为关闭（或删除文件）；同时关闭 GitHub 仓库变量 JAVA_CD_ENABLED
tmp="$(mktemp .authorization.XXXXXX)"
printf '{"enabled":false}\n' > "$tmp"
chown root:root "$tmp"
chmod 600 "$tmp"
mv -f "$tmp" authorization.json
sync
# 也可直接 rm -f authorization.json（缺失即关闭）；随后 sync
```

生效边界：

- 撤销在**下一个服务器检查点**生效：新任务在消费记录写入前、镜像导入前、导入后、候选容器启动前、Docker 健康检查后提交前分别检查授权；已开始的事务在健康检查后提交前被撤销时按回滚路径恢复旧版并记录 `rolled_back`；签名有效期在验签时、导入前、导入后与候选容器启动前复查。
- 已经在执行的 `docker` 命令（`image load`、`compose up`、健康探针轮询）不会被打断；撤销若发生在健康检查后的最后一次检查之后，事务可能继续完成提交；一旦 `image.env` 原子提交，该次事务视为已提交完成，不回滚已写入的健康版本，但后续任务仍被拒绝。
- 撤销**不阻止** `pending.json` 已存在事务的恢复与回滚：恢复只依据磁盘事务状态，不检查授权开关或原签名有效期；触发恢复的新请求不被消费，恢复完成后返回失败。
- 紧急停止应先同时撤销服务器授权并关闭 `JAVA_CD_ENABLED`，再核对 `pending.json`、`image.env`、容器与日志；不得删除 `consumed/`、`pending.json` 或伪造回执。

## 失败与中断

| 现场 | 操作 |
| --- | --- |
| 可信加载、验签、身份、授权、归属、锁、消费记录、导入或配置失败 | 未进入切换，检查 Actions 失败步骤、受信文件属主/权限/符号链接/硬链接/ACL、`__pycache__` 与未知顶层条目、登记公钥、`authorization.json`、consumed/ 权限和磁盘。授权缺失/关闭/非法时不消费、不执行 Docker 导入与启动；消费记录写入失败时不会执行任何 Docker 操作；已写入的记录即使后续失败也保留。导入失败可能遗留本地镜像。不要删除锁文件、consumed/ 记录或覆盖状态 |
| rolled_back | 候选启动失败、异常重启、unhealthy 或探针超时后，按旧版摘要重建并复验。此次任务仍失败。先排查配置和依赖，再核准重试 |
| bootstrap_failed | 无健康上版，移除本次首装容器并消费 `bootstrap.sha`，保留证据。修复后须重新批准首装，不自动创建基线 |
| rollback_failed 或 pending.json 存在 | 暂停队列。root 核对日志、旧镜像、本机数据和端口。修复根因后，下一个有效签名请求先恢复事务并返回失败（恢复不要求原任务签名仍有效，也不要求服务器授权仍开启；不会撤销其消费记录；触发恢复的新请求不被消费），另行复核再提交。若已持久提交新版本则重新验证并补写记录。不得用删除 pending、删除 consumed/ 记录或伪造回执解锁 |
| image.env 缺失 | 只在备份可解析、运行容器身份及探针符合时恢复。损坏、冲突或旧镜像缺失需人工核对。不要用 latest 重建 |
| SSH 中断或回执不明 | 先按 deployment_id 核对服务器状态，避免重复发布。SIGKILL、断电和磁盘满可能需要人工清理暂存区，须确认锁和活动进程。不可假设已回滚 |

回滚复用现行配置和持久化目录，不恢复数据库、文件或外部效果。releases/ 与 consumed/ 中的已用任务证据用于防重放，回滚与恢复均不撤销；失败任务的重试必须来自新的运行或运行尝试（新的 deployment_id）。Docker 导入后、pending.json 写入前中断可能留下已消费任务、空的 release 目录或本地镜像；首装事务在 journal 持久化后、候选启动前中断会由恢复删除残留 `bootstrap.sha` 并记录 `bootstrap_failed`，须人工核对后以新任务重试。硬中断可能在状态目录留下未完成的 `.atomic.*` 文件。仅允许 root 单链接、普通文件、0600 且无 ACL 的此类暂存文件留存，恢复只读取正式事务记录；由管理员在无活动部署时归档或清理。容量治理需单独批准，并保留当前版本、旧版、待恢复事务、消费记录及审计证据。

### 收包完成后出现 `ValueError [transaction]`

`transaction` 是 [engine.py](../../deploy/java-backend/cd/engine.py) 对未标记阶段异常的默认值。诊断补丁在此类错误后附加受信模块的文件名、函数名和行号。用**实际安装版本**定位最后一个调用点。输出省略通用 `require`、源码、路径、变量和原始异常文本。旧日志无法补回这些位置。

先按 run 和 attempt 确定任务号。核对当时是否有旧 pending 触发恢复。在没有旧事务且消费记录完整保留时，缺少该任务的 consumed 表示尚未完成消费。此时无需调试 Docker 或更换运行容器。由获授权管理员在可信控制台按以下顺序只读取证。

1. 对照**失败运行的提交**逐字节核对受信文件。以下沿用[安装手册](java-server-bootstrap.md)中的批准源目录 SRC 和安装目录 C。只输出差异文件名，任何读取错误同样需要核实。

   ```bash
   : "${SRC:?}" "${C:?}"
   for f in deploy.sh engine.py protocol.py image.py receive database.py database.sql database.baseline; do
     cmp -s "$SRC/cd/$f" "$C/$f" || printf 'check %s\n' "$f"
   done
   for f in release-compose.yaml compose.yaml; do
     cmp -s "$SRC/compose.yaml" "$C/$f" || printf 'check %s\n' "$f"
   done
   ```

2. 核对同号 releases 和 consumed、授权文件的属主、0600、单链接和无 ACL。运行 `printf '{"enabled":true}\n' | cmp - "$C/authorization.json"` 检查精确内容。仅解析 JSON 会漏掉空格和末尾换行的差异。
3. 核对 image.env 的合法任务号、健康结果、两个摘要和旧提交。主记录缺失时才读取备份。用完整仓库的 `git rev-list <候选提交>` 核对首行和旧提交所在行。不要改写版本记录或创建首装许可来绕过失败。再核对签发时间、时钟偏差与身份信息。
4. 只修复已确认的差异。升级受信代码须按安装手册停用双端授权、排空任务、持锁备份并安装与待发提交一致的全套文件。诊断补丁也改变签名绑定的摘要，不能与旧工作流混用。复核后在授权窗口使用新 attempt 或新运行，检查回执、消费记录、日志、双份健康版本、探针及 pending 清理结果。

#### 2026-12-27 本地复验

[失败作业](https://github.com/nanxun00/TeachingAidSystem/actions/runs/51973584380/job/160712477368) 对应 `7901da6`。四帧校验成功，allowed-versions 为 7421 字节，与该提交的 181 行历史长度相同，旧版 `b20f7f3` 在本地第 42 行。长度无法证明内容相同。使用临时签名包和模拟 Docker，在原版代码上分别替换安装目录中的 engine.py 为 `e02dcdb` 版本、改变授权空格、改变版本结果或使用非祖先，均复现同一错误和无记录现象。坏签名对照产生 CalledProcessError。原版单测 140 项通过，补丁后 143 项通过。未连接生产，具体拒绝条件待现场证据确认。

## 离线导入故障与升级

- Docker 29.1.3 传统 overlay2 不接受只有 OCI 索引的归档。即使导入成功，离线加载的 RepoDigests 也可能为空。不要切换共享 Docker 后端，不要通过拉取或改标签修复。
- 升级前关闭 Java CD 和服务器授权，确认无在途交付或未决事务。管理员在受信目录外备份，按[统一安装清单](java-server-bootstrap.md#统一安装清单)安装全部同版程序与模板。核对属主、权限、ACL 和文件摘要。Runner 端的 runner.py 不安装到服务器。无需在 java.env 中配置 JAVA_IMAGE_REF。
- 失败日志中 compose-config、database-admission、oci-archive、image-load、image-inspect、container-start、health-check 分别定位配置、准入、归档、加载、镜像查询与校验、启动、探针。回退阶段另标 rollback-start 或 rollback-health。事务前失败可能只有 Actions stderr 和 consumed 记录。保留消费记录，禁止重放。首装按新 main 发布重新核准 bootstrap.sha，不复用旧任务。
- 独立复验使用两台临时 Docker 29.1.3 DinD 测试实例，分别使用传统 overlay2 和 containerd。仅在可销毁的本地测试环境运行，镜像为 docker:29.1.3-dind、网络 none、无宿主目录绑定，外层需有静态编译工具链。对各实例运行 `JAVA_TEST_DIND=<容器ID> python3 -B deploy/java-backend/tests/image_import.py`。结束后移除测试实例及其专属匿名卷。

## 本地复验

### 候选版本 JDBC TLS 验收清单

在独立、可销毁的 Linux amd64 Docker 主机运行下方命令。冒烟测试使用 Docker Compose 2.30+、本机 Docker socket、OpenSSL、JDK 17+ 的 javac、curl 和 Python 3.11+。需要 18001 端口和可用的 MySQL、Redis 镜像。使用空白测试目录和夹具，禁止挂载现场 java.env、CA 私钥或生产卷。构建镜像后先执行 smoke-java.sh，通过后运行 integration.py。

- [ ] 核对候选镜像摘要和 Connector/J 版本，确认没有自动迁移。测试信任库由候选 JRE 的 keytool 创建，证书只包含 DNS SAN `mysql`。
- [ ] 在独立 MySQL 上用应用夹具账号验证受信 CA、匹配 SAN、会话加密和七个空视图的只读访问。错误 CA 要求证书链校验失败，错误 SAN 要求主机身份失败，网络超时、认证失败均不算通过。
- [ ] `http-demo` 使用原有 HTTP、Cookie 行为。检查真实应用连接池的 TLS、liveness、readiness、Redis 故障恢复和正常退出。
- [ ] 检查隔离部署、回退与清理。检查 `cd/database.py` 的真实准入另需隔离 MySQL 8.0.46、受信 CA、有匹配 SAN 的证书、独立只读账号和同版完整迁移历史。空视图和临时迁移测试不能替代完整准入。
- [ ] 记录发布提交、镜像摘要、测试结果、各依赖版本和回退证据，交负责人审查。测试失败或未执行时保持部署关闭。

从仓库根在独立 Linux Docker 测试主机运行。需 Python 3.11+、OpenSSH、Bash、Docker Compose、支持 OCI 离线摘要的镜像存储、空闲 18001。路径单测另需 PyYAML。预备 mysql:8.0.46、redis:7-alpine、python:3.12-slim。SSH 测试构建阶段需 Debian 软件源，执行阶段无外部网络。

```bash
python3 -B -m unittest discover -s deploy/java-backend/tests -v
python3 -B deploy/java-backend/ci/test_publish.py
python3 -B deploy/java-backend/ci/test_paths.py
bash .github/scripts/test-version.sh
actionlint .github/workflows/java-*.yml .github/workflows/deploy-java.yml
bash deploy/java-backend/tests/ssh.sh
image="java-cd-test:$(openssl rand -hex 8)"
docker buildx build --platform linux/amd64 --load --provenance=false -f deploy/java-backend/Dockerfile -t "$image" .
bash .github/scripts/smoke-java.sh "$image"
python3 -B deploy/java-backend/tests/integration.py "$image" -v
docker image rm "$image"
```

[离线测试](../../deploy/java-backend/tests/test_cd.py)使用临时签名和模拟 Docker 故障。[SSH 测试](../../deploy/java-backend/tests/ssh.sh)只在断网容器内运行 sshd、sudo 与真实入口，期望在缺少 Docker 时安全失败。[Compose 集成](../../deploy/java-backend/tests/integration.py)直接衔接接收器与部署事务，替换 sudo 调用，使用随机项目、网络、容器、命名卷和本地合成版本。保留真实导入、端口、健康检查和镜像切换逻辑。没有将宿主 Docker socket 交给 SSH 测试容器。集成测试用随机命名的两张独立外部网络模拟 AI 和 Redis，验证 Redis 无宿主端口、未认证 PING 被拒绝、认证 PING 成功。首次部署和回滚后均检查 Java 的三个网络及 Redis DNS，并核实 Redis 和 Python 测试容器没有重启。

## 第二阶段本地验收记录

2026-12-16 整理，工作区基线 99399a5。以下为最终重跑的真实日志节选。测试中的发布 SHA、任务号和摘要仅标识隔离样本，不能写入生产 bootstrap.sha。镜像构建使用 BuildKit 缓存，另用相同 JDK 构建阶段和依赖缓存，在断网容器独立执行 Wrapper -o -B -ntp clean verify -DincludeScope=runtime，9 个模块全部成功。首次集成测试遇到普通用户 Docker 配置路径及先删除在用镜像的问题，已调整为当前执行账号的 HOME 并先关闭测试项目再清理标签。

| 本地测试 | 通过 | 失败 |
| --- | ---: | ---: |
| Maven 单元测试 | 40 | 0 |
| CD 协议、安全、镜像及事务 | 33 | 0 |
| 既有镜像发布策略 | 8 | 0 |
| 工作流路径及依赖 | 3 | 0 |
| 隔离 OpenSSH 与 sudo 集成 | 1 | 0 |
| 真实 Docker 部署及回滚集成 | 1 | 0 |
| 合计 | 86 | 0 |

另行通过 Docker 构建、容器冒烟、合成 Git 历史版本检查、actionlint、YAML、shell 语法、visudo 和 git diff --check。SSH 验收覆盖任意命令、截断、远程转发、未授权签名及 sudo 参数。候选启动失败用额外非法参数诱发，超时、回滚再次失败、事务中断和结构不兼容采用故障注入。未执行生产迁移、真实 AI、GitHub 审批、远端镜像导出或目标机联调。

```text
#8 31.45 [INFO] Tests run: 37, Failures: 0, Errors: 0, Skipped: 0
#8 70.23 [INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
#8 75.36 [INFO] BUILD SUCCESS
PASS production configuration checks
uid=10001(app) gid=10001(app) groups=10001(app)
liveness 200 UP
readiness 200 UP
liveness 200 UP
readiness 503 DOWN
liveness 200 UP
readiness 200 UP
exited 143 false 0
PASS graceful shutdown
PASS java-ci-48859b072943ee84 cleaned
/etc/sudoers.d/java-cd: parsed OK
Ran 1 test in 1.506s
OK
VERIFIED gha-1-1 1842471cfec3a466a343b71631246419e9afe449 sha256:3c91502e7b083881f4c1262194f8ca69b87fb9a388aea8c0c9801e546edf99c0
PASS 127.0.0.1:18001->8080, uid 10001 and isolated Python DNS:8000
PASS Python fixture unchanged across rollback
PASS failed candidate restored prior digest, liveness and readiness
Ran 1 test in 78.068s
OK
```

## 2026-12-22 恢复安排

近期 main 含新增数据库结构，恢复旧版与发布新版应分阶段。先由管理员核对原数据库及只读准入，备份 Java 专属配置和签名部署记录，以原已验证镜像恢复健康，再确认 Java 与 Python 的独立 AI 网络。新版本的数据库结构基线、配置及审核通过的迁移应与同一 main 候选匹配。参见[数据库风险与排障增量](java-database-deployment-risk.md#2026-12-22-排障增量)。生产环境、部署记录和镜像恢复前后的比较应保存在管理员受控记录。未实际完成的部署不得标为通过。
