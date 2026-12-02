# TASK-002 候选题库快照与确定性输入校验

> 历史任务与验收回执。文件名和路径按任务记录日理解，现行路径见[项目文档索引](../../README.md)。

2026-12-01 已完成实现和本地测试，待审核。分支为 `dev/python-request-tracing`，基线为 `c71bf7a` 及当时的工作树。需求对应 FR-QB 的候选题输入校验和 FR-PG 的候选范围约束。

## 目标与改动文件

为后续组卷用例提供函数 `validate_candidate_bank(request: GenerateRequest) -> CandidateSnapshot`。调用方可以判断候选集是否可用于下一步，并按原始索引定位全部 ID 问题。

| 服务内路径 | 实际改动 |
|---|---|
| `app/modules/paper_generation/candidate_validation.py` | 新增快照、结构化诊断和校验函数 |
| `tests/test_candidate_validation.py` | 新增 9 项合成数据测试，含参数化案例 |
| `docs/tasks/TASK-002.md` | 新增本任务卡和回执 |
| `docs/evaluation.md`、`docs/progress.md` | 追加验证证据和交接记录 |

## 数据处理与判定

1. 入口接收已通过既有 DTO 校验的请求。逐项深拷贝 `request.question_bank`，按原顺序保留全部 `Candidate`，包括有问题的行。快照的 `candidates` 属性每次返回独立副本，源请求和调用方后续修改嵌套答案、选项均与快照隔离。
2. 按输入顺序扫描，逐行检查 ID。空白检查使用 `id.strip()`。含非空白字符的 ID 保留原串并精确匹配，包括首尾空白和大小写。
3. 每个非空 ID 都以首次出现的行为比较基准。比较 DTO 中实际设置的字段，保留缺省与显式 null、数组顺序及 JSON 值类型。对象键顺序忽略，数字按 DTO 序列化后的表示比较。规则仅用于诊断重复行，题型、答案、分值和 `counts` 的业务解释留给相应任务。
4. `candidate_count` 为输入行数，`valid_candidate_count` 为 ID 非空且在本请求中只出现一次的行数。出现任何问题即令 `can_proceed` 为假，即使仍有部分有效题目。非空且无问题时方可继续，后续仍需验证组卷约束。

| 问题代码 | 触发条件 | 定位 |
|---|---|---|
| `EMPTY_BANK` | 输入候选数为零 | 全库问题，`index`、`question_id` 和 `first_index` 均为 None |
| `EMPTY_ID` | ID 为空串或全部为空白 | 当前行的零基索引和原始 ID |
| `DUPLICATE_ID` | 与同 ID 首行内容一致 | 当前行索引、原始 ID、首行索引 |
| `CONFLICTING_ID` | 与同 ID 首行内容不同 | 当前行索引、原始 ID、首行索引 |

组卷输出沿用 `GenerateResponse` 的唯一性校验及 `response.validate_against(request)` 的候选范围校验，传入生成该快照时的同一份原始请求。上述问题代码仅供 Python 领域调用方使用。

## 测试用例与实测结果

| 测试场景 | 断言 |
|---|---|
| 合法候选及空库 | 原顺序和完整 ID 保留；合法候选可继续，空库阻止继续 |
| 混合错误，重复执行 | 空串、纯空白、三次以上同 ID、内容冲突和正常题共存。两次调用的问题列表逐项相同，7 行中仅 1 行有效，输入序列化前后一致 |
| 同 ID 内容比较（4 例） | 对象键重排仍为重复；布尔与数字、数组顺序、缺省与显式 null 各能区分 |
| 快照隔离 | 改动读取副本的 ID 和嵌套答案、清空源请求的选项和题库后，快照仍保留原值 |
| 输出 IDs | 本请求内的选择通过，换成另一份不含该题的请求会报错，响应内重复 ID 会报错 |

在 `python-service/` 现有 Python 3.12.15 环境运行。以下 pytest 命令均以 `uv run --locked --offline --no-sync` 执行，退出码均为 0。

| 验证 | 命令或方法 | 结果 |
|---|---|---|
| 开发前基线 | `pytest -q` | 36 通过，1.47 秒 |
| 候选快照 | `pytest -q tests/test_candidate_validation.py` | 9 通过，0.03 秒 |
| 五路离线契约 | `pytest -q tests/test_ai_contracts.py` | 17 通过，0.02 秒 |
| 开发后全量 | `pytest -q` | 45 通过，0 失败，0 跳过，1.45 秒，含独立 Uvicorn 进程测试 |
| 完整 OpenAPI | 开发前后比较 `sha256(json.dumps(create_app().openapi(), sort_keys=True).encode())` 的十六进制摘要 | 两次均为 `658ea7ce80a119605383d829bc210878f2c792c2d02fab717b41563cabe16e87`。操作为 `GET /health`、`GET /api/v1/info` |

## 未解决问题与后续任务

Java 实际报文中的非空 `counts`、各题型答案、总分精度和不可行时的 HTTP 降级仍待双方核实。本轮覆盖 Python 内部候选输入，真实 Java HTTP 联调尚待执行。

建议下一项评审 TASK-003「组卷蓝图与独立约束验证器」。可复用本快照与输出 ID 校验，用可人工复算的样例定义题量、总分及不可行诊断，具体规则按双方已确认的口径进入实现。
