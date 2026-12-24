"""D integration with Java-shaped fixtures, real B graph and A in-memory search."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from app.contracts.identity import VerifiedUserContext
from app.core.exceptions import AuthorizationError, ConflictError, DependencyUnavailableError
from app.modules.knowledge_engine.retrieval.index import InMemoryBM25Index
from app.modules.knowledge_engine.retrieval.service import RetrievalApplicationService
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.learning_analytics.java_analysis import StudentAnalysisRequest
from app.modules.learning_analytics.java_snapshot import AnswerFacts, from_test_records, student_response
from app.modules.learning_analytics.workflow import analyze_course
from app.modules.paper_generation.java_snapshot import generate_from_bank
from app.modules.paper_generation.schemas import PaperConstraint, PaperGenerationResult
from app.schemas.ai_contracts import AnalysisRequest, GenerateRequest
from tests.knowledge_graph.interface_fixture import COURSE_ID, build_sample_service


def payload(name: str) -> dict:
    path = Path(__file__).resolve().parents[1] / "docs/fixtures/contracts.json"
    return next(case["request"] for case in json.loads(path.read_text(encoding="utf8"))["cases"]
                if case["name"] == name)


def test_java_bank_and_point_budget() -> None:
    raw = payload("paper_generate")
    raw.update(counts={"single": 2}, total=10, requirement="A 4分，B 60%")
    raw["questionBank"] = [
        dict(raw["questionBank"][0], id=key, score=score, point=key[0])
        for key, score in [("A1", 5), ("A2", 4), ("B1", 5), ("B2", 6)]
    ]
    request = GenerateRequest.model_validate(raw)
    rule = PaperConstraint(course_id="c", total_score=10, question_count_by_type={"single": 2},
                           knowledge_point_scores={"A": 4}, knowledge_point_ratios={"B": 0.6})
    points = {q.id: (q.point,) for q in request.question_bank}

    def run() -> PaperGenerationResult:
        return generate_from_bank(request, rule, authorized_course_id="c", points_by_question=points)

    draft = run().drafts[0]
    assert set(draft.selected_question_ids) == {"A2", "B2"}
    assert draft.constraint_check.actual_knowledge_point_scores == {"A": 4, "B": 6}
    points["A2"] = ("A", "B")
    assert not run().diagnostic.feasible
    rule.scoring_point_by_question["A2"] = "A"
    assert run().diagnostic.feasible
    rule.knowledge_point_scores["A"] = 3
    assert not run().diagnostic.feasible
    rule.knowledge_point_scores["A"] = 5
    assert not run().diagnostic.feasible
    rule.knowledge_point_scores.update(A=3, B=1)
    assert not run().diagnostic.feasible


class SampleAccess:
    async def ensure_can_search_course(self, principal, course_id):
        if principal.user_id != "demo" or course_id != COURSE_ID:
            raise AuthorizationError()

    async def filter_chunks(self, principal, course_id, chunks):
        return tuple(c for c in chunks if c.course_id == course_id)


async def course_services() -> tuple[dict, InMemoryBM25Index]:
    graph, chunks, _, _ = build_sample_service()
    index = InMemoryBM25Index()
    await index.build(tuple(DocumentChunk.model_validate({
        **chunk.model_dump(), "chunkSetId": "demo", "chunkConfigHash": "demo",
    }) for chunk in chunks))
    retrieval = RetrievalApplicationService(index=index, access_policy=SampleAccess())
    principal = VerifiedUserContext(user_id="demo", roles=("STUDENT",), token_issuer="demo",
                                    token_audience=("demo",), expires_at="2099-01-01T00:00:00Z",
                                    request_id="demo")
    return dict(graph=graph, retrieval=retrieval, principal=principal,
                authorized_course_id=COURSE_ID), index


@pytest.mark.anyio
async def test_java_final_through_graph_and_retrieval() -> None:
    args, _ = await course_services()
    graph = args["graph"]
    ids = {p.name: p.knowledge_point_id for p in graph.list_knowledge_points(COURSE_ID)}
    records = []
    for i in range(3):
        records.append(dict(
            recordId=f"attempt-{i}", paperId="same", paperName="练习", ts=1700000000000 + i,
            fullScore=10, earnedScore=0, accuracy=0, questionCount=2, correctCount=0,
            answers=[
                dict(answerId=f"answer-{i}-{j}", courseId=COURSE_ID, pointId=ids[name],
                     point=name, qid=f"question-{j}", fullScore=5, gotScore=0,
                     correct=False, studentAnswer="private", timeSeconds=30)
                for j, name in enumerate(["遍历", "递归"])
            ],
        ))
    request = StudentAnalysisRequest.model_validate_json(json.dumps(dict(
        reportType="analysis", paperScope="papers", paperIds=["same"],
        paperCount=1, testRecords=records,
    )))
    response = await request.analyze_with_resources(**args)
    text = response.report.full
    assert "6 条作答记录" in text and "递归 → 遍历" in text
    assert "递归推荐资料" in text and "遍历推荐资料" in text
    assert all(s not in text for s in ("private", "attempt-", "answer-", "question-"))
    assert set(json.loads(response.model_dump_json())["report"]) == {"full"}
    offline = Mock()
    offline.query_subgraph.side_effect = DependencyUnavailableError()
    fallback = await request.analyze_with_resources(**{**args, "graph": offline})
    assert "6 条作答记录" in fallback.report.full and "推荐资料" not in fallback.report.full
    with pytest.raises(AuthorizationError):
        await request.analyze_with_resources(**{
            **args, "principal": args["principal"].model_copy(update={"user_id": "other"}),
        })


@pytest.mark.anyio
async def test_authorized_learning_workflow() -> None:
    args, index = await course_services()
    graph, retrieval, principal = args["graph"], args["retrieval"], args["principal"]
    ids = {p.name: p.knowledge_point_id for p in graph.list_knowledge_points(COURSE_ID)}
    raw = payload("analysis")
    record = raw["testRecords"][0]
    record.update(score=0, total=30, accuracy=0)
    names = ["遍历", "递归"] * 3
    record["answers"] = [
        dict(record["answers"][0], qid=str(i), correct=False, score=0, point=name)
        for i, name in enumerate(names)
    ]
    request = AnalysisRequest.model_validate(raw)
    with pytest.raises(ValueError):
        from_test_records(request, authorized_course_id=COURSE_ID, facts={})
    facts = {
        (record["paperId"], record["ts"], str(i)): AnswerFacts(
            course_id=COURSE_ID, answer_record_id=f"r{i}", exam_id="exam",
            earned_score=0, max_score=5, knowledge_point_ids=(ids[name],),
        ) for i, name in enumerate(names)
    }
    data = from_test_records(request, authorized_course_id=COURSE_ID, facts=facts)
    report = await analyze_course(data, **args)
    assert [s.knowledge_point_id for s in report.learning_plan.steps] == [ids["递归"], ids["遍历"]]
    assert all(s.resource_evidence_ids for s in report.learning_plan.steps)
    assert any(f.possible_upstream_cause for f in report.prerequisite_findings)
    assert all(r.retrieval_evidence.resource_id for r in report.recommendations)
    text = student_response(
        report, authorized_course_id=COURSE_ID, point_names={v: k for k, v in ids.items()},
    ).report.full
    assert "递归 → 遍历" in text
    assert "r0" not in text and "q-demo-stack" not in text
    failed_graph = Mock()
    failed_graph.query_subgraph.side_effect = DependencyUnavailableError()
    offline = await analyze_course(data, **{**args, "graph": failed_graph})
    assert offline.mastery_items == report.mastery_items
    assert not offline.prerequisite_findings and not offline.recommendations
    assert any("图谱查询暂不可用" in warning for warning in offline.warnings)

    views = [graph.query_subgraph(COURSE_ID, [p.knowledge_point_id], depth=1)
             for p in report.weaknesses]
    failed_graph.query_subgraph.side_effect = [
        views[0], views[1].model_copy(update={"graph_version": "changed"}),
    ]
    with pytest.raises(ConflictError):
        await analyze_course(data, **{**args, "graph": failed_graph})
    failed_graph.query_subgraph.side_effect = [views[0].model_copy(update={"course_id": "other"})]
    with pytest.raises(AuthorizationError):
        await analyze_course(data, **{**args, "graph": failed_graph})

    wrong_course = AsyncMock(spec=RetrievalApplicationService)
    hits = await retrieval.search("递归", course_id=COURSE_ID, principal=principal)
    wrong_course.search.return_value = hits.model_copy(update={"course_id": "other"})
    with pytest.raises(AuthorizationError):
        await analyze_course(data, **{**args, "retrieval": wrong_course})
    with pytest.raises(AuthorizationError):
        await analyze_course(data, **{**args, "authorized_course_id": "other"})
    with pytest.raises(AuthorizationError):
        await analyze_course(data, **{**args, "principal": principal.model_copy(update={"user_id": "x"})})
    await index.build(())
    empty = await analyze_course(data, **args)
    assert empty.weaknesses == report.weaknesses
    assert not empty.recommendations
    assert any("未检索到" in warning for warning in empty.warnings)

    async def stalled(*args, **kwargs):
        await asyncio.sleep(10)

    slow = AsyncMock(spec=RetrievalApplicationService)
    slow.search.side_effect = stalled
    degraded = await analyze_course(data, **{**args, "retrieval": slow}, timeout_seconds=0.2)
    assert degraded.mastery_items == report.mastery_items
    assert not degraded.recommendations
    assert any("检索暂不可用" in warning for warning in degraded.warnings)
