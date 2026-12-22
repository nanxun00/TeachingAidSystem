"""B 模块接口样例生成器（对应 docs/fixtures/knowledge-graph.json）。

样例全部来自真实 Service 的输出，不允许手写。契约测试
`tests/contract/test_knowledge_graph_interfaces.py` 会比对本函数的返回值与仓库中的
JSON 文件，样例与代码漂移会让测试失败。

重新生成（在 python-service/ 下）：

    python -m tests.knowledge_graph.interface_fixture
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.contracts.resources import DocumentChunk, RetrievalEvidence, SourceLocator
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import (
    CorrectionActor,
    GraphRevision,
    KnowledgePointStatus,
    PointPatch,
    RelationStatus,
    RelationType,
    SourceReference,
    UpdatePointCommand,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from tests.knowledge_graph.conftest import FixedClock, make_chunk

FIXTURE_PATH = (
    Path(__file__).resolve().parents[2] / "docs" / "fixtures" / "knowledge-graph.json"
)
SAMPLE_NOW = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)
COURSE_ID = "course-ds-demo"
ACTOR = CorrectionActor(user_id="teacher-001", request_id="req-kg-20261216-001")

_FIXTURE_NOTE = (
    "B 模块跨模块接口样例。由 python-service/tests/knowledge_graph/interface_fixture.py "
    "调用真实 Service 生成，勿手工编辑；字段名遵循 docs/contracts/python-data.md 第 4 节"
    "（camelCase）。全部为合成数据，不含真实课程资料、个人信息或密钥。"
)


def sample_chunks() -> tuple[DocumentChunk, ...]:
    """三块合成的数据结构语料，覆盖别名、章节、先修与包含关系。"""
    return (
        make_chunk(
            "递归是一种通过函数调用自身来解决问题的方法。\n"
            "函数调用栈是保存函数调用现场和返回地址的结构。\n"
            "递归依赖于函数调用栈。",
            chunk_id="chunk-kg-sample-001",
            chunk_index=0,
            chapter_id="ch-recursion",
            section_path=("第1章 递归",),
            document_id="doc-kg-sample-01",
        ),
        make_chunk(
            "二叉树是一种每个结点最多有两个子结点的树。\n"
            "二叉搜索树（BST）是一种有序的二叉树。\n"
            "二叉搜索树是二叉树的一种。\n"
            "二叉搜索树建立在二叉树的基础上。",
            chunk_id="chunk-kg-sample-002",
            chunk_index=1,
            chapter_id="ch-tree",
            section_path=("第3章 树",),
            document_id="doc-kg-sample-01",
        ),
        make_chunk(
            "遍历是指按某种次序访问树中全部结点的过程。\n"
            "在理解遍历之前需要先掌握递归。\n"
            "遍历包括前序遍历和中序遍历。",
            chunk_id="chunk-kg-sample-003",
            chunk_index=2,
            chapter_id="ch-tree",
            section_path=("第3章 树",),
            document_id="doc-kg-sample-01",
        ),
    )


def sample_retrieval_evidence() -> RetrievalEvidence:
    """A 的公开 RetrievalEvidence 样例，用于演示 B 只透传、不改写。"""
    return RetrievalEvidence(
        resource_id="res-ds-01",
        resource_version="03",
        chunk_id="chunk-kg-sample-002",
        content="二叉搜索树（BST）是一种有序的二叉树。",
        source_locator=SourceLocator(page_start=2),
        evidence_id="ev-sample-001",
        retrieval_score=0.87,
        rank=1,
        retrieval_trace_id="trace-kg-20261216-001",
    )


def _find_point(service: KnowledgeGraphService, name: str):
    matches = service.store.find_points(COURSE_ID, norm.name_key(name))
    assert len(matches) == 1, f"sample graph must contain exactly one {name}"
    return matches[0]


def _dump(model) -> dict:
    return json.loads(model.model_dump_json())


def _dump_unset(model) -> dict:
    return json.loads(model.model_dump_json(exclude_unset=True))


def build_sample_service() -> tuple[
    KnowledgeGraphService, tuple[DocumentChunk, ...], UpdatePointCommand, GraphRevision
]:
    """构建样例图谱：确认大部分节点与关系，保留一个待确认节点和一条待确认关系。"""
    chunks = sample_chunks()
    service = KnowledgeGraphService(
        settings=KnowledgeGraphSettings(), clock=FixedClock(SAMPLE_NOW)
    )
    service.build_graph(chunks)

    for name in ("递归", "函数调用栈", "二叉搜索树", "遍历", "前序遍历"):
        service.confirm_knowledge_point(
            COURSE_ID, _find_point(service, name).knowledge_point_id, actor=ACTOR
        )

    # "二叉树" 通过一条显式校准命令确认，使命令与修订记录都来自真实执行结果。
    binary_tree = _find_point(service, "二叉树")
    command = UpdatePointCommand(
        kind="UPDATE_POINT",
        course_id=COURSE_ID,
        knowledge_point_id=binary_tree.knowledge_point_id,
        changes=PointPatch(status=KnowledgePointStatus.CONFIRMED),
        reason="教师确认",
    )
    revision = service.apply_correction(
        command, actor=ACTOR, idempotency_key="kg-sample-corr-001"
    )

    # 中序遍历保持待确认，用于展示 pending 计数与默认查询过滤。
    middle_order = _find_point(service, "中序遍历")
    for relation in service.list_pending(COURSE_ID).relations:
        if relation.target_knowledge_point_id == middle_order.knowledge_point_id:
            continue
        service.set_relation_status(
            COURSE_ID, relation.relation_id, RelationStatus.CONFIRMED, actor=ACTOR
        )
    return service, chunks, command, revision


def build_interface_fixture() -> dict:
    """返回与 docs/fixtures/knowledge-graph.json 完全一致的样例字典。"""
    service, chunks, command, revision = build_sample_service()

    binary_search_tree = _find_point(service, "二叉搜索树")
    function_stack = _find_point(service, "函数调用栈")
    recursion = _find_point(service, "递归")
    traversal = _find_point(service, "遍历")

    prerequisite_relation = next(
        relation
        for relation in service.list_relations(COURSE_ID)
        if relation.relation_type is RelationType.PREREQUISITE
        and relation.source_knowledge_point_id == function_stack.knowledge_point_id
        and relation.target_knowledge_point_id == recursion.knowledge_point_id
    )

    binary_tree = _find_point(service, "二叉树")
    retrieval_evidence = sample_retrieval_evidence()

    return {
        "_说明": _FIXTURE_NOTE,
        "aToB_documentChunk": _dump(chunks[0]),
        "bSourceReference": _dump(SourceReference.from_chunk(chunks[0])),
        "bToC_knowledgePoint": _dump(binary_search_tree),
        "bToC_knowledgeRelation": _dump(prerequisite_relation),
        "bToC_matchResult": _dump(
            service.match_knowledge_points(COURSE_ID, "二叉搜索树", limit=2)
        ),
        "bToD_pathReport": _dump(
            service.prerequisites(traversal.knowledge_point_id, max_depth=2)
        ),
        "bToD_subgraph": _dump(
            service.query_subgraph(
                COURSE_ID, [traversal.knowledge_point_id], depth=1
            )
        ),
        "bToAgent_graphEvidence": _dump(
            service.find_evidence(
                COURSE_ID,
                "遍历和递归有什么关系",
                max_depth=1,
                retrieval_evidences=(retrieval_evidence,),
            )
        ),
        "bToFrontend_knowledgeGraphView": _dump(
            service.export_graph(COURSE_ID, include_pending=True)
        ),
        # javaToB 是输入样例，按 Java 实际会发送的最小字段集（exclude_unset）输出。
        "javaToB_updatePointCommand": _dump_unset(command),
        "bToJava_graphRevision": _dump(revision),
    }


def write_interface_fixture(path: Path | None = None) -> Path:
    target = path or FIXTURE_PATH
    target.write_text(
        json.dumps(build_interface_fixture(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return target


if __name__ == "__main__":
    written = write_interface_fixture()
    print(f"wrote {written}")
