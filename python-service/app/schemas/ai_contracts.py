"""Java → Python 五路同步请求及首选成功响应，对应《AI接口与Python对接说明》第二节。

这些 DTO 可独立校验报文；由将来的业务调用方在组卷与图谱响应上调用 validate_against。
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator
from pydantic.alias_generators import to_camel


class JavaPayload(BaseModel):
    """使用 Java 字段名读写 JSON。校验错误隐藏原始输入。"""

    model_config = ConfigDict(
        alias_generator=to_camel, serialize_by_alias=True, strict=True, hide_input_in_errors=True,
    )


class Answer(JavaPayload):
    qid: str
    type: str
    point: str
    stem: str
    options: list[str]
    correct_answer: JsonValue
    student_answer: JsonValue
    correct: bool
    score: int | float
    time_seconds: int


class Record(JavaPayload):
    paper_id: str
    paper_name: str
    score: int | float
    total: int | float
    accuracy: int | float
    duration_minutes: int
    ts: int
    answers: list[Answer]


class AnalysisRequest(JavaPayload):
    report_type: Literal["analysis", "report"]
    paper_scope: Literal["all", "papers"]
    paper_ids: list[str]
    paper_count: int
    test_records: list[Record]


class Report(JavaPayload):
    full: str


class AnalysisResponse(JavaPayload):
    report: Report


class Question(JavaPayload):
    type: str
    point: str
    stem: str
    options: list[str]
    answer: JsonValue
    score: int | float


class Candidate(Question):
    id: str
    difficulty: str
    analysis: str | None = None


class GenerateRequest(JavaPayload):
    requirement: str
    counts: dict[str, JsonValue]
    difficulty: str
    points: list[str]
    total: int | float | None = None
    question_bank: list[Candidate]


class GenerateResponse(JavaPayload):
    question_ids: list[str]

    @field_validator("question_ids")
    @classmethod
    def unique_ids(cls, ids: list[str]) -> list[str]:
        if len(ids) != len(set(ids)):
            raise ValueError("questionIds 包含重复 ID")
        return ids

    def validate_against(self, request: GenerateRequest) -> None:
        """按本次请求的候选范围核对返回 ID。"""
        if set(self.question_ids).difference(question.id for question in request.question_bank):
            raise ValueError("questionIds 含候选题库之外的 ID")


class ParseRequest(JavaPayload):
    text: str
    default_point: str
    infer_meta: bool


class ParseResponse(JavaPayload):
    questions: list[Question]
    confidences: list[float]
    warnings: list[str]
    raw_text: str

    @model_validator(mode="after")
    def check_confidences(self) -> Self:
        if len(self.questions) != len(self.confidences):
            raise ValueError("confidences 必须与 questions 逐项对齐")
        return self


class MaterialRequest(JavaPayload):
    content: str


class MaterialResponse(JavaPayload):
    title: str
    category: str
    summary: str
    key_points: list[str]


class RelatedQuestion(JavaPayload):
    stem: str
    answer: JsonValue


class Node(JavaPayload):
    id: str
    name: str
    type: Literal["course", "chapter", "point"]
    chapter: str | None = None
    materials: int
    material_names: list[str] = Field(default_factory=list)
    related_questions: list[RelatedQuestion] = Field(default_factory=list)


class GraphRequest(JavaPayload):
    nodes: list[Node]


class Summary(JavaPayload):
    desc: str
    key_points: list[str]
    study_advice: str


class GraphResponse(JavaPayload):
    summaries: dict[str, Summary]
    overview: str

    def validate_against(self, request: GraphRequest) -> None:
        """摘要只能引用本次请求提供的图谱节点。"""
        if self.summaries.keys() - {node.id for node in request.nodes}:
            raise ValueError("summaries 含输入中不存在的节点 ID")
