"""Rule-based learning metrics, transparent weakness diagnosis and grounded recommendations."""

from collections import defaultdict
from uuid import uuid4

from app.modules.learning_analytics.schemas import (
    AnswerRecord,
    LearningAnalysisInput,
    LearningAnalysisReport,
    LearningPlan,
    LearningPlanStep,
    LearningRecommendation,
    MasteryItem,
    PrerequisiteFinding,
    WeaknessFinding,
)

_DIFFICULTY_WEIGHTS = {"easy": 0.8, "medium": 1.0, "hard": 1.2}


class LearningService:
    """Compute statistics only from the supplied authorized snapshot.

    The weakness threshold is configurable and provisional until the teaching
    team confirms a common formula. No model, database, or identity lookup runs
    during import or service construction.
    """

    def __init__(self, *, weakness_score_rate: float = 0.60, minimum_samples: int = 3) -> None:
        if not 0.0 <= weakness_score_rate <= 1.0:
            raise ValueError("weakness_score_rate must be between 0 and 1")
        if minimum_samples < 1:
            raise ValueError("minimum_samples must be positive")
        self._weakness_score_rate = weakness_score_rate
        self._minimum_samples = minimum_samples

    def analyze(self, data: LearningAnalysisInput) -> LearningAnalysisReport:
        by_point: dict[str, list[AnswerRecord]] = defaultdict(list)
        for record in data.answer_records:
            for point_id in set(record.knowledge_point_ids):
                by_point[point_id].append(record)

        mastery: list[MasteryItem] = []
        weaknesses: list[WeaknessFinding] = []
        for point_id, records in sorted(by_point.items()):
            records.sort(key=lambda record: (record.submitted_at_ms, record.answer_record_id))
            scored = [r for r in records if r.earned_score is not None and r.max_score is not None]
            scored_total = sum(r.earned_score or 0.0 for r in scored)
            possible_total = sum(r.max_score or 0.0 for r in scored)
            score_rate = scored_total / possible_total if possible_total else None
            correctness = [r.is_correct for r in records if r.is_correct is not None]
            accuracy = sum(correctness) / len(correctness) if correctness else None
            weighted_parts = [
                ((r.earned_score or 0.0) / r.max_score) * _DIFFICULTY_WEIGHTS.get(
                    (r.difficulty or "").lower(), 1.0
                )
                for r in scored if r.max_score
            ]
            weight_total = sum(
                _DIFFICULTY_WEIGHTS.get((r.difficulty or "").lower(), 1.0)
                for r in scored if r.max_score
            )
            difficulty_weighted = sum(weighted_parts) / weight_total if weight_total else None
            durations = [r.duration_seconds for r in records if r.duration_seconds is not None]
            midpoint = len(records) // 2
            trend = None
            if len(records) >= 2 and midpoint > 0:
                first = self._score_rate(records[:midpoint])
                second = self._score_rate(records[midpoint:])
                if first is not None and second is not None:
                    trend = second - first
            missing: list[str] = []
            if not correctness:
                missing.append("isCorrect")
            if not scored:
                missing.extend(("earnedScore", "maxScore"))
            if not durations:
                missing.append("durationSeconds")
            insufficient = len(scored) < self._minimum_samples
            mastery.append(MasteryItem(
                knowledge_point_id=point_id,
                accuracy=accuracy,
                score_rate=score_rate,
                difficulty_weighted_score=difficulty_weighted,
                average_duration_seconds=(sum(durations) / len(durations)) if durations else None,
                trend=trend,
                sample_count=len(records),
                insufficient_data=insufficient,
                missing_fields=tuple(missing),
            ))
            if score_rate is not None and score_rate < self._weakness_score_rate:
                confidence = "LOW" if len(scored) < self._minimum_samples else (
                    "MEDIUM" if len(scored) < self._minimum_samples * 3 else "HIGH"
                )
                weaknesses.append(WeaknessFinding(
                    knowledge_point_id=point_id,
                    score_rate=score_rate,
                    sample_count=len(scored),
                    source_question_ids=tuple(sorted({r.question_id for r in scored})),
                    source_answer_record_ids=tuple(sorted(r.answer_record_id for r in scored)),
                    confidence=confidence,
                ))

        weak_ids = {finding.knowledge_point_id for finding in weaknesses}
        prerequisite_findings: list[PrerequisiteFinding] = []
        mastery_by_id = {item.knowledge_point_id: item for item in mastery}
        records_by_id = {r.answer_record_id: r for r in data.answer_records}
        for relation in data.knowledge_relations:
            if relation.relation_type != "PREREQUISITE" or relation.target_knowledge_point_id not in weak_ids:
                continue
            prereq = mastery_by_id.get(relation.source_knowledge_point_id)
            weak_records = [
                records_by_id[rid] for finding in weaknesses
                if finding.knowledge_point_id == relation.target_knowledge_point_id
                for rid in finding.source_answer_record_ids if rid in records_by_id
            ]
            prerequisite_findings.append(PrerequisiteFinding(
                weak_knowledge_point_id=relation.target_knowledge_point_id,
                prerequisite_knowledge_point_id=relation.source_knowledge_point_id,
                relation_id=relation.relation_id,
                relation_status=relation.status,
                possible_upstream_cause=(
                    relation.status == "CONFIRMED" and prereq is not None
                    and prereq.score_rate is not None
                    and prereq.score_rate < self._weakness_score_rate
                ),
                evidence_question_ids=tuple(sorted({r.question_id for r in weak_records})),
                explanation=(
                    "先修关系已确认且该知识点表现偏弱，可能是当前薄弱点的上游原因。"
                    if relation.status == "CONFIRMED" and prereq is not None
                    and prereq.score_rate is not None and prereq.score_rate < self._weakness_score_rate
                    else "该先修关系尚未确认，或缺少先修知识点作答数据；仅作为待核查线索。"
                ),
            ))

        recommendations = self._recommend(data, weaknesses)
        plan = self._build_learning_plan(weaknesses, prerequisite_findings, recommendations, data.course_id)
        if plan.warnings:
            prerequisite_findings = [
                finding.model_copy(update={
                    "possible_upstream_cause": False,
                    "explanation": "先修关系存在环路，本次分析不作因果判断。",
                }) if finding.possible_upstream_cause else finding
                for finding in prerequisite_findings
            ]
        warnings: list[str] = []
        if not data.answer_records:
            warnings.append("没有作答记录，无法计算掌握度或薄弱点。")
        if any(item.insufficient_data for item in mastery):
            warnings.append(f"样本不足阈值为 {self._minimum_samples} 道已评分作答；结论仅供参考。")
        if weaknesses and not data.resource_evidence_by_knowledge_point:
            warnings.append("没有收到课程资源检索证据，未生成资源推荐。")
        if weaknesses and not data.practice_candidates:
            warnings.append("没有收到题目候选，未生成专项练习推荐。")
        times = [r.submitted_at_ms for r in data.answer_records]
        record_ids = tuple(sorted(r.answer_record_id for r in data.answer_records))
        return LearningAnalysisReport(
            analysis_id=str(uuid4()),
            scope=data.scope,
            course_id=data.course_id,
            source_exam_ids=tuple(sorted({r.exam_id for r in data.answer_records})),
            source_answer_record_ids=record_ids,
            mastery_items=tuple(mastery),
            weaknesses=tuple(weaknesses),
            prerequisite_findings=tuple(prerequisite_findings),
            recommendations=tuple(recommendations),
            learning_plan=plan,
            data_range_ms=(min(times), max(times)) if times else None,
            warnings=tuple(warnings),
        )

    @staticmethod
    def _score_rate(records: list[AnswerRecord]) -> float | None:
        scored = [r for r in records if r.earned_score is not None and r.max_score]
        denominator = sum(r.max_score or 0.0 for r in scored)
        return sum(r.earned_score or 0.0 for r in scored) / denominator if denominator else None

    @staticmethod
    def _recommend(
        data: LearningAnalysisInput, weaknesses: list[WeaknessFinding]
    ) -> list[LearningRecommendation]:
        result: list[LearningRecommendation] = []
        weak_ids = {item.knowledge_point_id for item in weaknesses}
        source_ids = {
            item.knowledge_point_id: item.source_answer_record_ids for item in weaknesses
        }
        for point_id in sorted(weak_ids):
            for evidence in data.resource_evidence_by_knowledge_point.get(point_id, ()):
                result.append(LearningRecommendation(
                    recommendation_type="RESOURCE",
                    target_id=evidence.evidence_id,
                    knowledge_point_id=point_id,
                    reason="作答统计识别出该知识点偏弱；资源证据由调用方按知识点检索并提供。",
                    source_answer_record_ids=source_ids[point_id],
                    retrieval_evidence=evidence,
                ))
            for question in data.practice_candidates:
                if point_id not in question.knowledge_point_ids or not question.active:
                    continue
                if question.course_id is not None and question.course_id != data.course_id:
                    continue
                result.append(LearningRecommendation(
                    recommendation_type="PRACTICE",
                    target_id=question.question_id,
                    knowledge_point_id=point_id,
                    reason="该候选练习与薄弱知识点 ID 匹配；正式题目状态和可见范围仍由 Java 校验。",
                    source_answer_record_ids=source_ids[point_id],
                    practice_question=question,
                ))
        return result

    @staticmethod
    def _build_learning_plan(
        weaknesses: list[WeaknessFinding],
        prerequisites: list[PrerequisiteFinding],
        recommendations: list[LearningRecommendation],
        course_id: str,
    ) -> LearningPlan:
        """Order weak points by confirmed prerequisite edges; use stable fallback on cycles."""
        weak_by_id = {item.knowledge_point_id: item for item in weaknesses}
        incoming: dict[str, set[str]] = {point_id: set() for point_id in weak_by_id}
        outgoing: dict[str, set[str]] = {point_id: set() for point_id in weak_by_id}
        for finding in prerequisites:
            source = finding.prerequisite_knowledge_point_id
            target = finding.weak_knowledge_point_id
            if finding.relation_status == "CONFIRMED" and source in weak_by_id and target in weak_by_id:
                incoming[target].add(source)
                outgoing[source].add(target)

        ready = sorted(point_id for point_id, parents in incoming.items() if not parents)
        order: list[str] = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for target in sorted(outgoing[current]):
                incoming[target].discard(current)
                if not incoming[target] and target not in order and target not in ready:
                    ready.append(target)
                    ready.sort()
        # Cycles are not interpreted as a causal ordering.
        order.extend(sorted(set(weak_by_id) - set(order)))

        steps: list[LearningPlanStep] = []
        for sequence, point_id in enumerate(order, start=1):
            finding = weak_by_id[point_id]
            matched = [item for item in recommendations if item.knowledge_point_id == point_id]
            steps.append(LearningPlanStep(
                sequence=sequence,
                knowledge_point_id=point_id,
                score_rate=finding.score_rate,
                reason="按作答表现安排复习；先修顺序仅采用已确认关系。",
                source_answer_record_ids=finding.source_answer_record_ids,
                resource_evidence_ids=tuple(
                    item.target_id for item in matched if item.recommendation_type == "RESOURCE"
                ),
                practice_question_ids=tuple(
                    item.target_id for item in matched if item.recommendation_type == "PRACTICE"
                ),
            ))
        warnings = ("检测到先修关系环路；环内知识点按 ID 排序，不作因果解释。",) if (
            any(incoming[point_id] for point_id in incoming)
        ) else ()
        return LearningPlan(course_id=course_id, steps=tuple(steps), warnings=warnings)
