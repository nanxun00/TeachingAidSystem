"""Java payloads through the shared application factory."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(Settings(enable_paper_learning_routes=True)),
                      raise_server_exceptions=False)


def example(name: str) -> dict:
    path = Path(__file__).parent / "fixtures/paper_learning" / (name + ".json")
    return json.loads(path.read_text(encoding="utf8"))


@pytest.mark.parametrize(("path", "name"), [
    ("/analysis", "java_student_analysis"),
    ("/paper/generate/teacher", "teacher_java"),
])
def test_java_endpoint(client: TestClient, path: str, name: str) -> None:
    data = example(name)
    r = client.post(path, json=data["request"], headers={"X-Request-ID": "demo-java"})
    assert r.status_code == 200 and r.json() == data["response"]
    assert r.headers["X-Request-ID"] == "demo-java"
    assert client.get(path).status_code == 405
    assert client.post(path, json={}).status_code == 422
    paths = client.get("/openapi.json").json()["paths"]
    assert path in paths and "/paper/generate" not in paths


def test_courses_never_share_statistics(client: TestClient) -> None:
    raw = example("java_student_analysis")["request"]
    a, b = raw["testRecords"][0]["answers"]
    b.update(courseId="other", pointId=a["pointId"])
    text = client.post("/analysis", json=raw).json()["report"]["full"]
    assert text.count("共 1 次作答") == 2 and text.count("模拟试卷") == 1
    b.update(courseId="")
    text = client.post("/analysis", json=raw).json()["report"]["full"]
    assert "1 道题缺少课程" in text and "共 1 次作答" in text


def test_repeated_records_and_scope(client: TestClient) -> None:
    raw = example("java_student_analysis")["request"]
    rows = raw["testRecords"]
    rows.append(deepcopy(rows[0]))
    rows[0]["paperName"] = "PRIVATE"
    r = client.post("/analysis", json=raw)
    assert r.status_code == 422 and "PRIVATE" not in r.text
    rows[-1]["recordId"] = "other"
    assert client.post("/analysis", json=raw).status_code == 422
    rows.pop()
    raw["paperScope"] = "papers"
    assert client.post("/analysis", json=raw).status_code == 422
    rows.clear()
    assert "暂无" in client.post("/analysis", json=raw).json()["report"]["full"]
