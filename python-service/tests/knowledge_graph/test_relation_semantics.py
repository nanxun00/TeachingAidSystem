"""关系类型的方向语义、折叠与校验。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.relations.semantics import (
    DIRECTION_DESCRIPTIONS,
    canonical_edge,
    describe_direction,
    is_symmetric,
    parse_relation_type,
    relation_priority,
    validate_edge,
)
from app.modules.knowledge_graph.schemas import RelationType


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("prerequisite", RelationType.PREREQUISITE),
        ("PREREQUISITE", RelationType.PREREQUISITE),
        ("先修", RelationType.PREREQUISITE),
        ("belongs_to", RelationType.PART_OF),
        ("从属", RelationType.PART_OF),
        ("包含", RelationType.CONTAINS),
        ("parallel", RelationType.PARALLEL),
    ],
)
def test_parse_relation_type_accepts_documented_spellings(
    text: str, expected: RelationType
) -> None:
    assert parse_relation_type(text) is expected


def test_parse_relation_type_rejects_unknown() -> None:
    with pytest.raises(GraphValidationError):
        parse_relation_type("depends_on")
    with pytest.raises(GraphValidationError):
        parse_relation_type("   ")


def test_successor_folds_to_reversed_prerequisite() -> None:
    relation_type, source, target = canonical_edge(
        RelationType.SUCCESSOR, "kp_tree", "kp_binary_tree"
    )
    assert relation_type is RelationType.PREREQUISITE
    assert (source, target) == ("kp_binary_tree", "kp_tree")


def test_part_of_folds_to_reversed_contains() -> None:
    relation_type, source, target = canonical_edge(
        RelationType.PART_OF, "kp_queue", "kp_circular_queue"
    )
    assert relation_type is RelationType.CONTAINS
    assert (source, target) == ("kp_circular_queue", "kp_queue")


def test_canonical_types_keep_direction() -> None:
    for relation_type in (
        RelationType.PREREQUISITE,
        RelationType.CONTAINS,
        RelationType.RELATED,
        RelationType.PARALLEL,
    ):
        assert canonical_edge(relation_type, "a", "b") == (relation_type, "a", "b")


def test_symmetric_types() -> None:
    assert is_symmetric(RelationType.RELATED)
    assert is_symmetric(RelationType.PARALLEL)
    assert not is_symmetric(RelationType.PREREQUISITE)
    assert not is_symmetric(RelationType.CONTAINS)


def test_validate_edge_rejects_self_loop_and_empty_endpoints() -> None:
    with pytest.raises(GraphValidationError):
        validate_edge(RelationType.PREREQUISITE, "kp_a", "kp_a")
    with pytest.raises(GraphValidationError):
        validate_edge(RelationType.CONTAINS, "", "kp_a")
    validate_edge(RelationType.RELATED, "kp_a", "kp_a")


def test_direction_descriptions_cover_all_types() -> None:
    assert set(DIRECTION_DESCRIPTIONS) == set(RelationType)
    for relation_type in RelationType:
        assert describe_direction(relation_type)


def test_expansion_priority_prefers_prerequisite() -> None:
    assert relation_priority(RelationType.PREREQUISITE) < relation_priority(
        RelationType.RELATED
    )
    assert relation_priority(RelationType.CONTAINS) < relation_priority(
        RelationType.PARALLEL
    )
