# Java 签名与传输协议 v2

> 2026-12-17 · 对应 [runner.py](../../deploy/java-backend/cd/runner.py)、[protocol.py](../../deploy/java-backend/cd/protocol.py)、[image.py](../../deploy/java-backend/cd/image.py) 和[受限入口](../../deploy/java-backend/cd/receive)。

## 签名对象

Runner 使用本次发布返回的 Digest 校验 GHCR 完整 SHA 标签的原始 manifest、Docker-Content-Digest 响应头和各 blob。仅接受单平台 OCI v1 或 Docker schema 2，检查 linux/amd64、用户 10001:10001、仓库 source、title、revision 与 version。重新获取原始字节可避免 docker save 重组后改变注册表摘要。服务端不需要 GHCR 凭据。

manifest.json 使用 Python JSON 排序键、紧凑分隔符、ASCII 转义、禁止 NaN，结尾一个 LF。验签后重建期望对象并逐字节比较，拒绝重复键、附加字段和非规范编码。

身份字段与其余字段一并受 Ed25519 签名保护。Runner 只在 GitHub Actions 可信环境变量中读取 `GITHUB_REPOSITORY_ID`、`GITHUB_RUN_ID`、`GITHUB_RUN_ATTEMPT`，并核对仓库、事件、main、调用工作流路径、调用工作流 SHA 与发布输入；服务器只用自身 root 安装、受签名代码哈希约束的常量（`REPOSITORY_ID`、`TARGET_ID`）及 `deployment_id` 解析结果比对，不采信清单自述身份。身份字段缺失、格式错误或不匹配均拒绝部署。

| 字段 | 校验 |
| --- | --- |
| protocol_version、project、service、environment、target_id | 整数 2、TeachingAidSystem、java-backend、production、java-production |
| repository_id | 固定 1460018098，须等于服务器可信常量 |
| workflow_run_id、workflow_run_attempt | 正整数文本，分别等于 deployment_id 中 gha-<run_id>-<attempt> 的 run_id 与 attempt |
| commit_sha、deployment_id | 与请求一致，40 位小写十六进制、gha-运行号-尝试号 |
| issued_at、expires_at | UTC 时间；expires_at 晚于 issued_at 且有效期不超过 60 分钟；issued_at 不晚于当前时间加 60 秒；当前时间必须早于 expires_at |
| image、image_digest | ghcr.io/nanxun00/teaching-aid-java 和 sha256 加冒号及 64 位小写十六进制 |
| architecture、build_time | linux/amd64 和镜像 config.created 含时区时间 |
| files | image.pack、allowed-versions 的 SHA256 十六进制 |
| approved | deploy.sh、engine.py、protocol.py、image.py、receive 和 release-compose.yaml 的 SHA256。最后一项按仓库生产 compose.yaml 计算，服务器两个模板都要相同 |

manifest.sig 是对完整 manifest.json 的 OpenSSH SSHSIG。签名密钥独立，namespace 为 `teaching-aid-java-deploy`，验签要求 allowed_signers 授权主体 `java-deploy`。files 已承担签名校验表职责，无第二套 SHA256SUMS。签名信任 Runner 的 Git 历史判断。allowed-versions 来自完整历史的 `git rev-list <sha>`，首行必须是本次 SHA，后续每行一个祖先。服务端不联网查询 GitHub。

## 可信代码加载

root 在加载任何项目模块之前完成可信检查：`deploy.sh` 先以清空环境的内联纯标准库 Python 校验固定安装链（`/`、`/opt`、`/opt/teaching-aid`、`/opt/teaching-aid/java-backend`、`cd`）、`deploy.sh`/`engine.py` 及受信代码与配置的 root 属主、非符号链接、硬链接数为 1、无组/其他写权限与无扩展 ACL；随后以 `python3 -I -B` 启动 `engine.py`（保留隔离模式与禁用字节码写入），并清空环境变量。`engine.py` 在 `import database/image/protocol` 之前仅用标准库再次执行 `installation()`：检查全部祖先目录、受信代码与配置、root:root 0700 的 `releases`/`backups`/`logs`/`consumed`、属主必须为 `hit` 且精确 0700、无扩展 ACL 的 `incoming`（不纳入 root-only）、可选的既有状态文件（`deploy.lock`、`pending.json`、`image.env`、`backups/image.env`、`bootstrap.sha`、`database.cnf`，须 root 属主、常规文件、硬链接 1、无组/其他权限与 ACL）、父目录 `java.env` 与保持 10001 属主的业务 `data`/`logs`；拒绝 `__pycache__`、`.pyc` 及任何不在允许清单中的顶层条目，避免同目录文件遮蔽标准库模块。导入后校验 `protocol`/`image`/`database` 的来源确为 `cd` 下对应文件。

## 服务器端部署授权

