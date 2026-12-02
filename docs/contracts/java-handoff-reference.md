# 教学辅助系统 — AI 大模型接口与 Python 端对接说明

> 状态：Java 交接快照，调用方当前行为待核验 ｜ 整理：2026-12-02 ｜ 对象：Java/Python 联调人员

以下保留交接原文。涉及 Java 和前端实现、降级行为及测试数据的陈述来自该快照。当前工作树只有 Python 服务，已验证的离线 DTO 及待确认项见[五路契约](java-python-five-operations.md)。

---



---

## 一、接口总览

| # | 接口 | 方法/路径 | Java Service | Python 路径 | 说明 |
|---|---|---|---|---|---|
| 1 | AI 学情分析（仅学生端） | `POST /edu/ai/analysis` | `EduAiService.analysis()` | `/analysis` | 
| 2 | 智能组卷 | `POST /edu/paper/generate` | `EduAiService.generatePaper()` | `/paper/generate` | 
| 3 | AI 解析题目文本 | `POST /edu/paper/parse` | `EduAiService.parseQuestions()` | `/paper/parse` | 
| 4 | 资料 AI 上传 | `POST /edu/materials/ai-upload` | `EduAiService.parseMaterial()` | `/material/parse` | 
| 5 | 知识图谱 | `GET /edu/graph` | `EduAiService.graph()` | `/graph/summarize` |

---

## 二、逐接口数据流

### 1. AI 学情分析 — `POST /edu/ai/analysis`（仅学生端）

**Controller**：`student/analysis/controller/StudentAnalysisController.java`

- `EduContext.requireStudentId()` 强制当前身份为学生。
- 请求体中的 `scope` 必须是 `student`；若传 `studentId`，必须与当前学生一致。
- `classId` 不再由请求体决定，Java 按当前 `studentId` 查本人测试记录。

**前端请求**（`student/learning-analysis.vue`、`student/ai-report-demo.vue`）：

```json
POST /edu/ai/analysis
{
  "scope": "student",
  "reportType": "analysis",
  "paperScope": "papers",
  "paperIds": ["p1", "p2"]
}
```

- `paperScope="all"`：全部试卷，前端传 `paperIds: []`。
- `paperScope="papers"`：指定试卷，前端传所选试卷的 `paperIds`。
- 缺省时 Java 按 `paperIds` 是否为空自动推断；`reportType` 可为 `analysis` / `report`。

**Java 查库**：按 `studentId` 查本人 `edu_record`；若为 `papers` 且 `paperIds` 非空，再按这些试卷 ID 过滤；若为 `all` 则分析该学生全部测试记录。解析 `items` JSON 中的逐题作答，并按 `qid` 关联 `edu_question` 补出题干、选项、正确答案。指定试卷时不会混入其他试卷的记录。

**实际发给 Python 的报文**：

```json
POST http://127.0.0.1:8001/analysis
{
  "reportType": "analysis",
  "paperScope": "papers",
  "paperIds": ["p1", "p2"],
  "paperCount": 2,
  "testRecords": [
    {
      "paperId": "p1",
      "paperName": "数据结构期中考试卷",
      "score": 15,
      "total": 20,
      "accuracy": 75,
      "durationMinutes": 12,
      "ts": 1774000000000,
      "answers": [
        {
          "qid": "q1",
          "type": "single",
          "point": "数据结构基本概念",
          "stem": "数据结构是一门研究什么内容的学科？",
          "options": ["数据元素之间的关系", "计算机硬件", "操作系统", "编程语言"],
          "correctAnswer": "A",
          "studentAnswer": "A",
          "correct": true,
          "score": 5,
          "timeSeconds": 120
        },
        {
          "qid": "q2",
          "type": "single",
          "point": "顺序表与链表",
          "stem": "在单链表中删除结点 p 的后继结点，需要修改的指针是？",
          "options": ["p->next", "p->next->next", "p", "head"],
          "correctAnswer": "B",
          "studentAnswer": "A",
          "correct": false,
          "score": 0,
          "timeSeconds": 150
        }
      ]
    }
  ]
}
```

> 报文只有试卷范围（`paperScope`/`paperIds`/`paperCount`）、`reportType` 和测试答题快照，没有学生姓名/ID/班级等身份信息。`paperIds` 是业务试卷 ID，不是用户身份；学生姓名、班级只用于 Java 端查库与权限控制。

**Python 期望返回**（大模型只返回一段文字）：

```json
{"report": {"full": "本次测试整体正确率 75%，顺序表与链表掌握较弱，建议重点复习……"}}
```

也兼容 `{"full": "..."}`、`{"text": "..."}` 或纯文本响应。Java 统一归一化为 `report.full` 返回；Python 不可用或无有效文本时 `report.full` 为空，前端会回退到本地规则生成的报告文字。

---

### 2. 智能组卷 — `POST /edu/paper/generate`

**Controller**：`student/paper_gen/controller/StudentPaperGenController.java`

