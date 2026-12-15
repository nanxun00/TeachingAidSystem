import json
from pathlib import Path
from time import perf_counter

import pytest

from app.modules.paper_generation.schemas import CandidateQuestion, PaperConstraint
from app.modules.paper_generation.service import PaperGenerationService


def candidate(qid: str, *, kind: str = "single", score: float = 5,
              points: tuple[str, ...] = ("kp-1",), difficulty: str = "medium",
              active: bool = True, course: str = "course-1") -> CandidateQuestion:
    return CandidateQuestion(question_id=qid, question_type=kind, score=score,
                             knowledge_point_ids=points, difficulty=difficulty,
                             active=active, course_id=course)


def constraint(**overrides: object) -> PaperConstraint:
    values: dict[str, object] = {
        "course_id": "course-1", "total_score": 10,
        "question_count_by_type": {"single": 2},
        "required_knowledge_point_ids": ("kp-1",),
    }
    values.update(overrides)
    return PaperConstraint.model_validate(values)


def test_generates_only_candidate_questions_and_checks_hard_constraints() -> None:
    result = PaperGenerationService().generate(
        [candidate("q-1"), candidate("q-2", points=("kp-2",))], constraint()
    )
    assert result.diagnostic.feasible
    draft, = result.drafts
    assert set(draft.selected_question_ids) == {"q-1", "q-2"}
    assert draft.constraint_check.total_score_satisfied
    assert draft.constraint_check.type_counts_satisfied
    assert draft.constraint_check.knowledge_coverage_satisfied
    assert draft.constraint_check.candidate_membership_satisfied
    assert draft.constraint_check.no_duplicate_questions


def test_documented_fixture_generates_traceable_paper_draft() -> None:
    payload = json.loads((Path(__file__).parent / "fixtures/paper_learning/paper_generation.json").read_text(encoding="utf-8"))
    candidates = [CandidateQuestion.model_validate(item) for item in payload["candidates"]]
    requirements = PaperConstraint.model_validate(payload["constraints"])
    result = PaperGenerationService().generate(candidates, requirements)
    draft, = result.drafts
    assert result.diagnostic.feasible
    assert draft.candidate_set_version == "snapshot-1"
    assert {item.question_id for item in draft.selected_questions} == set(draft.selected_question_ids)
    assert draft.duration_minutes == 30


@pytest.mark.parametrize("candidates, expected", [
    ([candidate("q", points=("other",))], "candidate_shortages"),
    ([candidate("q", active=False), candidate("q2", course="other")], "candidate_shortages"),
])
def test_ineligible_or_insufficient_candidates_return_diagnostic(candidates, expected) -> None:
    result = PaperGenerationService().generate(candidates, constraint())
    assert not result.diagnostic.feasible
    assert getattr(result.diagnostic, expected)
    assert result.drafts == ()


def test_missing_knowledge_point_and_unsatisfiable_score_are_reported() -> None:
    missing = PaperGenerationService().generate(
        [candidate("q1"), candidate("q2")], constraint(required_knowledge_point_ids=("kp-x",))
    )
    assert missing.diagnostic.missing_knowledge_points == ("kp-x",)
    impossible = PaperGenerationService().generate(
        [candidate("q1"), candidate("q2")], constraint(total_score=11)
    )
    assert not impossible.diagnostic.feasible
    assert not impossible.drafts


def test_fractional_scores_are_not_rounded_to_an_assumed_scale() -> None:
    result = PaperGenerationService().generate(
        [candidate("q1", score=0.125), candidate("q2", score=0.125)],
        constraint(total_score=0.25),
    )
    assert result.diagnostic.feasible
    assert result.drafts[0].total_score == 0.25


def test_duplicate_candidate_ids_block_generation() -> None:
    result = PaperGenerationService().generate(
        [candidate("q1"), candidate("q1")], constraint()
    )
    assert not result.diagnostic.feasible
    assert "重复" in result.diagnostic.diagnostic_summary


