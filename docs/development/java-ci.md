# Java 构建与持续集成

> 状态：Java 镜像本地验证，Actions 与 GHCR 待验收 ｜ 更新：2026-12-14 ｜ 对象：Java 开发者和 CI 维护者

## 本地构建

在仓库根进入 `java-backend/`，使用 JDK 17。Linux 首次运行 Wrapper 需要 `unzip` 和 `sha256sum` 或 `shasum`，并能访问 Maven Central。Windows 使用仓库自带的 `mvnw.cmd`。Wrapper 3.3.4 使用 only-script 模式，从 Maven Central 下载 Maven 3.9.16 的 ZIP，首次解包前校验 SHA-256。[Wrapper 配置](../../java-backend/.mvn/wrapper/maven-wrapper.properties)

```bash
cd java-backend
./mvnw -version
./mvnw clean test
./mvnw clean verify
```

```powershell
Set-Location java-backend
.\mvnw.cmd -version
.\mvnw.cmd clean test
.\mvnw.cmd clean verify
```

`clean verify` 依次运行 Enforcer、Spotless、Checkstyle、编译、Surefire、打包、SpotBugs 和有执行数据的 JaCoCo 覆盖率检查。Checkstyle 12.3.1 可在 JDK 17 上执行项目现有规则，规则违规按现有配置报告。Spotless 以 CRLF 检查现有 Java 文件。系统模块的源码、资源和测试按模块 POM 指定的目录读取，Surefire 在找不到测试时会报错。[父 POM](../../java-backend/pom.xml) · [系统模块 POM](../../java-backend/continew-system/pom.xml)

## GitHub Actions

[Java image](../../.github/workflows/java-image.yml) 统一接收目标为 main 的 PR 和 main 推送，先通过 workflow_call 调用[Java CI](../../.github/workflows/java-ci.yml)，再执行镜像构建和冒烟验证。Java CI 的手动入口只做 Maven 验证，Java image 的手动入口包含容器验证，两者均不发布。首次 PR 需核对可复用工作流生成的检查名称及分支保护规则，避免为全部 PR 强制要求带路径过滤的检查。本次未修改仓库设置。

监听 java-backend、deploy/java-backend、Java 工作流和脚本、共享版本检查脚本与 .gitattributes。排除 Markdown。普通文档和 Python 专属变更不会触发 Java 镜像。共享构建配置可能同时触发两个镜像。Python service 的通用 PR 测试仍保留。[Deploy Python](../../.github/workflows/deploy-python.yml) 只接收 Python image。

Ubuntu 24.04 使用 Corretto JDK 17。`setup-java` 根据 Java 模块 POM 缓存 Maven 依赖，Wrapper 分发包由该 Action 按 Wrapper 配置单独缓存。Maven 作业超时为 45 分钟，令牌权限为 `contents: read`，Checkout 不保留 Git 凭据。

| Artifact | 内容和保留时间 |
| --- | --- |
| `java-test-reports` | Surefire `TEST-*.xml` 和 JaCoCo `jacoco.xml`，保留 14 天。构建失败时也收集已生成的报告。 |
| `java-build-jars` | `continew-admin.jar`、`continew-system-*.jar`，在打包内容检查通过后上传，保留 7 天。thin-jar 本地布局还包括 `target/app/lib/` 和 `target/app/config/`。 |
| `java-image-<run_attempt>` | 仅主仓库 main 推送在冒烟通过后保存镜像归档，保留 1 天。发布作业按 Artifact ID 下载并校验 SHA-256。 |

## 镜像验证与发布

Buildx 在仓库根上下文构建 linux/amd64 [Java 镜像](java-docker.md)。[冒烟脚本](../../.github/scripts/smoke-java.sh)以随机项目名叠加[测试 Compose](../../deploy/java-backend/ci/compose.yaml)，自动生成临时凭据。需预留 127.0.0.1:18001。依赖只在内部网络，无宿主机端口。MySQL 使用 tmpfs 和[四个空视图](../../deploy/java-backend/ci/empty-views.sql)，仅供启动和后台查询，禁止在现有库运行。原入口继续禁用 Liquibase 和 SQL 初始化。测试结束检查本项目容器、网络和卷均已移除。未覆盖完整表结构、定时任务业务语义或生产数据。

