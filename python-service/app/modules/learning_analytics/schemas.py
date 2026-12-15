"""Learning Analytics 内部 Schema；Java 传输 DTO 尚待联调确认。"""

from typing import Literal

from pydantic import Field, model_validator

from app.contracts.common import Contract, Identifier
from app.contracts.resources import RetrievalEvidence
from app.modules.paper_generation.schemas import CandidateQuestion


class AnswerRecord(Contract):
    """去身份化的作答事实；字段缺失必须报告，不从答案文本推测。"""

    answer_record_id: Identifier
    exam_id: Identifier
    question_id: Identifier
    submitted_at_ms: int = Field(ge=0)
    is_correct: bool | None = None
    earned_score: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    max_score: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    duration_seconds: int | None = Field(default=None, ge=0)
    difficulty: str | None = None
    knowledge_point_ids: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def score_does_not_exceed_maximum(self) -> "AnswerRecord":
        if self.earned_score is not None and self.max_score is not None:
            if self.earned_score > self.max_score:
                raise ValueError("earnedScore must not exceed maxScore")
        return self


class KnowledgeRelationInput(Contract):
    relation_id: Identifier
    source_knowledge_point_id: Identifier
    target_knowledge_point_id: Identifier
    relation_type: Literal["PREREQUISITE", "RELATED", "PARALLEL"]
    status: Literal["CONFIRMED", "PENDING_CONFIRMATION", "REJECTED"]


class LearningAnalysisInput(Contract):
    course_id: Identifier
    scope: Literal["STUDENT", "CLASS"]
    answer_records: tuple[AnswerRecord, ...]
    knowledge_relations: tuple[KnowledgeRelationInput, ...] = ()
    resource_evidence_by_knowledge_point: dict[str, tuple[RetrievalEvidence, ...]] = Field(default_factory=dict)
    practice_candidates: tuple[CandidateQuestion, ...] = ()

    @model_validator(mode="after")
    def answer_record_ids_are_unique(self) -> "LearningAnalysisInput":
        ids = [record.answer_record_id for record in self.answer_records]
        if len(ids) != len(set(ids)):
            raise ValueError("answerRecordIds must be unique within the snapshot")
        return self


class MasteryItem(Contract):
    knowledge_point_id: Identifier
    accuracy: float | None = None
    score_rate: float | None = None
    difficulty_weighted_score: float | None = None
    average_duration_seconds: float | None = None
    trend: float | None = None
    sample_count: int = Field(ge=0)
    insufficient_data: bool
    missing_fields: tuple[str, ...] = ()


class WeaknessFinding(Contract):
    knowledge_point_id: Identifier
    score_rate: float | None = None
    sample_count: int = Field(ge=0)
    source_question_ids: tuple[Identifier, ...]
    source_answer_record_ids: tuple[Identifier, ...]
    confidence: Literal["LOW", "MEDIUM", "HIGH"]


class PrerequisiteFinding(Contract):
    weak_knowledge_point_id: Identifier
    prerequisite_knowledge_point_id: Identifier
    relation_id: Identifier
    relation_status: str
    possible_upstream_cause: bool
    evidence_question_ids: tuple[Identifier, ...]
    explanation: str


class LearningRecommendation(Contract):
    recommendation_type: Literal["RESOURCE", "PRACTICE"]
    target_id: Identifier
    knowledge_point_id: Identifier
    reason: str
    source_answer_record_ids: tuple[Identifier, ...] = ()
    retrieval_evidence: RetrievalEvidence | None = None
    practice_question: CandidateQuestion | None = None


class LearningPlanStep(Contract):
    sequence: int = Field(ge=1)
    knowledge_point_id: Identifier
    score_rate: float | None = None
    reason: str
    source_answer_record_ids: tuple[Identifier, ...]
    resource_evidence_ids: tuple[Identifier, ...] = ()
    practice_question_ids: tuple[Identifier, ...] = ()


class LearningPlan(Contract):
    course_id: Identifier
    steps: tuple[LearningPlanStep, ...]
    warnings: tuple[str, ...] = ()


class LearningAnalysisReport(Contract):
    analysis_id: Identifier
    scope: Literal["STUDENT", "CLASS"]
    course_id: Identifier
    source_exam_ids: tuple[Identifier, ...]
    source_answer_record_ids: tuple[Identifier, ...]
    mastery_items: tuple[MasteryItem, ...]
    weaknesses: tuple[WeaknessFinding, ...]
    prerequisite_findings: tuple[PrerequisiteFinding, ...]
    recommendations: tuple[LearningRecommendation, ...]
    learning_plan: LearningPlan
    data_range_ms: tuple[int, int] | None = None
    warnings: tuple[str, ...] = ()
    algorithm_version: str = "baseline-1.0.0"
