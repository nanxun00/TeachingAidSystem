# 组卷与学情分析首版

> 状态：进行中（模块内部基线已实现，待负责人审核与 Java 联调）｜更新：2026-12-21｜范围：成员 D

本文记录 `paper_generation` 与 `learning_analytics` 的首版模块行为。代码位于 `app/modules/`；公共 HTTP DTO、路由与跨团队契约保持不变。项目目录采用 `python-service/`，是仓库当前目录规范对任务书中 `python-backend/` 的映射。

跨模块对齐使用仓库级 [D 模块接口清单](../../../../docs/contracts/python-d-module-contract.md)；该清单区分当前内部实现与待 A/B/Java 确认的传输契约。

## 智能组卷

`PaperGenerationService.generate(candidates, constraints)` 接受调用方提供的候选快照和内部 `PaperConstraint`，返回 `PaperGenerationResult`。候选题 ID、题型、分值、课程、状态、难度和知识点 ID 均来自输入；模块不访问 Java 数据库，也不保存或发布正式试卷。

总分（按输入十进制精度精确相加）、各题型数量、必考知识点覆盖、候选集归属、题目唯一性和显式的套卷重复率是硬约束。难度目标比例是软目标，仅产生偏差提示。非法约束、候选不足、知识点缺口、无解和搜索预算耗尽均给出诊断；预算耗尽不会被表述成已证明无解。候选输入重复 ID 时拒绝求解。

当前求解器是有节点预算的确定性深度优先搜索，按难度目标、必考知识点关联和候选 ID 排序；生成多套试卷时会在搜索过程中提前剪枝超出重合率上限的分支，不引入新依赖。测试覆盖 500 道混合题型候选、知识点与难度目标，以及双套卷 20% 重合限制；本机场景耗时低于 0.01 秒。该测试是合成场景性能检查，不代表所有约束组合下都能在 10 秒内找到解。超过搜索预算时要求调用方/教师调整输入后重试，不会放宽硬约束。

`random_seed` 仅记录在草稿结果中，首版算法本身不使用随机数；同一输入产生可复现选择及草稿 ID。候选分值精度沿用 Java 输入，没有自行设定小数位数。

## 学情分析

`LearningService.analyze(snapshot)` 只分析调用方提供的去身份化 `AnswerRecord`、图谱关系、按知识点匹配的检索证据和练习候选，不访问 Java 数据库、图数据库或检索存储。重复作答记录 ID、已得分超过满分的记录会被拒绝。

报告包含正确率、得分率、难度加权得分率、平均耗时、按作答时间前后半段计算的趋势、样本数、缺失字段、薄弱知识点及其来源题目/作答记录，并生成带来源与练习/资源 ID 的学习计划。已确认先修边用于排序；检测到关系环路时不作因果解释。样本不足明确标记。默认薄弱阈值 0.60、最低样本 3 道均为可配置的首版基线，需教研确认，不能视为正式评分标准。

先修关系只有在图谱输入标记为 `CONFIRMED` 且先修点自身表现偏弱时才报告“可能上游原因”；待确认关系只显示为线索，不作事实判断。资源推荐只使用调用方按知识点关联的真实 `RetrievalEvidence`；练习推荐只使用同课程、有效且显式包含该知识点 ID 的题目候选。没有证据或练习时不造内容，并在报告中提示。

Service 不调用 LLM；自然语言解释、可信权限上下文、真实 Java 分页、生产 A/B Service 装配、历史试卷及 AB 卷联调均待后续对接。输入快照必须先由可信上游按资源范围授权，不能把请求体里的学生 ID 当作权限凭据。

## 调用边界与联调准备

当前模块只提供 Python Service 和内部 Pydantic Schema，没有注册生产 HTTP 路由。不要让 Java/前端直接把下列内部字段当作已冻结的 JSON 协议；HTTP 路径、鉴权、响应包装和错误码需由双方按公共契约另行确认。