仅主仓库 main 推送可进入独立发布作业，该作业拥有 contents: read 和 packages: write。使用临时 Docker 配置与 GITHUB_TOKEN，不使用部署凭据。复用[版本检查](../../.github/scripts/check-version.sh)确认提交在 main 历史内且未被后续 Java 变更取代。共享检查对 Java 目录内的文档也保守判为新变更，可能跳过并发中的旧发布。修改 Java 后只改普通 docs 目录不会影响判断。

[发布程序](../../deploy/java-backend/ci/publish.py)验证平台、源仓库和提交，向 ghcr.io/nanxun00/teaching-aid-java 发布完整 SHA。只在注册表明确报告标签或包不存在时创建 SHA 标签。已存在且配置相同可复用，不一致则失败。权限错误和未识别的响应直接失败。记录清单摘要、SHA 和平台到 Actions 摘要与步骤输出。更新 latest 前再次检查版本，更新后核对两个标签摘要。工作流串行发布，外部写入者不受该锁控制，应限制其他写入来源。仓库管理员需确认 Actions 对该包的写入权限。后续通过可复用工作流接入[独立 Java CD](java-cd-architecture.md)，生产开关默认关闭。

本地复验可从根目录运行以下命令。路径测试使用本地 PyYAML 读取真实 YAML，仅模拟现有路径模式。发布策略单测使用 Python 3.11+ 标准库和模拟响应，无需登录 GHCR。

```bash
python3 -B deploy/java-backend/ci/test_paths.py
python3 -B deploy/java-backend/ci/test_publish.py
actionlint .github/workflows/java-*.yml .github/workflows/deploy-java.yml
docker buildx build --platform linux/amd64 --load --provenance=false \
  -f deploy/java-backend/Dockerfile -t teaching-aid-java-ci:smoke .
bash .github/scripts/smoke-java.sh teaching-aid-java-ci:smoke
docker image rm teaching-aid-java-ci:smoke
```

## 本地验收记录

### 2026-12-14 Java 镜像 CI 开发记录

在 feature/java-cd-foundation 的 52d9622 工作区复用未提交的容器化文件。独立源码副本和 Docker 构建阶段均运行完整 Maven 验证，9 个构建单元通过。已有 Checkstyle 违规沿用 POM 配置。执行两轮隔离冒烟测试，分别确认资源清理。以下摘录来自宿主 Maven 和第二轮容器日志，依次为正常、Redis 停止和恢复。

```text
[INFO] Tests run: 37, Failures: 0, Errors: 0, Skipped: 0
[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
[INFO] Total time:  01:05 min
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
PASS java-ci-9e3c59b97a745216 cleaned
```

无缓存追加测试在 Wrapper 下载阶段停滞，主动终止。用本地 Maven 缓存预热并指定提交时间作为 SOURCE_DATE_EPOCH 后，Buildx 重新执行了构建阶段。实测 linux/amd64 本地清单摘要为 `sha256:8bb0335d3e114629d68c9c13bafc70cc6f3c61be8d2a66e92ec993dc8970977a`。归档 SHA-256、删除本次临时标签后的重新加载、OCI 元数据及配置摘要核对通过。未产生远端镜像摘要。

14 个路径场景、部署来源及发布条件检查通过。8 项发布保护单测及真实归档配合模拟注册表的检查通过。所有工作流和 Compose 的 YAML 解析通过，Java 工作流通过 actionlint 1.7.12。该版本对两份现有 Python 工作流的 queue 字段报错，未修改 Python 文件。匿名查询 Java 包与 Actions 令牌权限均返回 401，待实际 PR 和 main 推送验收。未执行远端发布或部署。

### 早期 Maven 验收

以 `f20d0e1` 为基线，在 Corretto 17.0.21.1 和 Maven 3.9.16 下执行 `clean test` 与 `clean verify`，九个 Reactor 模块均通过。Surefire 发现九个测试套件，37 项全部通过。`continew-system` 的 JaCoCo 行覆盖率为 3.36%，分支覆盖率为 3.72%，高于原有的 3.30% 和 3.60% 门槛。`continew-common`、`continew-plugin-tenant` 和 `continew-server` 本次没有测试执行数据，各自的 JaCoCo 门禁按原有配置跳过。

Enforcer、Spotless 和 SpotBugs 通过。Checkstyle 报告 `continew-system` 584 处、`continew-server` 56 处规则违规，现有配置允许构建继续。默认 thin-jar 生成服务器 JAR，系统 JAR 纳入 `main/resources` 的全部 16 个文件。Linux 和 Windows 均验证了 Wrapper 启动。
