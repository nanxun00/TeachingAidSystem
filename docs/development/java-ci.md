# Java 构建与持续集成

> 状态：本地已验证，GitHub Actions 首次运行待验收 ｜ 更新：2026-12-14 ｜ 对象：Java 开发者和 CI 维护者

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

Java CI 在目标分支为 `main` 的 PR，以及推送到 `main` 时检查 `java-backend/**`、工作流自身和影响签出行为的 `.gitattributes`。GitHub 注册默认分支上的工作流后，可从 Actions 页面手动触发。未来若将 `Java Maven verify` 设为所有 PR 的必需状态检查，应先让所有目标为 `main` 的 PR 都能触发工作流，再在工作流内决定是否执行 Maven。当前路径过滤会使未触发的必需检查停在等待状态。[工作流](../../.github/workflows/java-ci.yml) · [GitHub 路径过滤文档](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushpull_requestpull_request_targetpathspaths-ignore)

Ubuntu 24.04 使用 Corretto JDK 17。`setup-java` 根据 Java 模块 POM 缓存 Maven 依赖，Wrapper 分发包由该 Action 按 Wrapper 配置单独缓存。作业超时为 20 分钟，令牌权限为 `contents: read`，Checkout 不保留 Git 凭据。

| Artifact | 内容和保留时间 |
| --- | --- |
| `java-test-reports` | Surefire `TEST-*.xml` 和 JaCoCo `jacoco.xml`，保留 14 天。构建失败时也收集已生成的报告。 |
| `java-build-jars` | `continew-admin.jar`、`continew-system-*.jar`，在打包内容检查通过后上传，保留 7 天。thin-jar 本地布局还包括 `target/app/lib/` 和 `target/app/config/`。 |

首次 PR 应在 Checks 中核对 `Java Maven verify`、测试计数和覆盖率日志，并在 Actions 运行页下载两个 Artifact 检查文件。默认分支收到这份工作流后，可以用一次相关推送和一次手动触发验收其余入口。

## 本地验收记录

以 `f20d0e1` 为基线，在 Corretto 17.0.21.1 和 Maven 3.9.16 下执行 `clean test` 与 `clean verify`，九个 Reactor 模块均通过。Surefire 发现九个测试套件，37 项全部通过。`continew-system` 的 JaCoCo 行覆盖率为 3.36%，分支覆盖率为 3.72%，高于原有的 3.30% 和 3.60% 门槛。`continew-common`、`continew-plugin-tenant` 和 `continew-server` 本次没有测试执行数据，各自的 JaCoCo 门禁按原有配置跳过。

Enforcer、Spotless 和 SpotBugs 通过。Checkstyle 报告 `continew-system` 584 处、`continew-server` 56 处规则违规，现有配置允许构建继续。默认 thin-jar 生成服务器 JAR，系统 JAR 纳入 `main/resources` 的全部 16 个文件。Linux 和 Windows 均验证了 Wrapper 启动。
