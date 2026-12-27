import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.modules.learning_analytics.schemas import (
    AnswerRecord,
    KnowledgeRelationInput,
    LearningAnalysisInput,
)
from app.modules.learning_analytics.service import LearningService
from app.modules.paper_generation.schemas import CandidateQuestion
from app.contracts.resources import RetrievalEvidence, SourceLocator


def record(index: int, *, kp: str = "kp-1", score: float = 1,
           correct: bool = True, duration: int | None = 30,
           difficulty: str = "medium") -> AnswerRecord:
    return AnswerRecord(
        answer_record_id=f"ar-{index}", exam_id=f"exam-{index // 2}",
        question_id=f"q-{index}", submitted_at_ms=1000 * index,
        is_correct=correct, earned_score=score, max_score=2,
        duration_seconds=duration, difficulty=difficulty,
        knowledge_point_ids=(kp,),
    )


def test_metrics_weakness_trend_and_source_traceability() -> None:
    data = LearningAnalysisInput(
        course_id="course-1", scope="STUDENT",
        answer_records=(record(1, score=0, correct=False), record(2, score=0, correct=False),
                       record(3, score=2), record(4, score=2)),
        practice_candidates=(CandidateQuestion(
            question_id="practice-1", question_type="single", score=2,
            knowledge_point_ids=("kp-1",), difficulty="easy", course_id="course-1",
        ),),
    )
    report = LearningService(weakness_score_rate=0.6, minimum_samples=3).analyze(data)
    mastery, = report.mastery_items
    weakness, = report.weaknesses
    assert mastery.score_rate == 0.5
    assert mastery.accuracy == 0.5
    assert mastery.difficulty_weighted_score == 0.5
    assert mastery.trend == 1.0
    assert mastery.average_duration_seconds == 30
    assert not mastery.insufficient_data
    assert weakness.source_answer_record_ids == ("ar-1", "ar-2", "ar-3", "ar-4")
    assert weakness.source_question_ids == ("q-1", "q-2", "q-3", "q-4")
    assert report.recommendations[0].target_id == "practice-1"
    assert report.recommendations[0].source_answer_record_ids == weakness.source_answer_record_ids


def test_missing_metrics_and_small_samples_are_explicit() -> None:
    item = record(1, score=0, correct=False, duration=None)
    item = item.model_copy(update={"earned_score": None, "max_score": None})
    report = LearningService(minimum_samples=3).analyze(LearningAnalysisInput(
        course_id="course-1", scope="CLASS", answer_records=(item,),
    ))
    mastery, = report.mastery_items
    assert mastery.insufficient_data
    assert mastery.accuracy == 0
    assert mastery.score_rate is None
    assert set(mastery.missing_fields) == {"earnedScore", "maxScore", "durationSeconds"}
    assert report.warnings


def test_prerequisite_finding_separates_confirmed_and_pending_relations() -> None:
    records = tuple(record(i, kp="kp-weak", score=0, correct=False) for i in range(1, 4)) + tuple(
        record(i, kp="kp-prereq", score=0, correct=False) for i in range(4, 7)
    )
    report = LearningService(minimum_samples=3).analyze(LearningAnalysisInput(
        course_id="course-1", scope="STUDENT", answer_records=records,
        knowledge_relations=(
            KnowledgeRelationInput(relation_id="rel-1", source_knowledge_point_id="kp-prereq",
                target_knowledge_point_id="kp-weak", relation_type="PREREQUISITE", status="CONFIRMED"),
            KnowledgeRelationInput(relation_id="rel-2", source_knowledge_point_id="kp-prereq",
                target_knowledge_point_id="kp-weak", relation_type="PREREQUISITE", status="PENDING_CONFIRMATION"),
        ),
    ))
    confirmed, pending = report.prerequisite_findings
    assert confirmed.possible_upstream_cause
    assert not pending.possible_upstream_cause
    assert "待核查" in pending.explanation
    assert [step.knowledge_point_id for step in report.learning_plan.steps] == [
        "kp-prereq", "kp-weak",
    ]
    assert all(step.source_answer_record_ids for step in report.learning_plan.steps)