def test_variant_overlap_is_enforced_and_difficulty_is_reported() -> None:
    candidates = [candidate(f"q{i}", difficulty="hard" if i < 2 else "easy") for i in range(4)]
    result = PaperGenerationService().generate(candidates, constraint(
        variants=2, max_overlap_ratio=0, target_difficulty_ratio={"medium": 1.0}
    ))
    assert result.diagnostic.feasible
    first, second = result.drafts
    assert not set(first.selected_question_ids) & set(second.selected_question_ids)
    assert result.diagnostic.soft_constraint_warnings


def test_requested_variants_are_not_identical_without_a_history_overlap_limit() -> None:
    candidates = [candidate(f"q{i}") for i in range(4)]
    result = PaperGenerationService().generate(candidates, constraint(variants=2))
    assert result.diagnostic.feasible
    first, second = result.drafts
    assert set(first.selected_question_ids) != set(second.selected_question_ids)


def test_impossible_history_overlap_returns_partial_drafts_with_failure_diagnostic() -> None:
    candidates = [candidate(f"q{i}") for i in range(4)]
    result = PaperGenerationService().generate(candidates, constraint(
        variants=2, max_overlap_ratio=0,
        previous_question_sets=(("q0", "q1"), ("q2", "q3")),
    ))
    assert not result.diagnostic.feasible
    assert len(result.drafts) < 2
    assert "未找到可行" in result.diagnostic.diagnostic_summary


def test_generation_is_repeatable_for_identical_snapshots() -> None:
    candidates = [candidate(f"q{i}") for i in range(4)]
    constraints = constraint(variants=2, random_seed=17)
    first = PaperGenerationService().generate(candidates, constraints)
    second = PaperGenerationService().generate(candidates, constraints)
    assert first == second


def test_500_candidates_generate_within_ten_seconds() -> None:
    candidates = [candidate(f"q{i:04}", points=(f"kp-{i % 5}",)) for i in range(500)]
    requirements = constraint(
        total_score=100,
        question_count_by_type={"single": 20},
        required_knowledge_point_ids=tuple(f"kp-{i}" for i in range(5)),
    )
    started = perf_counter()
    result = PaperGenerationService().generate(candidates, requirements)
    elapsed = perf_counter() - started
    assert result.diagnostic.feasible
    assert len(result.drafts[0].selected_question_ids) == 20
    assert elapsed < 10


@pytest.mark.parametrize(("variant_count", "overlap_limit"), [(1, None), (2, 0.2)])
def test_500_mixed_candidates_cover_types_points_and_difficulty_targets(
    variant_count: int, overlap_limit: float | None,
) -> None:
    candidates = [
        candidate(
            f"mixed-{index:04}",
            kind="single" if index % 2 == 0 else "short",
            score=5 if index % 2 == 0 else 3,
            points=(f"kp-{index % 5}",),
            difficulty=("easy", "medium", "hard")[index % 3],
        )
        for index in range(500)
    ]
    requirements = constraint(
        total_score=80,
        question_count_by_type={"single": 10, "short": 10},
        required_knowledge_point_ids=tuple(f"kp-{index}" for index in range(5)),
        target_difficulty_ratio={"easy": 0.3, "medium": 0.4, "hard": 0.3},
        variants=variant_count,
        max_overlap_ratio=overlap_limit,
    )
    started = perf_counter()
    result = PaperGenerationService().generate(candidates, requirements)
    elapsed = perf_counter() - started
    assert result.diagnostic.feasible
    assert len(result.drafts) == variant_count
    for draft in result.drafts:
        assert draft.constraint_check.total_score_satisfied
        assert draft.constraint_check.type_counts_satisfied
        assert draft.constraint_check.knowledge_coverage_satisfied
        assert set(draft.constraint_check.actual_difficulty_ratio) <= {"easy", "medium", "hard"}
    if variant_count == 2 and overlap_limit is not None:
        first, second = result.drafts
        overlap = len(set(first.selected_question_ids) & set(second.selected_question_ids)) / 20
        assert overlap <= overlap_limit
    assert elapsed < 10


def test_search_budget_exhaustion_is_not_reported_as_proven_infeasibility() -> None:
    result = PaperGenerationService(search_budget=1).generate(
        [candidate("q1"), candidate("q2")], constraint()
    )
    assert not result.diagnostic.feasible
    assert "搜索预算用尽" in result.diagnostic.diagnostic_summary