GitHub 仓库变量 `JAVA_CD_ENABLED` 只控制 Actions 是否进入部署工作流；服务器另有独立开关 `cd/authorization.json`（root:root 0600），默认不存在即关闭。内容须严格等于 canonical `{"enabled":true}\n`；`{"enabled":false}\n` 或删除文件表示关闭；缺失、非法 JSON、额外字段、非布尔值、非规范编码、符号链接、非 root 属主、非 0600、硬链接或扩展 ACL 均拒绝新部署。Actions 在环境审批后与每次 `runner.py` 调用时重查 `JAVA_CD_ENABLED`；服务器在消费记录写入前、镜像导入前、导入后、候选容器启动前及健康检查后提交前检查授权。撤销在下一个检查点生效，不终止已经在执行的 Docker 命令，不撤销已提交版本，也不阻止已开始事务的恢复与回滚；`authorization.json` 的异常不阻止可信加载与恢复，只在新部署闸门拒绝。管理员启停命令见[运行手册](java-cd-operations.md#服务器端部署授权启停与紧急停止)。

## 消费记录与恢复

服务器在 `cd/deploy.lock` 独占锁内完成验签与身份检查后，先执行重复任务检查与服务器授权检查，再先于任何 Docker 操作把 `consumed/<deployment_id>` 原子写入 `cd/consumed`（目录 root:root 0700，记录 root:root 0600；临时文件写入并 fsync、原子替换、目录 fsync）。`consumed/` 或 `releases/` 中任一已存在即按重复任务拒绝；消费记录写入失败或目录权限异常时，部署在 Docker 导入前停止，不继续执行。失败、回滚和恢复都不删除消费记录，已消费任务不得再次执行；重试须由新的运行或运行尝试生成新的 deployment_id 并重新审批。

`pending.json` 存在时先执行事务恢复：依据已持久化的事务与 `image.env` 完成提交或恢复上一版，不重新校验原部署签名是否仍在有效期、不要求服务器授权仍开启，也不依赖原清单文件。触发恢复的新请求本身不会被消费，恢复后返回失败，须另行复核再提交。恢复与回滚不会使原任务重新获得消费资格，也不会撤销其消费记录。

事务写入顺序：`pending.json` 先于 `result`、候选容器切换与首装 `bootstrap.sha` 的删除持久化（fsync、原子替换、目录 fsync）；成功、回滚与恢复删除 `pending.json` 时对目录 fsync；回滚失败保留 `pending.json`（含 `previous` 快照）与 `rollback_failed` 结果。首装事务在 journal 持久化之后才消耗 `bootstrap.sha`，恢复时若 `bootstrap.sha` 仍在会一并删除并记录 `bootstrap_failed`。

## 单次 SSH

交付计时只写 stderr，stdout 保留精确 VERIFIED 回执。按 Actions 日志时间比较 ssh-start 到 receive-start（含握手、认证、远端启动及日志回传）。packet-ready 是本地打包时间，ssh-end 覆盖整个 SSH 子进程。上传途中每隔约 30 秒在读到下一块后报告累计字节，完全阻塞时等待下次读取。接收端按固定帧名记录字节、SHA256 结果、哈希耗时和含网络读取与落盘的整帧耗时。upload-complete 表示已收齐全部声明字节，eof 单独计量等待流关闭，receive-complete 表示可交给 sudo，dispatch-end 包含提权及部署。单调时钟毫秒仅在同一进程内相减，哈希耗时已计入帧耗时。中断时依最后一个成功检查点定位，禁止开启 SSH 详细调试或打印环境。

唯一请求是 `submit <sha> gha-<run_id>-<attempt>`，单个 ASCII 空格，无额外换行。两个数字均为无前导零的正整数，上限分别 20 和 10 位。登录端强制命令，禁用交互、代理和转发。客户端严格固定主机记录，无 agent 回退，SSH 超时 1850 秒。接收器总限时 1800 秒，sudo 调用限时 1200 秒，root 读取限时 300 秒。

标准输入以 `TAJ1 4\n` 起始。按表中顺序，每个文件先发送 `<name> <decimal_size> <sha256_hex>\n`，紧接精确长度的原始字节，无分隔换行。长度正整数、无前导零，头部最多读取 160 字节，第四项结束后要求 EOF。

| 固定文件 | 上限 | 用途 |
| --- | ---: | --- |
| manifest.json | 16 KiB | 唯一签名对象 |
| manifest.sig | 4 KiB | 分离签名 |
| allowed-versions | 8 MiB | 祖先检查 |
| image.pack | 1 GiB | 镜像原始内容 |

## 离线镜像导入

image.pack 依次包含 4 字节大端无符号 manifest 长度、原始 manifest（至多 1 MiB）、原始 config（至多 2 MiB）和顺序层数据（1–128 层）。长度、摘要由已核对的描述符给出，拒绝内联数据、外置 URL、截断和尾随字节。服务端逐一验算，使用固定 OCI 路径和已验证摘要新建归档，仅生成目标仓库的完整 SHA 标签。不会解压客户端指定的 tar 路径。

归档内另生成 Docker 兼容的 manifest.json，仅指向相同的配置和有序层 blob。此文件与外层签名清单不同。原始发布 manifest 字节及其摘要不变。服务端从验证后的 manifest 取 config_digest，从校验后的配置取 rootfs.diff_ids。导入后要求 Docker RootFS.Layers 与这些未压缩层摘要顺序一致。

传统 overlay2 以完整配置摘要查询，要求 Docker image_id 与 config_digest 相等。containerd 通过仓库名和原始发布摘要查询，并核对 RepoDigests。事务及健康状态记录 image_digest、config_digest 和 image_id。仅在已核准的配置摘要等于本地镜像 ID 时，Compose 直接使用该完整 ID；其他情况（含旧版记录）使用原仓库摘要。启动、健康检查及回滚均不读取可变标签。

接收端独占创建 incoming 下的任务目录，仅暂存匿名文件。帧校验完成后将文件描述符作为 sudo 标准输入。root 在独立临时目录重新处理全部帧，以排他创建打开固定文件。签名、摘要、版本、本地代码和配置校验通过后才允许导入。正式 releases 只保存校验后的四个文件，签名私钥、主机条目、指纹缓存、令牌和脚本均不传输。

成功须同时得到 SSH 零退出和唯一一行 `VERIFIED <deployment_id> <commit_sha> <image_digest>\n`。任何其他输出、网络中断、回滚或超时均判作失败。丢失回执不代表服务器没有提交，应按[运行手册](java-cd-operations.md)核对。
