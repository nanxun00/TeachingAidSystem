"""Java individual student report, independent of the historical AnalysisRequest."""

from typing import Literal

from pydantic import Field, model_validator

from app.contracts.common import Identifier
from app.schemas.ai_contracts import JavaPayload


class StudentAnswer(JavaPayload):
    """Read only analysis facts. Omit question text, options and answer content."""

    answer_id: Identifier
    qid: Identifier
    point: str
    point_id: str
    course_id: str
    full_score: float = Field(gt=0, allow_inf_nan=False)
    got_score: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    correct: bool | None = None
    time_seconds: int | None = Field(default=None, ge=0)


class StudentAttempt(JavaPayload):
    record_id: Identifier
    paper_id: Identifier
    paper_name: str
    ts: int = Field(ge=0)
    full_score: float = Field(ge=0, allow_inf_nan=False)
    earned_score: float = Field(ge=0, allow_inf_nan=False)
    correct_count: int = Field(ge=0)
    question_count: int = Field(ge=0)
    accuracy: float = Field(ge=0, le=100)
    answers: list[StudentAnswer]

    @model_validator(mode="after")
    def check_totals(self) -> "StudentAttempt":
        if any(a.got_score is not None and a.got_score > a.full_score for a in self.answers):
            raise ValueError("单题得分超过满分")
        if self.correct_count > self.question_count or len(self.answers) > self.question_count:
            raise ValueError("作答题数或答对题数超过总题数")
        if self.earned_score > self.full_score:
            raise ValueError("试卷得分超过满分")
        return self


class StudentAnalysisPayload(JavaPayload):
    report_type: Literal["analysis", "report"]
    paper_scope: Literal["all", "papers"]
    paper_ids: list[str]
    paper_count: int = Field(ge=0)
    test_records: list[StudentAttempt]
