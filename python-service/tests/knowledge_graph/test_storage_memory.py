"""内存图存储：索引、邻接、版本与修订。"""

from __future__ import annotations

from app.modules.knowledge_graph.schemas import (
    KnowledgePointStatus,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.storage.base import GraphStore
from app.modules.knowledge_graph.storage.memory import InMemoryGraphStore
from app.modules.knowledge_graph.entities import normalization as norm
from tests.knowledge_graph.conftest import (
    FIXED_NOW,
    make_point,
    make_relation,
    make_source,
)


def test_store_satisfies_protocol() -> None:
    assert isinstance(InMemoryGraphStore(), GraphStore)


def test_version_starts_at_zero_and_increments(store: InMemoryGraphStore) -> None:
    assert store.current_version("course-ds-demo") == "v0"
    assert store.bump_version("course-ds-demo") == "v1"
    assert store.bump_version("course-ds-demo") == "v2"
    assert store.current_version("course-ds-demo") == "v2"


def test_point_index_tracks_name_and_alias_changes(store: InMemoryGraphStore) -> None:
    point = make_point(name="二叉搜索树", aliases=("BST",))
    store.upsert_point(point)
    assert [item.name for item in store.find_points("course-ds-demo", norm.name_key("bst"))] == [
        "二叉搜索树"
    ]

    renamed = point.model_copy(update={"name": "二叉查找树", "aliases": ("BST", "二叉搜索树")})
    store.upsert_point(renamed)
    assert store.find_points("course-ds-demo", norm.name_key("二叉搜索树"))[0].name == "二叉查找树"
    assert store.find_points("course-ds-demo", norm.name_key("二叉搜索树"))[0].knowledge_point_id == point.knowledge_point_id
    assert store.point_count("course-ds-demo") == 1


def test_neighbors_filter_by_direction_type_and_status(store: InMemoryGraphStore) -> None:
    store.upsert_point(make_point(knowledge_point_id="kp_a", name="递归"))
    store.upsert_point(make_point(knowledge_point_id="kp_b", name="栈"))
    confirmed = make_relation(
        relation_id="rel_1",
        source_knowledge_point_id="kp_b",
        target_knowledge_point_id="kp_a",
        status=RelationStatus.CONFIRMED,
    )
    pending = make_relation(
        relation_id="rel_2",
        source_knowledge_point_id="kp_a",
        target_knowledge_point_id="kp_b",
        relation_type=RelationType.RELATED,
    )
    store.upsert_relation(confirmed)
    store.upsert_relation(pending)

    out_edges = store.neighbors("kp_b", direction="out")
    assert [item.relation_id for item in out_edges] == ["rel_1"]
    in_edges = store.neighbors("kp_b", direction="in")
    assert [item.relation_id for item in in_edges] == ["rel_2"]
    assert len(store.neighbors("kp_b", direction="both")) == 2
    assert [
        item.relation_id
        for item in store.neighbors("kp_b", direction="both", relation_types=(RelationType.RELATED,))
    ] == ["rel_2"]
    assert [
        item.relation_id
        for item in store.neighbors(
            "kp_b", direction="both", statuses=(RelationStatus.CONFIRMED,)
        )
    ] == ["rel_1"]


def test_remove_relation_updates_indexes(store: InMemoryGraphStore) -> None:
    store.upsert_point(make_point(knowledge_point_id="kp_a"))
    store.upsert_point(make_point(knowledge_point_id="kp_b", name="栈"))
    relation = make_relation()
    store.upsert_relation(relation)
    assert store.relation_count("course-ds-demo") == 1
    assert store.remove_relation(relation.relation_id) is True
    assert store.remove_relation(relation.relation_id) is False
    assert store.relation_count("course-ds-demo") == 0
    assert list(store.neighbors("kp_a", direction="both")) == []


def test_relation_status_filter(store: InMemoryGraphStore) -> None:
    store.upsert_point(make_point(knowledge_point_id="kp_a"))
    store.upsert_point(make_point(knowledge_point_id="kp_b", name="栈"))
    store.upsert_relation(make_relation(relation_id="rel_1"))
    store.upsert_relation(
        make_relation(relation_id="rel_2", status=RelationStatus.CONFIRMED)
    )
    confirmed = store.list_relations(
        "course-ds-demo", statuses=(RelationStatus.CONFIRMED,)
    )
    assert [item.relation_id for item in confirmed] == ["rel_2"]
    assert [item.relation_id for item in store.list_relations("other-course")] == []


def test_revisions_and_idempotency(store: InMemoryGraphStore) -> None:
    from app.modules.knowledge_graph.schemas import CorrectionActor, GraphRevision

    revision = GraphRevision(
        revision_id="rv_1",
        course_id="course-ds-demo",
        kind="UPDATE_POINT",
        graph_version_before="v0",
        graph_version_after="v1",
        actor=CorrectionActor(user_id="teacher-001"),
        before={"knowledgePoint": None},
        after={"knowledgePoint": None},
        affected_knowledge_point_ids=("kp_test",),
        occurred_at=FIXED_NOW,
        idempotency_key="key-1",
    )
    store.append_revision(revision)
    assert [item.revision_id for item in store.list_revisions("course-ds-demo")] == ["rv_1"]
    assert store.find_revision_by_idempotency_key("course-ds-demo", "key-1") is revision
    assert store.find_revision_by_idempotency_key("course-ds-demo", "key-2") is None
    assert store.find_revision_by_idempotency_key("other-course", "key-1") is None


def test_get_returns_none_for_unknown(store: InMemoryGraphStore) -> None:
    assert store.get_point("kp_missing") is None
    assert store.get_relation("rel_missing") is None


def test_upsert_point_keeps_single_row(store: InMemoryGraphStore) -> None:
    point = make_point()
    store.upsert_point(point)
    store.upsert_point(point.model_copy(update={"status": KnowledgePointStatus.CONFIRMED}))
    rows = store.list_points("course-ds-demo")
    assert len(rows) == 1
    assert rows[0].status is KnowledgePointStatus.CONFIRMED
    assert make_source().resource_version == "03"
