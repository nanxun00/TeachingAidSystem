"""内部智能组卷 Schema；不扩展未确认的 Java 公共 DTO。"""

from typing import Literal

from pydantic import Field

from app.contracts.common import Contract, Identifier


class CandidateQuestion(Contract):
    """Java 在调用边界提供的单道候选题快照。"""

    question_id: Identifier
    question_type: Identifier
    score: float = Field(gt=0, allow_inf_nan=False)
    difficulty: str | None = None
    knowledge_point_ids: tuple[Identifier, ...] = ()
    active: bool = True
    course_id: str | None = None


class PaperConstraint(Contract):
    """硬条件与优化目标分开；当前未明确的条件不能被自动放宽。"""

    course_id: Identifier
    candidate_set_version: str | None = None
    total_score: float = Field(gt=0, allow_inf_nan=False)
    duration_minutes: int | None = Field(default=None, ge=1)
    question_count_by_type: dict[Identifier, int]
    required_knowledge_point_ids: tuple[Identifier, ...] = ()
    knowledge_point_scores: dict[Identifier, float] = Field(default_factory=dict)
    knowledge_point_ratios: dict[Identifier, float] = Field(default_factory=dict)
    scoring_point_by_question: dict[Identifier, Identifier] = Field(default_factory=dict)
    target_difficulty_ratio: dict[str, float] = Field(default_factory=dict)
    previous_question_sets: tuple[tuple[Identifier, ...], ...] = ()
    max_overlap_ratio: float | None = Field(default=None, ge=0, le=1)
    variants: int = Field(default=1, ge=1, le=10)
    random_seed: int | None = None


class ConstraintDiagnostic(Contract):
    feasible: bool
    hard_constraint_violations: tuple[str, ...] = ()
    soft_constraint_warnings: tuple[str, ...] = ()
    missing_knowledge_points: tuple[str, ...] = ()
    candidate_shortages: dict[str, int] = Field(default_factory=dict)
    relaxation_suggestions: tuple[str, ...] = ()
    diagnostic_summary: str


class ConstraintCheck(Contract):
    total_score_satisfied: bool
    type_counts_satisfied: bool
    knowledge_coverage_satisfied: bool
    candidate_membership_satisfied: bool
    no_duplicate_questions: bool
    overlap_satisfied: bool
    actual_total_score: float
    actual_type_counts: dict[str, int]
    actual_difficulty_ratio: dict[str, float]
    covered_knowledge_point_ids: tuple[str, ...]
    actual_knowledge_point_scores: dict[str, float] = Field(default_factory=dict)


class PaperDraft(Contract):
    paper_draft_id: Identifier
    course_id: Identifier
    candidate_set_version: str | None = None
    variant_index: int = Field(ge=1)
    selected_question_ids: tuple[Identifier, ...]
    selected_questions: tuple[CandidateQuestion, ...]
    total_score: float
    duration_minutes: int | None = None
    constraint_check: ConstraintCheck
    algorithm_name: Literal["deterministic_depth_first"] = "deterministic_depth_first"
    algorithm_version: str = "1.0.0"
    random_seed: int | None = None


class PaperGenerationResult(Contract):
    drafts: tuple[PaperDraft, ...] = ()
    diagnostic: ConstraintDiagnostic
