# Vue 自动部署与服务器初始化

> 状态：第 6 步本地验证完成，生产配置及首次发布待验收 ｜ 2026-12-17 ｜ 供仓库管理员、服务器管理员及发布审批人使用

[Vue 镜像工作流](../../.github/workflows/vue-image.yml)将同一次主仓库 main 推送发布的完整 Git SHA 和 GHCR Digest 交给 [Deploy Vue](../../.github/workflows/deploy-vue.yml)。确认生产环境及审批策略后，Runner 经 SSH 向独立 Vue 入口传输镜像，服务器按摘要离线导入并更新 Vue Compose。生产参数及现场回执见[部署准备清单](vue-server-prep.md)。

## 独立部署边界

| 项目 | 配置 |
| --- | --- |
| 对外入口 | 端口 5005，由管理员根据现场入口选择监听地址和 TLS 终止位置。正式域名与证书待确认 |
| Vue | 项目 `teaching-aid-vue`，服务 `frontend`，容器 `teaching-aid-vue-frontend`。生产模板暂用回环 `127.0.0.1:18002 → 8080`，投产前检查 |
| Java 与 Python | 网关把 `/api/` 去掉单个前缀转给 Java `127.0.0.1:18001`。Vue 部署事务只操作自身 Compose，Java 和 Python 独立维护 |
| 公网文档 | [网关配置片段](../../deploy/frontend/cd/gateway.locations.conf)关闭公网文档和 Actuator。老师和开发人员调试时采用单独受保护入口，文档 HTML、OpenAPI JSON 和关联资源均经过身份认证及角色授权 |
| 镜像 | `ghcr.io/nanxun00/teaching-aid-vue@sha256:…`，单平台 Linux amd64。Docker 需支持 OCI 归档的 containerd image store，已在 Docker Engine 29.9.2 上验收 |
| 服务器接入 | 专用账号 `vue-cd`，仅允许受限命令。部署凭据、主机公钥固定配置和签名信任独立于 Java、Python |

Gateway include 由管理员纳入已审批的 Nginx server，确认实际监听 5005、连通性、转发头和请求体大小。已提供默认 20 MiB 请求总量，与 Java 仓库配置对齐，生产上线前核对实配。若有上游 TLS 代理，需用可信链传递浏览器实际 HTTPS scheme 和 Host，按现场配置审核。复核公网入口关闭 `/doc.html`、`/api/v3/api-docs` 及关联路径。受保护调试入口的域名与身份提供方由管理员确认。参考 [Nginx 代理规则](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)。

## GitHub 配置清单

