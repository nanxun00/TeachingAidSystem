"""验证请求级候选快照、确定性诊断及与五路 DTO 的配合。"""

import pytest
from pydantic import JsonValue, ValidationError

from app.modules.paper_generation.candidate_validation import (
    CandidateIssue,
    validate_candidate_bank,
)
from app.schemas.ai_contracts import Candidate, GenerateRequest, GenerateResponse


def candidate(question_id: str, **fields: JsonValue) -> Candidate:
    return Candidate.model_validate({
        "id": question_id,
        "type": "custom-type",
        "point": "栈",
        "difficulty": "",
        "score": 5,
        "stem": "示例题",
        "options": ["A", "B"],
        "answer": {"parts": ["A", True, 1]},
        **fields,
    })


def request_with(*questions: Candidate) -> GenerateRequest:
    return GenerateRequest.model_validate({
        "requirement": "",
        "counts": {"custom": {"value": None}},
        "difficulty": "",
        "points": [],
        "questionBank": list(questions),
    })


def test_valid_snapshot_preserves_order_and_exact_ids() -> None:
    ids = ["q2", " q1 ", "q1", "Q1"]
    request = request_with(*(candidate(question_id) for question_id in ids))
    snapshot = validate_candidate_bank(request)

    assert snapshot.can_proceed
    assert snapshot.candidate_count == snapshot.valid_candidate_count == len(ids)
    assert snapshot.issues == ()
    assert [question.id for question in snapshot.candidates] == ids
    assert snapshot.candidates == tuple(request.question_bank)


def test_empty_bank_blocks_generation() -> None:
    snapshot = validate_candidate_bank(request_with())
    assert not snapshot.can_proceed
    assert snapshot.candidate_count == snapshot.valid_candidate_count == 0
    assert snapshot.candidates == ()
    assert snapshot.issues == (CandidateIssue("EMPTY_BANK"),)


def test_mixed_bank_collects_all_issues_in_input_order_on_every_call() -> None:
    request = request_with(
        candidate("repeat"), candidate(""), candidate("good"), candidate("repeat"),
        candidate(" \t"), candidate("repeat", stem="另一题"), candidate("repeat"),
    )
    original = request.model_dump_json(exclude_unset=True)
    expected = (
        CandidateIssue("EMPTY_ID", 1, ""),
        CandidateIssue("DUPLICATE_ID", 3, "repeat", 0),
        CandidateIssue("EMPTY_ID", 4, " \t"),
        CandidateIssue("CONFLICTING_ID", 5, "repeat", 0),
        CandidateIssue("DUPLICATE_ID", 6, "repeat", 0),
    )
    for _ in range(2):
        snapshot = validate_candidate_bank(request)
        assert not snapshot.can_proceed
        assert snapshot.candidate_count == 7
        assert snapshot.valid_candidate_count == 1
        assert snapshot.issues == expected
        assert snapshot.candidates == tuple(request.question_bank)
        assert request.model_dump_json(exclude_unset=True) == original


@pytest.mark.parametrize(("first", "second", "expected"), [
    (candidate("x", answer={"a": 1, "b": None}),
     candidate("x", answer={"b": None, "a": 1}), "DUPLICATE_ID"),
    (candidate("x", answer=[True]), candidate("x", answer=[1]), "CONFLICTING_ID"),
    (candidate("x", answer=["A", "B"]), candidate("x", answer=["B", "A"]), "CONFLICTING_ID"),
    (candidate("x"), candidate("x", analysis=None), "CONFLICTING_ID"),
])
def test_same_id_compares_full_dto_content(
    first: Candidate, second: Candidate, expected: str,
) -> None:
    snapshot = validate_candidate_bank(request_with(first, second))
    assert not snapshot.can_proceed
    assert snapshot.valid_candidate_count == 0
    issue, = snapshot.issues
    assert (issue.code, issue.index, issue.question_id, issue.first_index) == (expected, 1, "x", 0)


def test_snapshot_is_isolated_from_input_and_consumer_edits() -> None:
    request = request_with(candidate("q1"))
    original = request.model_dump_json(exclude_unset=True)
    snapshot = validate_candidate_bank(request)
    copy = snapshot.candidates[0]
    assert isinstance(copy.answer, dict)
    assert isinstance(copy.answer["parts"], list)
    copy.answer["parts"].clear()
    copy.id = "another-id"
    assert request.model_dump_json(exclude_unset=True) == original

    request.question_bank[0].options.clear()
    request.question_bank.clear()
    retained, = snapshot.candidates
    assert retained.id == "q1"
    assert retained.options == ["A", "B"]
    assert retained.answer == {"parts": ["A", True, 1]}
    assert snapshot.candidate_count == snapshot.valid_candidate_count == 1


def test_output_ids_are_checked_against_the_same_request() -> None:
    request = request_with(candidate("q1"), candidate("q2"))
    snapshot = validate_candidate_bank(request)
    assert snapshot.can_proceed
    selected = snapshot.candidates[1].id
    response = GenerateResponse.model_validate({"questionIds": [selected]})
    response.validate_against(request)
    with pytest.raises(ValueError, match="候选题库"):
        response.validate_against(request_with(candidate("q1")))
    with pytest.raises(ValidationError, match="重复"):
        GenerateResponse.model_validate({"questionIds": [selected, selected]})


def test_snapshot_output_check_survives_edits_to_request_and_nested_copies() -> None:
    request = request_with(candidate(" Q1 "), candidate("q1"))
    snapshot = validate_candidate_bank(request)
    # 分别改写原请求和访问器返回的副本，检查两条引用路径都无法改变快照的选题范围。
    request.question_bank[0].id = "injected"
    request.question_bank[1].options.append("C")
    request.question_bank.clear()
    exposed = snapshot.candidates[0]
    exposed.id = "changed"
    assert isinstance(exposed.answer, dict)
    assert isinstance(exposed.answer["parts"], list)
    exposed.answer["parts"].append("C")
    response = GenerateResponse.model_validate({"questionIds": [" Q1 ", "q1"]})

    assert snapshot.candidate_ids == frozenset(response.question_ids)
    snapshot.validate_output_ids(response.question_ids)
    assert snapshot.candidates[0].answer == {"parts": ["A", True, 1]}
    assert snapshot.candidates[1].options == ["A", "B"]
    for invalid in ("injected", "changed", "Q1"):
        with pytest.raises(ValueError, match="候选题库"):
            snapshot.validate_output_ids([invalid])
    response.question_ids.append("q1")
    with pytest.raises(ValueError, match="重复"):
        snapshot.validate_output_ids(response.question_ids)


def test_invalid_snapshot_cannot_authorize_even_an_in_range_output() -> None:
    snapshot = validate_candidate_bank(request_with(candidate("q1"), candidate("q1")))
    with pytest.raises(ValueError, match="快照未通过"):
        snapshot.validate_output_ids(["q1"])
