# Java CD 运行与恢复手册

> 2026-12-15 · 运行前核对[初始化清单](java-server-bootstrap.md)、[安全边界](java-cd-security.md)与[数据库审批](java-database-deployment-risk.md)。下列服务器步骤须另行授权。

## 交付操作

1. 管理员核对已安装脚本和批准模板、主机公钥、外部网络、应用配置与磁盘。仅首次安装需要 bootstrap.sha。后续版本须包含当前健康 SHA 的祖先证明。变更服务端脚本或模板时先独立审核、备份并安装同一提交的受信文件，确认旧版仍能按新配置启动。
2. GitHub 审批人从同次 publish 记录核实主仓库 main、完整 SHA、linux/amd64 和 Digest，检查更新范围、数据兼容、备份和变更窗口。禁止跳过审批。无权读取环境策略、审批缺失、版本过期、标识不一致时停止。
3. [部署入口](../../deploy/java-backend/cd/deploy.sh)调用[事务程序](../../deploy/java-backend/cd/engine.py)，在专用 deploy.lock 上非阻塞加锁。在 root 私有目录重新验签，拒绝已用 ID、重复 SHA、分叉、异项目容器和不健康的旧版。核实 Docker Compose 解析后的生产配置。加载镜像后必须能按仓库名及 Digest 查得本地镜像 ID。禁止现场构建、拉取或标签降级。
4. 保存 releases/任务号下的四个已验文件和 logs/任务号.json。image.env 与 backups/image.env 为 JSON 状态，包含版本和本地镜像 ID。切换前写 pending.json，包含旧版快照。仅对 backend 执行 up --no-deps --no-build --pull never --force-recreate。全程不操作 Python。
5. 检查镜像引用与 ID、Compose 归属、运行状态、重启次数和 Docker healthy。Docker 存活检查启动宽限 90 秒，每 15 秒检查一次，超时 5 秒，重试三次。部署使用约 180 秒轮询窗口，单次调用可跨过截止时间。宿主机分别 GET `http://127.0.0.1:18001/actuator/health/liveness` 和 `/actuator/health/readiness`，均需 200 且 JSON 仅含 status=UP。前者仅看 livenessState，后者还要求 readinessState、db、redis。AI 不在其中。
6. 成功才原子写入健康状态、更新备份、记录上一版、清除事务并返回[精确回执](java-cd-protocol.md)。GitHub 必须同时取得零退出码和匹配回执。日志不得包含完整环境、令牌或凭据。

## 失败与中断

| 现场 | 操作 |
| --- | --- |
| 验签、归属、锁、导入或配置失败 | 未进入切换，检查 Actions 失败步骤、受信文件、登记公钥和磁盘。导入失败可能遗留本地镜像。不要删除锁文件或覆盖状态 |
| rolled_back | 候选启动失败、异常重启、unhealthy 或探针超时后，按旧版摘要重建并复验。此次任务仍失败。先排查配置和依赖，再审批新尝试 |
| bootstrap_failed | 无健康上版，移除本次首装容器，保留证据。修复后须重新批准首装，不自动创建基线 |
| rollback_failed 或 pending.json 存在 | 暂停队列。root 核对日志、旧镜像、本机数据和端口。修复根因后，下一个有效签名请求先恢复事务并返回失败，另行复核再提交。若已持久提交新版本则重新验证并补写记录。不得用删除 pending 或伪造回执解锁 |
| image.env 缺失 | 只在备份可解析、运行容器身份及探针符合时恢复。损坏、冲突或旧镜像缺失需人工核对。不要用 latest 重建 |
| SSH 中断或回执不明 | 先按 deployment_id 核对服务器状态，避免重复发布。SIGKILL、断电和磁盘满可能需要人工清理暂存区，须确认锁和活动进程。不可假设已回滚 |

回滚复用现行配置和持久化目录，不恢复数据库、文件或外部效果。保留已用任务目录用于防重放。容量治理需单独批准，并保留当前版本、旧版、待恢复事务及审计证据。

## 本地复验

从仓库根在独立 Linux Docker 测试主机运行。需 Python 3.11+、OpenSSH、Bash、Docker Compose、支持 OCI 离线摘要的镜像存储、空闲 18001。路径单测另需 PyYAML。预备 mysql:8.4、redis:7-alpine、python:3.12-slim。SSH 测试构建阶段需 Debian 软件源，执行阶段无外部网络。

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

[离线测试](../../deploy/java-backend/tests/test_cd.py)使用临时签名和模拟 Docker 故障。[SSH 测试](../../deploy/java-backend/tests/ssh.sh)只在断网容器内运行 sshd、sudo 与真实入口，期望在缺少 Docker 时安全失败。[Compose 集成](../../deploy/java-backend/tests/integration.py)直接衔接接收器与部署事务，替换 sudo 调用，使用随机项目、网络、容器、命名卷和本地合成版本。保留真实导入、端口、健康检查和镜像切换逻辑。没有将宿主 Docker socket 交给 SSH 测试容器。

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