- 前端 `student/paper-gen.vue` 传 `requirement`，后端优先读 `requirement`，并兼容旧的 `prompt` 字段。
- `classId` 从当前学生档案读取，只用于 Java 过滤 `edu_question`，不发给 Python。

**前端请求**：

```json
POST /edu/paper/generate
{ "requirement": "生成一份数据结构期中模拟卷，侧重链表" }
```

**Java 查库**：只读取 `edu_question` 中学生个人题库（`classId=当前学生 ID`，不要求 `published`）。未绑定班级的学生同样有自己的题库；题库为空时不调用 Python。

**实际发给 Python 的报文**：

```json
POST http://127.0.0.1:8001/paper/generate
{
  "requirement": "生成一份数据结构期中模拟卷，侧重链表",
  "counts": {},
  "difficulty": "",
  "points": [],
  "total": null,
  "questionBank": [
    {
      "id": "q1",
      "type": "single",
      "point": "数据结构基本概念",
      "difficulty": "easy",
      "score": 5,
      "stem": "数据结构是一门研究什么内容的学科？",
      "options": ["数据元素之间的关系", "计算机硬件", "操作系统", "编程语言"],
      "answer": "A",
      "analysis": null
    },
    {
      "id": "q2",
      "type": "single",
      "point": "顺序表与链表",
      "difficulty": "medium",
      "score": 5,
      "stem": "在单链表中删除结点 p 的后继结点，需要修改的指针是？",
      "options": ["p->next", "p->next->next", "p", "head"],
      "answer": "B",
      "analysis": null
    }
  ]
}
```

> `questionBank` 是 Java 从数据库读取的已有试题快照。Python 只能从中选 ID，不能返回快照之外的题目；Java 会用候选 ID 集合过滤 Python 返回值，再回查数据库补全题目详情。

**Python 期望返回**：

```json
{
  "questionIds": ["q2", "q1"]
}
```

也兼容 `ids` / `selectedIds` / `questions[].id` / `questions[].qid`。返回体中的 `name` 不会被读取，试卷名以 Java 端传入的 `name` 为准（缺省“智能组卷”）。Java 返回：

```json
{
  "questions": [ /* 从 edu_question 回查补全的题目对象 */ ],
  "name": "数据结构期中模拟卷",
  "msg": ""
}
```

Python 不可用或没返回有效题目时，`questions` 为空、`msg` 给出提示，前端会引导用户到「检索组卷」手工选题。

---

### 3. AI 解析题目文本 — `POST /edu/paper/parse`

**Controller**：`teacher/questions/controller/TeacherQuestionController.java`（教师/学生均可调用）

**前端请求示例**：

```http
POST /edu/paper/parse?classId=&text=1.+下列关于栈的说法正确的是%EF%BC%9F+A.+先进先出+B.+先进后出+%E7%AD%94%E6%A1%88%EF%BC%9AB
```

**实际发给 Python 的报文**（`classId` 不转发）：

```json
POST http://127.0.0.1:8001/paper/parse
{
  "text": "1. 下列关于栈的说法正确的是？ A. 先进先出 B. 先进后出 答案：B",
  "defaultPoint": "",
  "inferMeta": true
}
```

**期望返回**：

```json
{
  "questions": [
    {
      "type": "single",
      "stem": "下列关于栈的说法正确的是？",
      "options": ["先进先出", "先进后出"],
      "answer": "B",
      "point": "栈的应用",
      "score": 5
    }
  ],
  "confidences": [0.95],
  "warnings": [],
  "rawText": "1. 下列关于栈的说法是正确的？..."
}
```

Python 不可用时返回空题目列表和 `warnings: ["AI 解析服务暂不可用"]`。

---

### 4. 资料 AI 上传 — `POST /edu/materials/ai-upload`

**Controller**：`teacher/knowledge/controller/TeacherKnowledgeController.java`

**流程**：教师提交待上传内容 → Java 先落一条 `published=0` 的资料 → 把内容转发 Python 整理 → Java 用返回结果更新 `edu_material` 的 `name`/`cat`/`content` → 返回 `{material, parsed}` 给前端显示。

**前端请求**（`api/edu.ts` 的 `aiUploadMaterial`）：

```json
POST /edu/materials/ai-upload
{
  "classId": "c1",
  "cat": "k-cat1",
  "content": "第一章 数据结构概述\n1.1 数据元素：数据是信息的载体……"
}
```

同时兼容旧字段名 `text`。`classId`、`cat` 由 Java 用于落库和权限范围，不发给 Python。

**实际发给 Python 的报文**：

```json
POST http://127.0.0.1:8001/material/parse
{
  "content": "第一章 数据结构概述\n1.1 数据元素：数据是信息的载体……"
}
```

**期望返回**：

```json
{
  "title": "数据结构概述",
  "category": "数据结构基本概念",
  "summary": "本章介绍数据、数据元素与数据结构的基本概念，重点理解逻辑结构与存储结构的区别。",
  "keyPoints": ["数据元素", "逻辑结构", "存储结构"]
}
```