创建准确命名的 `vue-production` Environment。设置受保护分支策略，仅允许 **main**，设置必需审批人并开启禁止自审。部署工作流创建审批作业前只读检查该策略，检查失败时由管理员核对仓库权限和 GitHub 套餐支持。仓库和组织层的公开发布配置见[镜像发布说明](vue-image.md#发布参数)。参考 [GitHub Environment 文档](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)。

| 层级 | 名称 | 使用方式 |
| --- | --- | --- |
| 仓库 Variable | `VUE_IMAGE_PUBLISH_ENABLED` | 正式客户端标识确认且获批后配置为 `true` |
| 仓库 Variable | `VUE_RELEASE_CLIENT_ID` | Java 负责人确认启用且允许 ACCOUNT 的公开标识 |
| 仓库 Variable | `VUE_RELEASE_API_DOC_BASE_URL` | 默认空。仅在受保护入口获批且 iframe 场景验证后配置其公开 HTTPS 地址 |
| 仓库 Variable | `VUE_CD_ENABLED` | 正式部署批准后设 `true`。未设或为其他值时部署作业跳过 |
| `vue-production` Variable | `VUE_DEPLOY_HOST`、`VUE_DEPLOY_PORT` | SSH 目标 DNS 名或 IPv4 及实际 SSH 端口，独立于站点 5005 |
| `vue-production` Secret | `VUE_DEPLOY_SSH_PRIVATE_KEY` | Vue 专用 Ed25519 登录私钥，仅传输步骤使用 |
| `vue-production` Secret | `VUE_DEPLOY_SIGNING_PRIVATE_KEY` | 另一把 Vue 专用 Ed25519 签名私钥，仅签名步骤使用 |
| `vue-production` Secret | `VUE_DEPLOY_KNOWN_HOSTS` | 单行固定主机公钥，格式为 `主机 ssh-ed25519 公钥`。非 22 端口使用 `[主机]:端口` |
| 自动 Token | `GITHUB_TOKEN` | 发布作业 `packages: write`。部署 Runner 仅需读取 GHCR 并查询审批配置。由工作流声明权限 |

通过管理员控制台等可信渠道将 SSH 主机公钥与指纹交给 GitHub 管理员核对。分配 Vue 专用登录和签名密钥，轮换、撤销及备份分别记录。Runner 核对两把私钥对应的公钥不同。受限账号无 Docker 组权益。发布参数仅传公开值，登录凭据或部署密钥通过受控渠道处理。当前 `VUE_RELEASE_CLIENT_ID`、Java `APPLICATION_URL` 和实际 HTTPS 源待确认，生产发布只接受正式值。

## 服务器初始化

在实际部署被批准后，由服务器管理员在可信控制台完成以下操作。开始前确认空闲的 5005 和 18002，核对 Java 回环 18001 及 liveness/readiness、Nginx 配置所有权、时钟同步和镜像存储空间。核对 `docker info --format '{{json .DriverStatus}}'` 显示 containerd snapshotter，Python 需 3.11+，另需 Docker Compose、OpenSSH 和支持命令参数正则的 sudo 1.9.10+。

1. 创建专用系统账号及私有组 `vue-cd`，锁定密码。固定安装根 `/opt/teaching-aid/frontend/cd`。保护父目录，避免部署账号写入程序和配置。
2. 从同一个经过仓库评审的提交安装文件。以下命令从相应干净 checkout 执行，路径和所有者可用 `namei -l` 检查。应用绑定目录由 root 管理。

   ```bash
   vue_dir=/opt/teaching-aid/frontend/cd
   sudo install -d -o root -g vue-cd -m 0750 /opt/teaching-aid/frontend "$vue_dir"
   sudo install -d -o vue-cd -g vue-cd -m 0700 "$vue_dir/incoming"
   sudo install -d -o root -g root -m 0700 "$vue_dir/releases" "$vue_dir/backups" "$vue_dir/logs"
   sudo install -o root -g vue-cd -m 0750 deploy/frontend/cd/{deploy.sh,receive} "$vue_dir/"
   sudo install -o root -g vue-cd -m 0640 deploy/frontend/cd/{protocol.py,engine.py,image.py,gateway.locations.conf} "$vue_dir/"
   sudo install -o root -g root -m 0600 deploy/frontend/compose.yaml "$vue_dir/compose.yaml"
   sudo install -o root -g root -m 0600 deploy/frontend/compose.yaml "$vue_dir/release-compose.yaml"
   printf '%s\n' teaching-aid-vue frontend | sudo tee "$vue_dir/target" >/dev/null
   sudo chmod 0600 "$vue_dir/target"
   sudo visudo -cf deploy/frontend/cd/vue.sudoers
   sudo install -o root -g root -m 0440 deploy/frontend/cd/vue.sudoers /etc/sudoers.d/vue-cd
   sudo visudo -c
   ```

3. 安装审定的 Vue 签名公钥到 root 管理的 `allowed_signers`，登录公钥写入 root 管理的 `vue-cd` 授权文件。下面的尖括号字段替换为公钥内容。

   ```text
   vue-deploy namespaces="teaching-aid-vue-deploy" ssh-ed25519 <VUE_SIGNING_PUBLIC_KEY>
   restrict,command="/opt/teaching-aid/frontend/cd/receive" ssh-ed25519 <VUE_LOGIN_PUBLIC_KEY>
   ```

   对此账号保留公钥认证，禁密码、TTY、转发、用户 RC 及任意命令。通过可信会话先运行 `sshd -t`，再按生产变更窗口应用策略。确认 root 程序、配置以及其父目录均无符号链接并且对部署账号不可写。
4. 由管理员在实际 Nginx server 加入 `include /opt/teaching-aid/frontend/cd/gateway.locations.conf;`。记录现有配置备份。按批准的站点绑定配置 5005 并执行 `nginx -t`，审查端口和 TLS 方案后重载。服务器在 root 专用的 `site.json` 写入批准的探针入口。实际 HTTPS 可用时使用浏览器合法的入口源，需能从宿主机访问并验证证书。如果 Nginx 有可探测的本地明文监听，则可选择 `http://127.0.0.1:5005`。正式公网 HTTPS 在第 7 步单独核对。

   ```json
   {"probe_origin":"http://127.0.0.1:5005"}
   ```

5. 根据审核通过的发布回执，首次安装时由 root 填写 `bootstrap.sha`，内容是一行 `<完整 Git SHA> <sha256:镜像 Digest>`，权限 0600。核对确实无同名旧容器。部署程序只按这一对值接受首装，事务开始后消耗许可。首装失败且无历史可恢复时清理候选，再由管理员审核新许可。
6. 配置 Environment 审批及凭据后，用批准的 main 发布触发首次生产部署。仓库变量置 true 前核对站点参数、签名信任和独占端口。PR 与手动镜像冒烟不触发生产部署。

## 事务及回滚验收

Runner 验证 SHA 位于 main 的第一父历史，确认其后没有 Vue 相关变更，再按发布 Digest 拉取镜像。使用 `docker save` 和 gzip，并核对归档确实含原始 OCI Digest、完整 Blob 清单及镜像来源标签。签名清单同时绑定归档校验和、版本、第一父提交历史、候选配置摘要、任务 ID 和服务器已审批代码及 Compose 的文件摘要。SSH 主机身份固定，上传仅允许有大小限制的四个顺序帧，禁止动态路径。

服务器加独占锁后验签、重新计算摘要并核对过期时间。签名清单有效期为 45 分钟，两端系统时钟需同步。拒绝重复任务、已部署提交和不包含当前健康版本的祖先列表。强制从本地 Digest 启动，启动后核对容器身份、Docker 健康和回环 `/healthz`。通过已批准的 Nginx 入口重新探测首页、直达路由和实际引用的 JS/CSS，与候选容器内容比对。这些健康探针覆盖 Vue 服务与入口，Java 业务健康另行验收。

- 成功时原子更新 `image.env`，写入当前 SHA、Digest、配置摘要、任务 ID，并在 `logs/` 保存前一版及结果。Runner 仅接受对应该任务、SHA 和 Digest 的零退出码回执。
- 切换失败时恢复上一份本地可用镜像并复验。首次启动失败时移除本次候选。回滚失败保留 `pending.json` 和 `rollback_failed` 记录供管理员核查。
- 若进程中断，下一次合法传输先根据事务日志恢复或补记，再停止并报告。请保留日志以及上一份镜像，排障后使用新的已审批工作流尝试。确认 Vue 入口需独立恢复时使用已备份的 Nginx 配置。
- 服务器验签后仍依赖受控的生产脚本审批和密钥托管。离线主机不能自行查询新的 main，发送前复核、部署锁、祖先和有效期共同限制过期候选。宿主机为共用 Docker，管理员需要按容量和保留策略审查镜像及发布归档，回滚镜像应保留。

## 隔离验收命令与剩余事项

```bash
python3 -B -m unittest discover -s deploy/frontend/tests -v
python3 -B -m unittest discover -s deploy/frontend/ci -v
python3 -B deploy/frontend/tests/integration.py teaching-aid-vue:local teaching-aid-java:local teaching-aid-python-service:local
python3 -B deploy/frontend/tests/gateway.py
bash deploy/frontend/tests/ssh.sh
```

隔离 Compose 演练用临时签名和真实 `docker save`、gzip、`docker load` 与同一 Digest，执行首装、升级、回滚、首装失败、重放及过期版本拒绝，并核对 Java、Python 替身容器未重启。SSH 用例在断网容器中运行真实 sshd、sudo、固定主机验证及 SSHSIG，到达刻意缺失的 Docker 可执行文件后停止。Nginx 用例运行真实 5005 监听和合成上游，核对路由、查询和文档默认关闭。生产工作流审批、真实 GHCR 拉取至目标机的完整链路、正式域名与 TLS、实际 Java 登录和会话过期待现场验收。

### 2026-12-17 验收结果

| 检查 | 实测结果 |
| --- | --- |
| 离线基础 | 17 项 Vue 部署测试、6 项发布防护通过，覆盖事件与版本边界、签名、篡改、有效期、重放、锁和回滚失败时的事务记录 |
| 真实 Compose | 两个验收场景通过。替代注册表及 Git 输入后执行 Runner 导出与签名，实际导入两份候选镜像，保留原 Digest。正常升级后失败版本恢复到上一版，首装失败移除候选。独立 Java、Python 替身的容器 ID 和启动时间一致 |
| 真实 SSH | 断网容器中的 sudoers 语法、固定主机公钥、禁用转发、受限入口和授权签名通过。错误主机公钥与签名被拒绝。正确包通过特权边界并到达预先设计的无 Docker 停止点 |
| Nginx 和镜像 | 15 项入口 HTTP 检查通过，覆盖 5005、查询转发、Swagger JSON 与 YAML、编码路径和管理探针拒绝。原有 8 项镜像冒烟通过 |
| Actions | actionlint 1.7.12、Compose 规范化及 Git diff 检查通过。GitHub 远程发布和生产环境仍待验收 |

生产前依次确认域名、TLS 与现场端口，核对 Java 正式客户端及 `APPLICATION_URL`，配置 GHCR 发布并取得真实 SHA/Digest。随后管理员按初始化清单安装服务器文件，复核审批、独立凭据及首装许可。第 7 步应在获批窗口观察整条 Actions → GHCR → SSH → 服务器链路，验证运行版本和用户侧 HTTPS、登录及恢复路径。

## V1.0 最终审计与第 7 步交接

事件与权限审计覆盖 PR、手动运行、fork、非 main 和主仓库 main。只有主仓库 main 的 push 可以发布，并且依赖 `VUE_IMAGE_PUBLISH_ENABLED == 'true'`。部署再要求 `VUE_CD_ENABLED == 'true'`、本次发布的 SHA/Digest、独立环境审批和固定主机公钥。两个变量未设置时均关闭。合并前由管理员确认仓库实际值，环境审批策略同时核对禁止自审和关闭管理员绕过。

镜像归档交接核对签名、Git SHA、OCI manifest Digest、Blob Digest、公开配置摘要和服务器已审文件。接收端在写入临时归档前取得独立锁，特权事务另持部署锁。候选通过容器身份、Docker 健康、页面和入口 JS/CSS 探测后才提交状态。失败回退已知健康版本，首装失败清理候选。最终复测包含 19 项部署离线测试、6 项发布防护、2 个真实 Compose 场景、真实 SSH 边界、15 项 Nginx HTTP 检查和 8 项镜像冒烟。actionlint、Compose 解析及差异检查通过。

| 顺序 | 管理员或维护者操作 | 进入下一项的依据 |
| --- | --- | --- |
| 1 | 准备并审批现场参数。确认域名、TLS 终止、5005 和 18002 占用、Java 18001、Docker containerd、Nginx 配置及恢复点。核对 Java 客户端和 `APPLICATION_URL` | 从实际用户网络能访问批准的 HTTPS 入口。Java 探针正常 |
| 2 | 配置本页列出的 Variables、Secrets、独立账号和固定主机公钥，安装同一评审提交的收件程序、Compose 和入口片段 | Environment 仅允 main、必须审批、禁止自审。语法、权限及主机指纹均通过 |
| 3 | 在批准窗口开启发布和部署变量，通过受审的 Vue 相关 main 推送发起首次运行。等发布输出 SHA 和 Digest，再在服务器填写 `bootstrap.sha` | GHCR 发布成功，摘要与 main 对应。审批人核对首装许可后才批准部署作业 |
| 4 | 核对 Runner 回执、实际运行镜像与 `image.env`。验收 HTTPS、页面直达、静态文件、三端登录与会话过期、上传下载、公开文档关闭及受保护入口授权 | 记录运行链接、SHA/Digest、探针和联调结果 |
| 5 | 在批准的演练中确认失败回滚与入口恢复路径，核对恢复后的 Digest 和探针 | 保留上一健康镜像及回执，完成运维交接 |

仓库和隔离环境的端口分工明确。5005 由入口 Nginx 监听，Vue 运行于容器 8080，仅映射到宿主机回环 18002，Java 继续使用回环 18001。目标机真实端口占用与外部可达性仍待现场核实。待确认项还包括正式登录参数、续期行为、受保护文档的身份入口、生产 SSH 指纹及首个发布 Digest。
