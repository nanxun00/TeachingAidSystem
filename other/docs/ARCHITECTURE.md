# 系统架构

## 目标职责边界（已确定待开发）

```mermaid
flowchart LR
    User[教师 / 学生 / 审核员 / 管理员] --> Web[Web 前端]
    Web --> Java[Java 业务后端]
    Java --> Python[Python AI 服务]
    Java --> Business[(业务数据)]
```

该图表示目标边界，不表示已完成集成。当前只有可独立启动的 Python 服务骨架。

Java 负责认证授权、课程、考试、成绩与业务状态；Python 负责 AI 能力计算。未来 Python 获取业务数据应通过受权限控制的 Java API，不能让模型任意访问数据库。浏览器是否经网关路由、异步任务与服务鉴权尚待确定；今天不开放 CORS 业务配置。

## Python 服务（已实现）

FastAPI 已提供 `GET /health` 进程探测与 `GET /api/v1/info` 元数据查询。两者可独立运行，`JAVA_SERVICE_URL` 目前仅作配置。现行 JSON 契约和错误码见 [Python API 设计](../../python-service/docs/API_DESIGN.md)。

## 跨服务演进

**已确定待开发。** Java 提供授权后的课程、作答和成绩数据。Python 随具体用例增加领域模块和外部适配器，返回证据或建议。服务内的数据流、模型接入和任务恢复设计见 [Python 服务架构](../../python-service/docs/ARCHITECTURE.md)。

**候选方案。** 委托凭据格式、双向请求路径、异步任务协议与存储选型待评审。首个建议联调场景是师生查询本课程课件并打开带版本的原文引用。
