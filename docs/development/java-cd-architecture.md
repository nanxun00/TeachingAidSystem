# Java CD 架构

> 2026-12-15 · 本地实现，生产关闭。进入[服务器初始化](java-server-bootstrap.md)前请先过[数据库与后台任务审查](java-database-deployment-risk.md)。

## 发布链路

```mermaid
flowchart TD
  A[Java 相关 PR 或主仓库 main push] --> B[Java image 调用 Java CI]
  B --> C[Maven verify 与单元测试]
  C --> D[CD 离线测试和 Buildx 构建]
  D --> E[隔离 MySQL 与 Redis 冒烟]
  E -->|仅 main push 通过版本检查| F[发布已测镜像到 GHCR]
  F --> G[输出完整 SHA 和 Digest]
  G -->|启用开关且无越级 Secret| H[Deploy Java 校验来源及环境保护]
  H --> I[java-production 独立审批]
  I --> J[核对 main 和 GHCR 后导出原始镜像]
  J --> K[签名并复查版本]
  K --> L[固定主机 SSH 传输]
  L --> M[受限接收器和固定 sudo 入口]
  M --> N[可信加载 独占锁 验签 身份/时间窗 授权 消费]
  N --> O[离线导入并按 Digest 启动（导入/启动/提交前复查授权）]
  O --> P{身份和两项探针通过}
  P -->|成功| Q[原子提交状态并返回回执]
  P -->|失败| R[恢复并复验上版或清理首装（不依赖授权开启与原签名有效）]
  R --> S[任务失败并记录结果]
```

[Java image](../../.github/workflows/java-image.yml) 保留 PR、main 路径过滤及手动验证。新增 deploy-java.yml 进入 Java 过滤范围。PR、手动运行、跳过发布或无摘要均不交付。只传同一次 publish 的 sha 和 digest 给[可复用部署工作流](../../.github/workflows/deploy-java.yml)。不下载其他运行的产物，不继承整组 Secrets。Python 部署仍只跟随 Python image。共享版本脚本或 .gitattributes 改动可触发两套 CI。

仓库变量 `JAVA_CD_ENABLED` 缺省关闭。开关仅在管理员完成全部验收后设为 `true`。主仓库 push、main、调用方工作流路径及 SHA、Environment 审批策略都必须通过；审批后的 release 作业与每次 runner 调用还会重查 `JAVA_CD_ENABLED`。服务器另有独立 root 管理授权 `authorization.json`（默认关闭），两者同时满足才允许新部署，启停与撤销边界见[运行手册](java-cd-operations.md#服务器端部署授权启停与紧急停止)。部署组 `teaching-aid-java-production` 不取消运行中的任务。GitHub 排队不保证每个提交都部署，审批后和发送前都要求候选仍在 main 历史上且未被 Java 变更取代。

## 运行目标

| 服务 | 宿主机 | 容器 | 状态 |
| --- | --- | --- | --- |
| Vue | 5000 对外 | 80 | 后续规划，本阶段未修改 |
| Java | 127.0.0.1:18001 | 8080 | [生产 Compose](../../deploy/java-backend/compose.yaml) 与本地入口一致 |
| Python | 127.0.0.1:18000 | 8000 | 既有配置，保持原状 |
| MySQL | 5001 内网、5010 公网按团队规划 | 现有 | 外部依赖，不新增映射 |
| Redis | 现有 | 现有 | 外部依赖，不新增映射 |

Java 使用项目 `teaching-aid-java`、服务 `backend`、容器 `teaching-aid-java-backend`。生产以 UID/GID 10001 运行，2 CPU、2 GiB、禁止提权、移除全部 capabilities，日志 10 MiB × 3，最多失败重启三次，停止宽限 60 秒。使用独立 data 和 logs 绑定目录。只有服务根和受控模板参与路径解析。开发使用[本地 Compose](../../deploy/java-backend/compose.local.yaml)和命名卷。两者名称和端口相同，必须使用不同 Docker 主机，禁止在生产执行本地启动脚本。

## 互通方案及未执行的改动

[Python 模板](../../deploy/python-service/compose.yaml) 的 python-service 未显式定义网络，使用所属 Compose 默认网络。实际项目名、现场网络和别名未检查。Java 保留自己的默认网络，另接入两个已存在的外部网络。AI 流量走 `teaching-aid-ai`，Redis 流量走 `teaching-aid-java-redis`。生产 `AI_PYTHON_URL=http://teaching-aid-python:8000`。容器内回环只访问自身，不能填宿主机的 18000。

Java 通过外部网络内的 DNS 名 `teaching-aid-redis:6379` 访问独立 Redis，密码仅从服务器 java.env 注入。Java Compose 不管理 Redis 容器和这两个外部网络的生命周期，Python 无需接入 Redis 网络。见[服务器核验步骤](java-server-bootstrap.md#独立-redis-网络)。

待 Python 负责人批准后，在其独立变更中保留 default 并额外连接下列网络。这里只展示拟合并的字段。

```yaml
services:
  python-service:
    networks:
      default: {}
      ai:
        aliases: [teaching-aid-python]
networks:
  ai:
    external: true
    name: teaching-aid-ai
```

涉及 Python 模板和服务器批准副本的重新审核，可能重建容器、短暂停机，并增加双向容器可达性。应限制网络成员并评审接口鉴权、同名别名与 Java 8080 暴露面。变更前由其负责人备份配置并安排恢复窗口。本阶段没有接入真实 Python。获批后在 Java 容器内用 `getent hosts teaching-aid-python` 和 `curl -fsS --max-time 5 http://teaching-aid-python:8000/health` 验证。隔离测试使用同别名 HTTP 替身，不证明 AI 业务契约。

相关文档包括[传输协议](java-cd-protocol.md)、[运维与测试](java-cd-operations.md)、[安全边界](java-cd-security.md)。
