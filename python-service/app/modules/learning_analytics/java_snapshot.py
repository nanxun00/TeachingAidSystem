"""Combine authorized Java testRecords with verified per-answer facts."""

from collections.abc import Mapping

from app.contracts.common import Contract, Identifier
from app.modules.learning_analytics.schemas import (
    AnswerRecord, LearningAnalysisInput, LearningAnalysisReport,
)
from app.schemas.ai_contracts import AnalysisRequest, AnalysisResponse, Report


class AnswerFacts(Contract):
    """Trusted supplementary data. Never derive an exam ID from a paper ID."""

    answer_record_id: Identifier
    exam_id: Identifier
    course_id: Identifier
    knowledge_point_ids: tuple[Identifier, ...]
    earned_score: float | None = None
    max_score: float | None = None
    difficulty: str | None = None


def from_test_records(
    request: AnalysisRequest,
    *,
    authorized_course_id: str,
    facts: Mapping[tuple[str, int, str], AnswerFacts],
) -> LearningAnalysisInput:
    """Join by (paperId, ts, qid) within one authorized student snapshot."""
    records: list[AnswerRecord] = []
    for record in request.test_records:
        if request.paper_scope == "papers" and record.paper_id not in request.paper_ids:
            raise ValueError("作答超出指定试卷范围")
        for answer in record.answers:
            fact = facts.get((record.paper_id, record.ts, answer.qid))
            if fact is None or fact.course_id != authorized_course_id or not fact.knowledge_point_ids:
                raise ValueError("缺少同课程的作答记录或知识点映射")
            records.append(AnswerRecord(
                answer_record_id=fact.answer_record_id,
                exam_id=fact.exam_id,
                question_id=answer.qid,
                submitted_at_ms=record.ts,
                is_correct=answer.correct,
                duration_seconds=answer.time_seconds,
                earned_score=fact.earned_score,
                max_score=fact.max_score,
                difficulty=fact.difficulty,
                knowledge_point_ids=fact.knowledge_point_ids,
            ))
    return LearningAnalysisInput(
        course_id=authorized_course_id, scope="STUDENT", answer_records=tuple(records),
    )


def student_response(
    report: LearningAnalysisReport,
    *,
    authorized_course_id: str,
    point_names: Mapping[str, str],
) -> AnalysisResponse:
    """Render only aggregate facts and the ordered plan for the authorized student."""
    if report.scope != "STUDENT" or report.course_id != authorized_course_id:
        raise ValueError("报告超出学生个人分析范围")
    if not report.mastery_items:
        return AnalysisResponse(report=Report(full="暂无可分析的知识点作答记录。"))
    labels = {
        item.knowledge_point_id: point_names.get(item.knowledge_point_id) or f"知识点 {i}"
        for i, item in enumerate(report.mastery_items, 1)
    }
    lines = [f"本次分析了 {len(report.source_answer_record_ids)} 条作答记录。"]
    for item in report.mastery_items:
        parts = [f"{labels[item.knowledge_point_id]}共 {item.sample_count} 次作答"]
        if item.accuracy is not None:
            parts.append(f"正确率 {item.accuracy:.1%}")
        if item.score_rate is not None:
            parts.append(f"得分率 {item.score_rate:.1%}")
        else:
            parts.append("缺少完整评分，暂不判断掌握程度")
        if item.average_duration_seconds is not None:
            parts.append(f"平均用时 {item.average_duration_seconds:g} 秒")
        if item.insufficient_data:
            parts.append("样本不足，结果仅供参考")
        lines.append("，".join(parts) + "。")
    if report.learning_plan.steps:
        steps = [labels[step.knowledge_point_id] for step in report.learning_plan.steps]
        if report.learning_plan.warnings:
            lines.append("建议复习的知识点有" + "、".join(steps) + "。")
        else:
            lines.append("建议复习顺序：" + " → ".join(steps) + "。")
        lines.extend(report.learning_plan.warnings)
    return AnalysisResponse(report=Report(full="\n".join(lines)))
