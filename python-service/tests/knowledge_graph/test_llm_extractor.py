"""模型抽取适配器：严格校验、来源注入与两路合并。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.errors import GraphModelError, GraphValidationError
from app.modules.knowledge_graph.extraction.llm import ModelBackedExtractor
from app.modules.knowledge_graph.extraction.pipeline import (
    RuleBasedExtractor,
    merge_extractions,
)
from app.modules.knowledge_graph.schemas import RelationType
from tests.knowledge_graph.conftest import make_chunk


class FakeModel:
    """同步结构化模型替身：返回预设对象，可配置为抛出异常。"""

    model_name = "fake-chat"
    prompt_version = "prompt-v1"

    def __init__(self, payload: object = None, error: Exception | None = None) -> None:
        self.payload = payload
        self.error = error
        self.calls: list[dict] = []

    def __call__(self, payload: dict) -> object:
        self.calls.append(payload)
        if self.error is not None:
            raise self.error
        return self.payload


def test_valid_payload_becomes_candidates_with_injected_source() -> None:
    chunk = make_chunk("递归是一种通过函数调用自身来解决问题的方法。")
    model = FakeModel(
        {
            "points": [
                {"name": "递归", "aliases": ["递推式"], "confidence": 0.88, "description": "自调用"}
            ],
            "relations": [],
        }
    )
    result = ModelBackedExtractor(model).extract([chunk])
    assert result.chunks_processed == 1
    assert len(result.points) == 1
    candidate = result.points[0]
    assert candidate.name == "递归"
    assert candidate.aliases == ("递推式",)
    assert candidate.confidence == 0.88
    assert candidate.source_references[0].chunk_id == chunk.chunk_id
    assert candidate.extraction.model == "fake-chat"
    assert candidate.extraction.prompt_version == "prompt-v1"
    assert model.calls[0]["chunkId"] == chunk.chunk_id


def test_model_cannot_supply_status_or_sources() -> None:
    chunk = make_chunk("递归是一种通过函数调用自身来解决问题的方法。")
    model = FakeModel(
        {
            "points": [
                {
                    "name": "递归",
                    "confidence": 0.99,
                    "status": "CONFIRMED",
                    "sourceChunkIds": ["伪造来源"],
                }
            ],
            "relations": [],
        }
    )
    result = ModelBackedExtractor(model).extract([chunk])
    point = result.points[0]
    # 模型输出里没有状态字段，来源也只来自当前文档块。
    assert not hasattr(point, "status")
    assert point.source_references[0].chunk_id == chunk.chunk_id


def test_invalid_items_are_dropped_with_warnings() -> None:
    chunk = make_chunk("递归是一种通过函数调用自身来解决问题的方法。")
    model = FakeModel(
        {
            "points": [
                {"name": "", "confidence": 0.9},
                {"name": "本章", "confidence": 0.9},
                {"name": "递归", "confidence": "high"},
                "not-an-object",
            ],
            "relations": [
                {"source": "递归", "target": "递归", "relationType": "PREREQUISITE"},
                {"source": "递归", "target": "栈", "relationType": "depends_on"},
                {"source": "递归", "relationType": "RELATED"},
                {"source": "递归", "target": "栈", "relationType": "prerequisite", "confidence": 0.7},
            ],
        }
    )
    result = ModelBackedExtractor(model).extract([chunk])
    assert [point.name for point in result.points] == ["递归"]
    assert result.points[0].confidence == 0.6  # 非法置信度回落到默认值
    assert len(result.relations) == 1
    assert result.relations[0].relation_type is RelationType.PREREQUISITE
    assert any("invalid name" in warning for warning in result.warnings)
    assert any("unknown type" in warning for warning in result.warnings)
    assert any("non-object" in warning for warning in result.warnings)


def test_json_string_output_is_parsed() -> None:
    chunk = make_chunk("栈是一种后进先出的线性表。")
    model = FakeModel('{"points": [{"name": "栈", "confidence": 0.8}], "relations": []}')
    result = ModelBackedExtractor(model).extract([chunk])
    assert [point.name for point in result.points] == ["栈"]


def test_model_failure_raises_module_error() -> None:
    chunk = make_chunk("栈是一种后进先出的线性表。")
    with pytest.raises(GraphModelError):
        ModelBackedExtractor(FakeModel(error=RuntimeError("boom"))).extract([chunk])


def test_mixed_courses_rejected() -> None:
    with pytest.raises(GraphValidationError):
        ModelBackedExtractor(FakeModel({"points": [], "relations": []})).extract(
            [
                make_chunk("栈是一种线性表。", chunk_id="c1"),
                make_chunk("队列是一种线性表。", chunk_id="c2", course_id="course-other"),
            ]
        )


def test_merge_extractions_combines_sources_and_confidence() -> None:
    chunk = make_chunk("递归是一种通过函数调用自身来解决问题的方法。")
    rule_result = RuleBasedExtractor().extract([chunk])
    model_result = ModelBackedExtractor(
        FakeModel(
            {
                "points": [
                    {"name": "递归", "confidence": 0.95, "description": "模型给出的定义"},
                    {"name": "尾递归", "confidence": 0.7},
                ],
                "relations": [
                    {"source": "递归", "target": "尾递归", "relationType": "related", "confidence": 0.8}
                ],
            }
        )
    ).extract([chunk])

    merged = merge_extractions(rule_result, model_result)
    by_name = {point.name: point for point in merged.points}
    assert set(by_name) == {"递归", "尾递归"}
    assert by_name["递归"].confidence == 0.95
    assert len(by_name["递归"].source_references) == 1
    assert merged.extractor == "rule-based+model-assisted"
    assert [relation.relation_type for relation in merged.relations] == [
        RelationType.RELATED
    ]