Java 映射：`title → material.name`、`category → material.cat`、`summary → material.content`；`keyPoints` 随 `parsed` 返回给前端。Python 不可用时保留原始 `content`，并在 `parsed.warnings` 中提示。


---

### 5. 知识图谱 — `GET /edu/graph` + `POST /edu/graph/generate`

**设计原则**：架构（节点、边）由 Java 从 `edu_course`/`edu_chapter`/`edu_point`/`edu_material`/`edu_question` 构建；节点描述、学习建议等内容由 Python 大模型生成。

**实际发给 Python 的报文**（只有业务快照）：

```json
POST http://127.0.0.1:8001/graph/summarize
{
  "nodes": [
    {
      "id": "k-cat1",
      "name": "数据结构基本概念",
      "type": "point",
      "chapter": "ch-1",
      "materials": 2,
      "materialNames": ["数据结构绪论.ppt", "基本概念习题.pdf"],
      "relatedQuestions": [
        {"stem": "数据结构是一门研究什么内容的学科？", "answer": "数据元素之间的关系"}
      ]
    }
  ]
}
```

`classId`、`courseId` 只用于 Java 端过滤，不进入 payload。

**点击“生成知识图谱”时 `POST /edu/graph/generate` 期望返回（随后合并到页面）**：

```json
{
  "summaries": {
    "k-cat1": {
      "desc": "数据结构是研究数据元素及其关系的学科，本章重点是逻辑结构与存储结构的区别。",
      "keyPoints": ["数据元素", "逻辑结构", "存储结构"],
      "studyAdvice": "结合绪论课件理解抽象数据类型，再完成 2 道基础选择题巩固。"
    }
  },
  "overview": "本课程共 3 章 5 个知识点，建议按章节顺序学习。"
}
```

**生成后页面持有的完整数据**（Java 架构 + Python 内容合并；初始 `GET /edu/graph` 的 `contents={"summaries":{}}`；学生端范围为个人命名空间）：

```json
{
  "nodes": [
    {"id": "course-1", "name": "数据结构", "type": "course", "materials": 0},
    {"id": "ch-1", "name": "第一章 绪论", "type": "chapter", "chapter": "course-1", "materials": 0},
    {"id": "k-cat1", "name": "数据结构基本概念", "type": "point", "chapter": "ch-1", "materials": 2},
    {"id": "k-cat2", "name": "顺序表与链表", "type": "point", "chapter": "ch-1", "materials": 1}
  ],
  "edges": [
    {"from": "course-1", "to": "ch-1", "type": "solid"},
    {"from": "ch-1", "to": "k-cat1", "type": "solid"},
    {"from": "ch-1", "to": "k-cat2", "type": "solid"}
  ],
  "contents": {
    "summaries": {
      "k-cat1": {
        "desc": "数据结构是研究数据元素及其关系的学科，本章重点是逻辑结构与存储结构的区别。",
        "keyPoints": ["数据元素", "逻辑结构", "存储结构"],
        "studyAdvice": "结合绪论课件理解抽象数据类型，再完成 2 道基础选择题巩固。"
      },
      "k-cat2": {
        "desc": "顺序表支持随机访问，链表插入删除更灵活。",
        "keyPoints": ["顺序存储", "链式存储"],
        "studyAdvice": "对比两种结构的插入/查找复杂度。"
      }
    },
    "overview": "本课程共 3 章 5 个知识点，建议按章节顺序学习。"
  }
}
```

节点字段：`type` 为 `course`/`chapter`/`point`，`chapter` 指向父节点 ID，`materials` 是该知识点下的资料数量；边一律为 `type: "solid"` 的父子连线。`contents.summaries` 按节点 ID 索引，由 Python 生成；Python 不可用时 `contents={"summaries":{}}`，架构照常返回。

**前端**：`student/graph.vue` 初始调用 `GET /edu/graph` 只取架构；点击“生成知识图谱”才调用 `POST /edu/graph/generate` 请求大模型，并把返回的 `contents` 合并显示。页面顶部显示 `overview`，右侧节点详情展示 `desc`、`keyPoints`、`studyAdvice`；没有摘要时 `desc` 回退到本地模板文字。图表页已移除 `scope:'graph'` 的学情分析调用。

---



## 三、数据参考（数据库测试案例）

| 表 | 实际数据 |
|---|---|
| `edu_student` | c1-s1 李华，班级 c1 |
| `edu_class` | c1 软件工程 2201 班 |
| `edu_paper` | p1 数据结构期中考试卷（ids=[q1,q2,q3]）、p2 期末考试卷（ids=[q4,q5]） |
| `edu_question` | q1–q5，字段含 `type`/`point`/`difficulty`/`score`/`options`(JSON)/`answer` |
| `edu_point` | k-cat1 数据结构基本概念、k-cat2 顺序表与链表、k-cat3 栈的应用 等 5 个 |
