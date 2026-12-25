"""HTTP checks for the Java teacher snapshot, without real records or secrets."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import teacher_paper
from app.main import create_app
from app.schemas.teacher_paper import TeacherGenerateRequest

PATH = "/paper/generate"


@pytest.fixture
def sample() -> dict:
    path = Path(__file__).parent / "fixtures/paper_learning/teacher_java.json"
    return json.loads(path.read_text(encoding="utf8"))


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(teacher_paper.create_teacher_app(), raise_server_exceptions=False)


def test_teacher_contract(client: TestClient, sample: dict) -> None:
    raw = sample["request"]
    model = TeacherGenerateRequest.model_validate(raw)
    assert model.model_dump(exclude_unset=True) == raw
    r = client.post(PATH, json=raw, headers={"X-Request-ID": "teacher-test"})
    assert r.status_code == 200 and r.json() == sample["response"]
    assert r.headers["X-Request-ID"] == "teacher-test"
    operation = client.get("/openapi.json").json()["paths"][PATH]["post"]
    assert set(operation["responses"]) == {"200", "4XX", "500"}
    assert PATH not in create_app().openapi()["paths"]


@pytest.mark.parametrize("mode", ["empty", "inactive", "missing", "wrong_score"])
def test_unsatisfied(client: TestClient, sample: dict, mode: str) -> None:
    raw = sample["request"]
    candidates = raw["candidates"]
    if mode == "empty":
        candidates.clear()
    elif mode == "inactive":
        candidates[-1]["active"] = False
    elif mode == "missing":
        candidates.pop()
    else:
        candidates[-1]["score"] = 5
    r = client.post(PATH, json=raw)
    assert r.status_code == 200 and r.json() == {"questionIds": []}


@pytest.mark.parametrize("patch", [
    {"courseId": "other"}, {"questionId": "q2"}, {"questionId": " "},
    {"score": -1}, {"active": "false"}, {"knowledgePointIds": []},
    {"knowledgePointIds": ["kp1", "kp2"]}, {"unexpected": "private"},
])
def test_reject_candidate(client: TestClient, sample: dict, patch: dict) -> None:
    raw = sample["request"]
    raw["candidates"][0].update(patch)
    r = client.post(PATH, json=raw)
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"
    assert "private" not in r.text


@pytest.mark.parametrize("patch", [
    {"candidateSetVersion": None}, {"courseId": ""}, {"knowledgePointRatios": {"kp1": 0.4}},
    {"knowledgePointScores": {"kp1": 5}}, {"questionCountByType": {"single": True}},
    {"targetDifficultyRatio": {"medium": -1}}, {"questionCountByType": {}},
    {"knowledgePointRatios": {"kp2": 60}}, {"scoringPointByQuestion": {"q5": "kp1"}},
])
def test_reject_constraints(client: TestClient, sample: dict, patch: dict) -> None:
    raw = sample["request"]
    raw["constraints"].update(patch)
    assert client.post(PATH, json=raw).status_code == 422


def test_multiple_points_and_soft_target(client: TestClient, sample: dict) -> None:
    raw = sample["request"]
    raw["candidates"][0]["knowledgePointIds"].append("kp2")
    raw["constraints"]["scoringPointByQuestion"] = {"q1": "kp1"}
    raw["constraints"]["targetDifficultyRatio"] = {"easy": 1}
    assert client.post(PATH, json=raw).json() == sample["response"]


@pytest.mark.parametrize("ratio", [0.55, 0.56, 0.64])
def test_java_point_rounding(client: TestClient, sample: dict, ratio: float) -> None:
    raw = sample["request"]
    raw["constraints"]["knowledgePointRatios"] = {"kp2": ratio}
    assert client.post(PATH, json=raw).json() == sample["response"]


def test_zero_point_budget(client: TestClient, sample: dict) -> None:
    raw = sample["request"]
    raw["constraints"]["knowledgePointScores"] = {"kp1": 0}
    assert client.post(PATH, json=raw).json() == {"questionIds": []}
    raw["constraints"]["knowledgePointScores"] = {"kp3": 0}
    assert client.post(PATH, json=raw).json() == sample["response"]


def test_http_errors(client: TestClient, sample: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    wrong = client.get(PATH)
    assert wrong.status_code == 405 and "POST" in wrong.headers["allow"]

    def fail(payload: TeacherGenerateRequest) -> None:
        raise RuntimeError("private")

    monkeypatch.setattr(teacher_paper, "generate_teacher_response", fail)
    result = client.post(PATH, json=sample["request"])
    assert result.status_code == 500 and result.json()["code"] == "INTERNAL_ERROR"
    assert "private" not in result.text and result.headers["X-Request-ID"]
