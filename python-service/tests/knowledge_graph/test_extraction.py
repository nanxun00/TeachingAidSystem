"""规则抽取：知识点候选、关系候选与跨块合并。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.extraction.points import extract_point_candidates
from app.modules.knowledge_graph.extraction.pipeline import RuleBasedExtractor
from app.modules.knowledge_graph.extraction.relations import extract_relation_candidates
from app.modules.knowledge_graph.schemas import RelationType
from tests.knowledge_graph.conftest import make_chunk


def test_definition_captures_name_alias_and_description() -> None:
    chunk = make_chunk("二叉搜索树（BST）是一种有序的二叉树。")
    candidates, warnings = extract_point_candidates(chunk)
    assert warnings == []
    by_name = {candidate.name: candidate for candidate in candidates}
    assert "二叉搜索树" in by_name
    candidate = by_name["二叉搜索树"]
    assert candidate.aliases == ("BST",)
    assert candidate.description is not None
    assert "有序的二叉树" in candidate.description
    assert 0.0 < candidate.confidence <= 1.0
    assert candidate.source_references[0].chunk_id == chunk.chunk_id
    assert candidate.course_id == chunk.course_id


def test_heading_and_definition_raise_confidence() -> None:
    chunk = make_chunk(
        "1.2 递归终止条件\n递归终止条件是指递归不再继续调用自身并返回结果的判断条件。",
        section_path=("第1章 递归", "1.2 递归终止条件"),
    )
    candidates, _ = extract_point_candidates(chunk)
    candidate = next(item for item in candidates if item.name == "递归终止条件")
    assert candidate.confidence >= 0.9
    assert candidate.section_path == ("第1章 递归", "1.2 递归终止条件")


def test_multi_topic_heading_is_not_a_concept() -> None:
    chunk = make_chunk(
        "队列与字符串",
        section_path=("第2章 线性结构", "2.3 队列与字符串"),
    )
    candidates, _ = extract_point_candidates(chunk)
    assert candidates == []


def test_structural_labels_are_filtered() -> None:
    chunk = make_chunk("本章小结：重点复习。", section_path=())
    candidates, _ = extract_point_candidates(chunk)
    assert candidates == []


def test_empty_chunk_reports_warning() -> None:
    chunk = make_chunk("   ")
    candidates, warnings = extract_point_candidates(chunk)
    relations, relation_warnings = extract_relation_candidates(chunk)
    assert candidates == [] and warnings
    assert relations == [] and relation_warnings


def test_prerequisite_direction_from_text() -> None:
    chunk = make_chunk("学习递归之前需要先掌握函数调用栈。")
    relations, _ = extract_relation_candidates(chunk)
    assert any(
        relation.relation_type is RelationType.PREREQUISITE
        and relation.source_name == "函数调用栈"
        and relation.target_name == "递归"
        for relation in relations
    )


def test_multi_target_contains_relation() -> None:
    chunk = make_chunk("遍历包括前序遍历、中序遍历、后序遍历和层序遍历。")
    relations, _ = extract_relation_candidates(chunk)
    targets = {
        relation.target_name
        for relation in relations
        if relation.relation_type is RelationType.CONTAINS
        and relation.source_name == "遍历"
    }
    assert targets == {"前序遍历", "中序遍历", "后序遍历", "层序遍历"}


def test_part_of_and_successor_kept_as_input_forms() -> None:
    chunk = make_chunk("循环队列属于队列。二叉搜索树是二叉树的后继。")
    relations, _ = extract_relation_candidates(chunk)
    pairs = {(item.relation_type, item.source_name, item.target_name) for item in relations}
    assert (RelationType.PART_OF, "循环队列", "队列") in pairs
    assert (RelationType.SUCCESSOR, "二叉搜索树", "二叉树") in pairs


def test_self_relation_is_dropped_with_warning() -> None:
    chunk = make_chunk("二叉树是二叉树的一种。")
    relations, warnings = extract_relation_candidates(chunk)
    assert relations == []
    assert any("self relation" in warning for warning in warnings)


def test_pipeline_merges_across_chunks_and_adds_implicit_endpoints() -> None:
    extractor = RuleBasedExtractor()
    chunks = [
        make_chunk("递归是一种通过函数调用自身来解决问题的方法。", chunk_id="c1"),
        make_chunk("递归依赖于函数调用栈。", chunk_id="c2", chunk_index=1),
    ]
    result = extractor.extract(chunks)
    names = {candidate.name for candidate in result.points}
    assert {"递归", "函数调用栈"} <= names
    recursive = next(item for item in result.points if item.name == "递归")
    assert len(recursive.source_references) == 2
    assert len(result.relations) == 1
    relation = result.relations[0]
    assert relation.relation_type is RelationType.PREREQUISITE
    assert (relation.source_name, relation.target_name) == ("函数调用栈", "递归")


def test_pipeline_is_deterministic() -> None:
    extractor = RuleBasedExtractor()
    chunks = [make_chunk("栈是一种后进先出的线性表。线性表包括顺序表和链表。")]
    first = extractor.extract(chunks)
    second = extractor.extract(chunks)
    assert first.model_dump() == second.model_dump()


def test_pipeline_rejects_mixed_courses() -> None:
    with pytest.raises(GraphValidationError):
        RuleBasedExtractor().extract(
            [
                make_chunk("栈是一种线性表。", chunk_id="c1"),
                make_chunk("队列是一种线性表。", chunk_id="c2", course_id="course-other"),
            ]
        )


def test_pipeline_requires_chunks() -> None:
    with pytest.raises(GraphValidationError):
        RuleBasedExtractor().extract([])
