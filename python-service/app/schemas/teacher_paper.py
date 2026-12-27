"""Java teacher paper snapshot. Student GenerateRequest remains independent."""

from decimal import Decimal
from math import fsum, isfinite
from typing import Annotated, Self

from pydantic import ConfigDict, Field, model_validator

from app.schemas.ai_contracts import JavaPayload

Key = Annotated[str, Field(min_length=1, pattern=r"\S")]
Points = Annotated[float, Field(gt=0)]
Ratio = Annotated[float, Field(gt=0, le=1)]


def java_points(total: float, ratio: float) -> int:
    """Match Math.round on the nonnegative binary double used by EduAiService."""
    product = total * ratio
    if not isfinite(product):
        raise ValueError("知识点分值超出范围")
    whole, fraction = divmod(product, 1)
    return int(whole) + int(fraction >= 0.5)


class TeacherPayload(JavaPayload):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TeacherConstraints(TeacherPayload):
    course_id: Key
    candidate_set_version: Key
    total_score: Points
    duration_minutes: int | None = Field(default=None, ge=1)
    question_count_by_type: dict[Key, Annotated[int, Field(ge=0)]]
    required_knowledge_point_ids: list[Key] = Field(default_factory=list)
    knowledge_point_scores: dict[Key, Annotated[float, Field(ge=0)]] = Field(default_factory=dict)
    knowledge_point_ratios: dict[Key, Ratio] = Field(default_factory=dict)
    scoring_point_by_question: dict[Key, Key] = Field(default_factory=dict)
    target_difficulty_ratio: dict[Key, Annotated[float, Field(ge=0, le=1)]] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_budget(self) -> Self:
        if not sum(self.question_count_by_type.values()):
            raise ValueError("至少需要一道题")
        if self.knowledge_point_scores.keys() & self.knowledge_point_ratios.keys():
            raise ValueError("同一知识点不能同时指定分值和比例")
        total = Decimal(str(self.total_score))
        assigned = sum(Decimal(str(v)) for v in self.knowledge_point_scores.values())
        ratios = self.knowledge_point_ratios.values()
        if self.total_score.is_integer():
            assigned += java_points(self.total_score, fsum(ratios))
        else:
            assigned += total * sum(Decimal(str(v)) for v in ratios)
        if assigned > total:
            raise ValueError("知识点目标超过总分")
        if self.target_difficulty_ratio and not any(self.target_difficulty_ratio.values()):
            raise ValueError("难度目标不能全为零")
        return self


class TeacherCandidate(TeacherPayload):
    question_id: Key
    course_id: Key
    question_type: Key
    score: Points
    difficulty: Key | None = None
    knowledge_point_ids: list[Key] = Field(min_length=1)
    active: bool = True


class TeacherGenerateRequest(TeacherPayload):
    constraints: TeacherConstraints
    candidates: list[TeacherCandidate]

    @model_validator(mode="after")
    def validate_snapshot(self) -> Self:
        rule = self.constraints
        owners = rule.scoring_point_by_question
        seen: set[str] = set()
        for q in self.candidates:
            if q.course_id != rule.course_id or q.question_id in seen:
                raise ValueError("候选课程不一致或题目重复")
            seen.add(q.question_id)
            owner = owners.get(q.question_id)
            if owner is not None and owner not in q.knowledge_point_ids:
                raise ValueError("计分知识点不属于该题")
            if (
                q.active and rule.question_count_by_type.get(q.question_type)
                and (rule.knowledge_point_scores or rule.knowledge_point_ratios)
                and len(set(q.knowledge_point_ids)) > 1 and owner is None
            ):
                raise ValueError("多知识点题需要指定唯一计分知识点")
        if owners.keys() - seen:
            raise ValueError("计分映射超出候选范围")
        return self