| 数据 | 权威提供方 | D 模块使用方式 |
|---|---|---|
| 候选题 ID、题型、分值、难度、知识点 ID、有效状态、课程 ID | Java | 映射成 `CandidateQuestion`；保留原始业务 ID 和候选集版本 |
| 总分、各题型数量、必考知识点、难度目标、历史题目集与重复率 | Java/教师流程 | 映射成 `PaperConstraint`；硬约束不能在适配层放宽 |
| 作答 ID、考试/题目 ID、得分/满分、正确性、耗时、提交时间、难度、知识点 ID | Java | 先按权限提供去身份化 `AnswerRecord` 快照；缺字段留空并报告 |
| 确认状态的知识点先修关系 | B | 将公开查询结果适配成 `KnowledgeRelationInput`；未确认关系保留状态 |
| 课程资源检索证据及来源定位 | A | 由知识点 ID 映射到 `RetrievalEvidence`，不使用没有来源定位的摘要 |
| 正式试题、正式试卷、正式成绩、学情档案和权限范围 | Java | D 只返回草稿和报告，Java 负责保存、授权和发布 |

仓库现有 Java 五路 DTO 只包含旧版同步快照：组卷题目缺课程/知识点 ID 等正式语义；学情记录缺作答记录 ID 与知识点 ID。不要凭文本名称猜 ID，也不要为正式记录伪造权威 ID。真实适配需 Java 团队提供已确认 DTO、脱敏请求样例及错误/空数据行为。队友暂未提供接口时，使用 `tests/fixtures/paper_learning/` 的合成样例运行，不等待他人完成模块。

本地 Service 调用形状（伪代码，非 HTTP 协议）：

```python
paper_result = PaperGenerationService().generate(candidate_snapshot, constraints)
learning_report = LearningService().analyze(authorized_learning_snapshot)
```

Java 应校验权限后提供候选/作答快照，接收 `PaperGenerationResult` / `LearningAnalysisReport`，由 Java 决定保存与展示。前端只展示结构化指标、冲突诊断、引用来源与建议，不自行重算算法。

## 课程分析与教师组卷

从 [Java 作答适配](../../../app/modules/learning_analytics/java_snapshot.py) 构造授权快照，交给 [课程分析](../../../app/modules/learning_analytics/workflow.py) 查询 B 的先修关系和 A 的资料。教师侧通过 [候选题适配](../../../app/modules/paper_generation/java_snapshot.py) 传入筛选后的题目和明确分值要求。参数与限制见接口清单第 3.3 节。可在服务目录执行 `uv run --locked pytest -q tests/test_d_course_workflow.py` 复现内存联调。

## 验证

Java 端组卷消费单套题目编号，个人学情消费报告文字。调用方式和合成输入输出见[返回适配说明](../../../../docs/contracts/python-d-module-contract.md#34-java-返回适配与限制)。在以下命令中，第一条同时检查 Java 返回格式和 A/B/D 离线协作。

在 `python-service/` 执行：

```bash
uv run --locked pytest -q tests/test_d_java_responses.py tests/test_d_course_workflow.py tests/test_paper_generation.py tests/test_learning_analytics.py tests/contract/test_knowledge_graph_interfaces.py
uv run --locked pytest -q
```

当前实现与实测范围见[Python 进度](../../../../docs/development/python-progress.md)和[评测账本](../../../../docs/development/python-evaluation.md)。


### 新版学生作答

[合成 JSON](../../../tests/fixtures/paper_learning/java_student_analysis.json) 包含 request 和 response。基础分析调用 StudentAnalysisRequest.model_validate(payload).analyze，带课程资料的异步调用见[接入审核稿](../../../../docs/contracts/python-d-module-contract.md#java-新版个人学情接入审核稿)。两者均需调用方预先核验记录归属。服务目录执行 `uv run --locked pytest -q tests/test_d_java_analysis.py tests/test_d_course_workflow.py`。

### 教师组卷 HTTP 联调

[公共契约和启动命令](../../../../docs/contracts/java-python-five-operations.md#教师组卷扩展)适用于 Java 传入 constraints 和 candidates 的教师单套组卷。独立工厂 create_teacher_app 复用系统异常处理和请求追踪。学生旧版仍沿用原数据模型。

### 统一应用接入（2026-12-24）

在启动 app.main:app 前设置 ENABLE_PAPER_LEARNING_ROUTES=true，按[公共契约](../../../../docs/contracts/java-python-five-operations.md#教师组卷扩展)调用 /paper/generate/teacher 和 /analysis。旧独立工厂仅保留早期测试用途。
