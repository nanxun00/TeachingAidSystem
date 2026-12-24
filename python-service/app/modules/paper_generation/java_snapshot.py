"""Map the Java candidate snapshot and an explicitly resolved teacher blueprint."""

from collections.abc import Mapping

from app.modules.paper_generation.candidate_validation import validate_candidate_bank
from app.modules.paper_generation.schemas import CandidateQuestion, PaperConstraint, PaperGenerationResult
from app.modules.paper_generation.service import PaperGenerationService
from app.schemas.ai_contracts import GenerateRequest, GenerateResponse
from app.schemas.teacher_paper import TeacherGenerateRequest, java_points


def generate_teacher_response(request: TeacherGenerateRequest) -> GenerateResponse:
    """Java is responsible for teacher authorization and filtering before dispatch."""
    rule = PaperConstraint.model_validate(request.constraints.model_dump())
    # Java validates each point separately after selection. Keep decimal papers exact.
    scores = dict(rule.knowledge_point_scores)
    if rule.total_score.is_integer():
        scores.update({key: java_points(rule.total_score, ratio)
                       for key, ratio in rule.knowledge_point_ratios.items()})
        rule = rule.model_copy(update={"knowledge_point_ratios": {}})
    excluded = {key for key, score in scores.items() if score == 0}
    rule = rule.model_copy(update={
        "knowledge_point_scores": {k: v for k, v in scores.items() if v > 0},
    })
    candidates = [
        CandidateQuestion.model_validate(q.model_dump())
        for q in request.candidates
        if q.active and rule.question_count_by_type.get(q.question_type, 0) > 0
        and rule.scoring_point_by_question.get(q.question_id, q.knowledge_point_ids[0])
        not in excluded
    ]
    allowed = {q.question_id for q in candidates}
    result = PaperGenerationService().generate(candidates, rule)
    if not result.diagnostic.feasible:
        return GenerateResponse(questionIds=[])
    draft, = result.drafts
    ids = draft.selected_question_ids
    if (
        draft.course_id != rule.course_id
        or draft.candidate_set_version != rule.candidate_set_version
        or len(ids) != sum(rule.question_count_by_type.values())
        or not allowed.issuperset(ids)
    ):
        raise RuntimeError("组卷结果与候选快照不一致")
    return GenerateResponse(questionIds=list(ids))


def generate_from_bank(
    request: GenerateRequest,
    constraints: PaperConstraint,
    *,
    authorized_course_id: str,
    points_by_question: Mapping[str, tuple[str, ...]],
) -> PaperGenerationResult:
    """Require an upstream authorized, filtered bank and resolved structured constraints."""
    if constraints.course_id != authorized_course_id:
        raise ValueError("组卷课程与授权课程不一致")
    if request.total is not None and request.total != constraints.total_score:
        raise ValueError("Java 总分与组卷要求不一致")
    if request.counts and (
        any(type(n) is not int for n in request.counts.values())
        or request.counts != constraints.question_count_by_type
    ):
        raise ValueError("Java 题型数量与组卷要求不一致")
    snapshot = validate_candidate_bank(request)
    if not snapshot.can_proceed:
        raise ValueError("Java 候选题库为空或题目 ID 不合法")
    candidates = [
        CandidateQuestion(
            question_id=q.id, question_type=q.type, score=q.score,
            difficulty=q.difficulty or None, course_id=authorized_course_id,
            knowledge_point_ids=points_by_question.get(q.id, ()),
        )
        for q in snapshot.candidates
    ]
    result = PaperGenerationService().generate(candidates, constraints)
    for draft in result.drafts:
        snapshot.validate_output_ids(draft.selected_question_ids)
    return result


def generate_java_response(
    request: GenerateRequest,
    constraints: PaperConstraint,
    *,
    authorized_course_id: str,
    points_by_question: Mapping[str, tuple[str, ...]],
) -> GenerateResponse:
    """The existing Java caller accepts one paper and handles empty IDs locally."""
    if authorized_course_id != constraints.course_id:
        raise ValueError("组卷课程与授权课程不一致")
    if constraints.variants != 1:
        raise ValueError("当前 Java 接口只接收单套试卷")
    if not request.question_bank:
        return GenerateResponse(questionIds=[])
    result = generate_from_bank(
        request, constraints, authorized_course_id=authorized_course_id,
        points_by_question=points_by_question,
    )
    if not result.diagnostic.feasible:
        return GenerateResponse(questionIds=[])
    draft, = result.drafts
    response = GenerateResponse(questionIds=list(draft.selected_question_ids))
    response.validate_against(request)
    return response
