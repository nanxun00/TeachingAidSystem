# PLATFORM-002-BATCH-1 公共 Python 底座第一批

> 历史任务与验收回执。文件名和路径按任务记录日理解，现行路径见[项目文档索引](../../README.md)。

2026-12-01 已完成实现和本地验证，待技术负责人审核。基线为 `dev/python-request-tracing` 分支 `c71bf7a` 及已有工作树。使用 Python 3.12.15 和项目锁定环境。

## 实际文件

以下路径相对 `python-service/`。

| 用途 | 新增 | 增量修改 |
|---|---|---|
| 领域修复 | | `app/modules/paper_generation/candidate_validation.py`、`tests/test_candidate_validation.py` |
| 公共契约 | `app/contracts/__init__.py`、`common.py`、`identity.py`、`resources.py`、`tasks.py`（均在同一包） | |
| 协议与安全 | `app/api/responses.py`、`app/core/exceptions.py`、`app/core/security.py` | |
| 公共回归 | `tests/contract/test_platform_contracts.py`、`tests/contract/test_platform_responses.py`、`tests/contract/test_platform_security.py`、`tests/fakes/security.py` | |
| 文档 | `docs/tasks/PLATFORM-002-BATCH-1.md` | `docs/README_文档索引.md`、`docs/02_Python数据契约文档.md`、`docs/03_Python_Service接口文档.md`、`docs/04_Python开发规范文档.md`、`docs/api-contracts.md`（区分快照和原始报文核验）、`docs/progress.md`、`docs/evaluation.md` |

## 已实现并测试

- 候选快照持有独立题目副本和冻结 ID 集合。输出使用 `snapshot.validate_output_ids(response.question_ids)`。失败快照拒绝输出；检查整串精确匹配及重复 ID。对照 TASK-002 保留初始扫描次序、问题索引与公开访问器。
- 新平台 Contract 覆盖 Envelope、公共错误、分页、服务/用户/委托、资源、解析、块与检索证据，以及三种任务类型。资源版本和来源定位在上下游共用。UTC、字段别名、必填/可空和事件 payload 在 Python 边界校验。
- 新平台操作显式选择 `platform_router()`，成功调用 `success(result)`，异常按类型映射 HTTP 状态和安全摘要。请求 ID 复用既有 ContextVar。生产应用工厂沿用两个系统 GET。
- 服务凭据与委托凭据分别进入 IdentityVerifier。委托同时绑定服务、用户、动作和资源。授权入口检查有效期、请求 ID 及精确范围，随后调用 ResourceAuthorizer。只有授权成功才返回用户供业务使用。缺验证配置或权限不足时拒绝；合成替身位于测试目录。
- API 负责校验与协议转换。领域 Service 返回公共结果，后续 Worker 可经重新授权调用同一 Service。跨模块使用公开方法，网络/存储 I/O 采用 async/await，确定性计算使用普通函数。

## 验收回执

| 检查 | 实测结果 |
|---|---|
| 全量 pytest | 指定命令开发前 45 项通过，开发后 71 项通过。新增 26 项，其中公共数据 11 项、响应 10 项、身份/授权 3 项、候选快照 2 项 |
| 生产 HTTP | 全量套件中的 Uvicorn 子进程通过本机回环请求检查 `/health`、`/api/v1/info`、`/openapi.json` 和 `/docs`。系统 GET 使用原三字段，响应头回传请求 ID |
| OpenAPI | 两次从标准应用工厂生成完整 schema，SHA-256 均为 `658ea7ce80a119605383d829bc210878f2c792c2d02fab717b41563cabe16e87`。只有两个系统 GET |
| 五路与快照 | 两文件合计 28 项通过，包含五路离线 DTO 的 17 项。既有报文的缺省/null、引用范围及诊断顺序继续受回归覆盖 |
| 敏感信息与拒绝路径 | 测试专用路由覆盖伪造正文字段、凭据缺失、跨资源、撤权、无配置、错误正文脱敏及 requestId 头体相等 |

具体命令、退出码和覆盖边界见[评测账本](../../development/python-evaluation.md)。

## 后续接入条件

IdentityVerifier 和 ResourceAuthorizer 的生产实现、凭据载体及委托协议待 Java 团队确认。任务对象与事件已可离线序列化，持久化、迁移、投递、Worker、SSE 传输与重放待 Task Runtime 批次。模型、Java HTTP 客户端及组卷算法按各自后续任务排期。本批联调范围为本地 Python、测试替身及系统 HTTP。