def test_learning_plan_handles_prerequisite_cycles_without_claiming_causality() -> None:
    report = LearningService(minimum_samples=1).analyze(LearningAnalysisInput(
        course_id="course-1", scope="STUDENT",
        answer_records=(record(1, kp="kp-a", score=0), record(2, kp="kp-b", score=0)),
        knowledge_relations=(
            KnowledgeRelationInput(relation_id="ab", source_knowledge_point_id="kp-a",
                target_knowledge_point_id="kp-b", relation_type="PREREQUISITE", status="CONFIRMED"),
            KnowledgeRelationInput(relation_id="ba", source_knowledge_point_id="kp-b",
                target_knowledge_point_id="kp-a", relation_type="PREREQUISITE", status="CONFIRMED"),
        ),
    ))
    assert [step.knowledge_point_id for step in report.learning_plan.steps] == ["kp-a", "kp-b"]
    assert report.learning_plan.warnings
    assert not any(f.possible_upstream_cause for f in report.prerequisite_findings)


def test_resources_and_practices_are_only_recommended_for_explicit_point_matches() -> None:
    report = LearningService(minimum_samples=1).analyze(LearningAnalysisInput(
        course_id="course-1", scope="STUDENT",
        answer_records=(record(1, score=0, correct=False),),
        practice_candidates=(CandidateQuestion(
            question_id="unrelated", question_type="single", score=1,
            knowledge_point_ids=("kp-other",), course_id="course-1",
        ),),
    ))
    assert report.weaknesses
    assert not report.recommendations
    assert not any("没有收到题目候选" in warning for warning in report.warnings)


def test_resource_recommendation_keeps_real_retrieval_evidence_reference() -> None:
    evidence = RetrievalEvidence(
        evidence_id="ev-1", resource_id="res-1", resource_version="v1",
        chunk_id="chunk-1", content="合成的课程片段", source_locator=SourceLocator(),
        rank=1, retrieval_trace_id="trace-1",
    )
    report = LearningService(minimum_samples=1).analyze(LearningAnalysisInput(
        course_id="course-1", scope="STUDENT",
        answer_records=(record(1, score=0, correct=False),),
        resource_evidence_by_knowledge_point={"kp-1": (evidence,)},
    ))
    recommendation, = report.recommendations
    assert recommendation.target_id == evidence.evidence_id
    assert recommendation.retrieval_evidence == evidence
    assert recommendation.source_answer_record_ids == ("ar-1",)


def test_malformed_or_duplicate_answer_facts_are_rejected() -> None:
    with pytest.raises(ValidationError, match="earnedScore"):
        AnswerRecord(answer_record_id="bad", exam_id="e", question_id="q",
                     submitted_at_ms=1, earned_score=3, max_score=2)
    duplicate = record(1)
    with pytest.raises(ValidationError, match="answerRecordIds"):
        LearningAnalysisInput(course_id="course-1", scope="STUDENT",
                              answer_records=(duplicate, duplicate))


def test_empty_input_reports_no_fabricated_results() -> None:
    report = LearningService().analyze(LearningAnalysisInput(
        course_id="course-1", scope="STUDENT", answer_records=(),
    ))
    assert report.mastery_items == report.weaknesses == report.recommendations == ()
    assert "没有作答记录" in report.warnings[0]


def test_documented_fixture_runs_end_to_end_with_traceable_learning_plan() -> None:
    payload = json.loads((Path(__file__).parent / "fixtures/paper_learning/learning_analysis.json").read_text(encoding="utf-8"))
    data = LearningAnalysisInput.model_validate(payload)
    report = LearningService(minimum_samples=3).analyze(data)
    assert report.source_exam_ids == ("exam-1", "exam-2")
    assert report.weaknesses[0].knowledge_point_id == "kp-stack"
    assert [step.knowledge_point_id for step in report.learning_plan.steps] == ["kp-stack"]
    assert report.learning_plan.steps[0].resource_evidence_ids == ("evidence-stack",)
    assert report.learning_plan.steps[0].practice_question_ids == ("practice-stack",)
    assert set(report.learning_plan.steps[0].source_answer_record_ids) == {
        "answer-1", "answer-2", "answer-3",
    }
