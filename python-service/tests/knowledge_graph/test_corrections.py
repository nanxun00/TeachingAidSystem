"""校准与版本：修改、合并、拆分、失效、幂等与修订记录。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import (
    GraphConflictError,
    GraphNotFoundError,
)
from app.modules.knowledge_graph.schemas import (
    DisablePointCommand,
    KnowledgePointStatus,
    MergePointsCommand,
    PointPatch,
    RelationStatus,
    RelationType,
    SetRelationStatusCommand,
    SplitPointCommand,
    SplitPointPart,
    UpdatePointCommand,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.storage.memory import InMemoryGraphStore
from tests.knowledge_graph.conftest import make_chunk, make_point

COURSE = "course-ds-demo"


def find(service: KnowledgeGraphService, name: str):
    matches = service.store.find_points(COURSE, norm.name_key(name))
    assert matches, f"missing knowledge point: {name}"
    return matches[0]


@pytest.fixture()
def tree_graph(service: KnowledgeGraphService) -> KnowledgeGraphService:
    chunk = make_chunk(
        "二叉树是一种每个结点最多有两个子结点的树。\n"
        "二叉搜索树是二叉树的一种。\n"
        "平衡二叉树是二叉搜索树的一种。",
        chunk_id="chunk-tree",
        chapter_id="ch-tree",
        section_path=("第3章 树",),
    )
    service.build_graph([chunk])
    return service


def test_update_renames_and_keeps_old_name_as_alias(
    service: KnowledgeGraphService, actor
) -> None:
    service.build_graph([make_chunk("递归是一种通过函数调用自身来解决问题的方法。")])
    point = find(service, "递归")
    revision = service.apply_correction(
        UpdatePointCommand(
            course_id=COURSE,
            knowledge_point_id=point.knowledge_point_id,
            changes=PointPatch(name="递归方法", description="函数调用自身的写法"),
            reason="统一术语",
        ),
        actor=actor,
    )
    updated = service.get_knowledge_point(point.knowledge_point_id)
    assert updated.name == "递归方法"
    assert "递归" in updated.aliases
    assert updated.description == "函数调用自身的写法"
    assert find(service, "递归").knowledge_point_id == point.knowledge_point_id
    assert revision.graph_version_before == "v1"
    assert revision.graph_version_after == "v2"
    assert revision.before is not None and revision.after is not None
    assert revision.before["knowledgePoint"]["name"] == "递归"
    assert revision.after["knowledgePoint"]["name"] == "递归方法"
    assert revision.actor.user_id == "teacher-001"
    assert revision.reason == "统一术语"


def test_empty_patch_rejected(service: KnowledgeGraphService, actor) -> None:
    service.build_graph([make_chunk("递归是一种通过函数调用自身来解决问题的方法。")])
    point = find(service, "递归")
    with pytest.raises(GraphConflictError):
        service.apply_correction(
            UpdatePointCommand(
                course_id=COURSE,
                knowledge_point_id=point.knowledge_point_id,
                changes=PointPatch(),
            ),
            actor=actor,
        )


def test_confirm_requires_source_references(
    store: InMemoryGraphStore, settings, fixed_clock, actor
) -> None:
    service = KnowledgeGraphService(store=store, settings=settings, clock=fixed_clock)
    store.upsert_point(
        make_point(knowledge_point_id="kp_no_source", source_references=())
    )
    with pytest.raises(GraphConflictError):
        service.confirm_knowledge_point(COURSE, "kp_no_source", actor=actor)


def test_status_change_to_merged_is_rejected(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    bst = find(tree_graph, "二叉搜索树")
    with pytest.raises(GraphConflictError):
        tree_graph.apply_correction(
            UpdatePointCommand(
                course_id=COURSE,
                knowledge_point_id=bst.knowledge_point_id,
                changes=PointPatch(status=KnowledgePointStatus.DISABLED),
            ),
            actor=actor,
        )


def test_disabled_point_cannot_be_updated(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    bst = find(tree_graph, "二叉搜索树")
    tree_graph.disable_knowledge_point(COURSE, bst.knowledge_point_id, actor=actor)
    with pytest.raises(GraphConflictError):
        tree_graph.apply_correction(
            UpdatePointCommand(
                course_id=COURSE,
                knowledge_point_id=bst.knowledge_point_id,
                changes=PointPatch(description="更新"),
            ),
            actor=actor,
        )


def test_merge_rewires_relations_and_marks_absorbed(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    binary_tree = find(tree_graph, "二叉树")
    bst = find(tree_graph, "二叉搜索树")
    avl = find(tree_graph, "平衡二叉树")
    before_relations = tree_graph.store.relation_count(COURSE)

    revision = tree_graph.apply_correction(
        MergePointsCommand(
            course_id=COURSE,
            canonical_point_id=binary_tree.knowledge_point_id,
            merged_point_ids=(bst.knowledge_point_id,),
            reason="同义知识点合并",
        ),
        actor=actor,
    )

    merged = tree_graph.get_knowledge_point(bst.knowledge_point_id)
    assert merged.status is KnowledgePointStatus.MERGED
    assert merged.merged_into == binary_tree.knowledge_point_id
    canonical = tree_graph.get_knowledge_point(binary_tree.knowledge_point_id)
    assert "二叉搜索树" in canonical.aliases
    assert find(tree_graph, "二叉搜索树").knowledge_point_id == binary_tree.knowledge_point_id

    relations = tree_graph.store.list_relations(COURSE)
    assert len(relations) == before_relations - 1
    assert all(
        relation.source_knowledge_point_id != bst.knowledge_point_id
        and relation.target_knowledge_point_id != bst.knowledge_point_id
        for relation in relations
    )
    parent_child = [
        relation
        for relation in relations
        if relation.target_knowledge_point_id == avl.knowledge_point_id
    ]
    assert len(parent_child) == 1
    assert parent_child[0].source_knowledge_point_id == binary_tree.knowledge_point_id
    assert revision.affected_knowledge_point_ids == (
        binary_tree.knowledge_point_id,
        bst.knowledge_point_id,
    )
    assert revision.before and "knowledgePoints" in revision.before


def test_merge_requires_active_sources(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    bst = find(tree_graph, "二叉搜索树")
    avl = find(tree_graph, "平衡二叉树")
    tree_graph.disable_knowledge_point(COURSE, avl.knowledge_point_id, actor=actor)
    with pytest.raises(GraphConflictError):
        tree_graph.apply_correction(
            MergePointsCommand(
                course_id=COURSE,
                canonical_point_id=bst.knowledge_point_id,
                merged_point_ids=(avl.knowledge_point_id,),
            ),
            actor=actor,
        )


def test_split_moves_selected_relations(
    service: KnowledgeGraphService, actor
) -> None:
    service.build_graph(
        [
            make_chunk(
                "遍历包括前序遍历和后序遍历。前序遍历与后序遍历是并列关系。",
                chunk_id="chunk-traverse",
                chapter_id="ch-tree",
                section_path=("第3章 树",),
            )
        ]
    )
    origin = find(service, "遍历")
    relations = service.store.list_relations(COURSE)
    contains = next(
        relation
        for relation in relations
        if relation.relation_type is RelationType.CONTAINS
        and relation.source_knowledge_point_id == origin.knowledge_point_id
    )
    revision = service.apply_correction(
        SplitPointCommand(
            course_id=COURSE,
            knowledge_point_id=origin.knowledge_point_id,
            parts=(
                SplitPointPart(
                    name="树的遍历",
                    description="按次序访问树结点的过程",
                    relation_ids=(contains.relation_id,),
                ),
            ),
            reason="拆出上位概念",
        ),
        actor=actor,
    )
    new_point = find(service, "树的遍历")
    assert new_point.knowledge_point_id != origin.knowledge_point_id
    assert new_point.status is KnowledgePointStatus.PENDING_CONFIRMATION
    moved = service.store.get_relation(contains.relation_id)
    assert moved is None
    refreshed = [
        relation
        for relation in service.store.list_relations(COURSE)
        if relation.source_knowledge_point_id == new_point.knowledge_point_id
    ]
    assert len(refreshed) == 1
    assert refreshed[0].target_knowledge_point_id != origin.knowledge_point_id
    assert revision.affected_relation_ids == (contains.relation_id,)
    assert revision.after and "newKnowledgePoints" in revision.after


def test_split_rejects_name_collision(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    origin = find(tree_graph, "二叉树")
    with pytest.raises(GraphConflictError):
        tree_graph.apply_correction(
            SplitPointCommand(
                course_id=COURSE,
                knowledge_point_id=origin.knowledge_point_id,
                parts=(SplitPointPart(name="二叉搜索树"),),
            ),
            actor=actor,
        )


def test_disable_cascades_relations_to_rejected(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    bst = find(tree_graph, "二叉搜索树")
    revision = tree_graph.disable_knowledge_point(
        COURSE, bst.knowledge_point_id, actor=actor
    )
    disabled = tree_graph.get_knowledge_point(bst.knowledge_point_id)
    assert disabled.status is KnowledgePointStatus.DISABLED
    assert revision.affected_relation_ids
    for relation_id in revision.affected_relation_ids:
        relation = tree_graph.store.get_relation(relation_id)
        assert relation is not None
        assert relation.status is RelationStatus.REJECTED
    assert tree_graph.list_relations(COURSE) == ()


def test_upsert_relation_folds_direction(
    service: KnowledgeGraphService, actor
) -> None:
    service.build_graph(
        [
            make_chunk(
                "二叉树是一种每个结点最多有两个子结点的树。\n"
                "树是一种由结点和边构成的层次结构。\n"
                "队列是一种先进先出的线性表。",
                section_path=(),
                chunk_id="chunk-two",
            )
        ]
    )
    binary_tree = find(service, "二叉树")
    tree = find(service, "树")
    service.add_relation(
        COURSE,
        binary_tree.knowledge_point_id,
        tree.knowledge_point_id,
        RelationType.SUCCESSOR,
        actor=actor,
        reason="教师补充后继关系",
    )
    relations = service.list_relations(COURSE, include_pending=True)
    folded = [
        relation
        for relation in relations
        if relation.source_knowledge_point_id == tree.knowledge_point_id
        and relation.target_knowledge_point_id == binary_tree.knowledge_point_id
    ]
    assert folded
    assert folded[0].relation_type is RelationType.PREREQUISITE


def test_upsert_confirmed_relation_needs_source(
    service: KnowledgeGraphService, actor
) -> None:
    service.build_graph(
        [
            make_chunk(
                "二叉树是一种每个结点最多有两个子结点的树。\n"
                "树是一种由结点和边构成的层次结构。\n"
                "队列是一种先进先出的线性表。",
                section_path=(),
                chunk_id="chunk-two",
            )
        ]
    )
    binary_tree = find(service, "二叉树")
    tree = find(service, "树")
    with pytest.raises(GraphConflictError):
        service.add_relation(
            COURSE,
            tree.knowledge_point_id,
            binary_tree.knowledge_point_id,
            RelationType.RELATED,
            status=RelationStatus.CONFIRMED,
            actor=actor,
        )


def test_relation_reject_hides_it_from_default_queries(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    relation = tree_graph.store.list_relations(COURSE)[0]
    tree_graph.set_relation_status(
        COURSE, relation.relation_id, RelationStatus.REJECTED, actor=actor
    )
    assert tree_graph.list_relations(COURSE) == ()
    confirmed_projection = tree_graph.list_relations(COURSE, include_pending=True)
    assert all(item.status is not RelationStatus.CONFIRMED for item in confirmed_projection)


def test_idempotency_key_returns_same_revision(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    bst = find(tree_graph, "二叉搜索树")
    command = DisablePointCommand(
        course_id=COURSE, knowledge_point_id=bst.knowledge_point_id
    )
    first = tree_graph.apply_correction(command, actor=actor, idempotency_key="corr-1")
    second = tree_graph.apply_correction(command, actor=actor, idempotency_key="corr-1")
    assert first.revision_id == second.revision_id
    assert len(tree_graph.list_revisions(COURSE)) == 1
    assert tree_graph.store.current_version(COURSE) == "v2"


def test_revision_history_records_versions_in_order(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    bst = find(tree_graph, "二叉搜索树")
    tree_graph.apply_correction(
        UpdatePointCommand(
            course_id=COURSE,
            knowledge_point_id=bst.knowledge_point_id,
            changes=PointPatch(description="新的定义"),
        ),
        actor=actor,
    )
    tree_graph.apply_correction(
        SetRelationStatusCommand(
            course_id=COURSE,
            relation_id=tree_graph.store.list_relations(COURSE)[0].relation_id,
            status=RelationStatus.REJECTED,
        ),
        actor=actor,
    )
    revisions = tree_graph.list_revisions(COURSE)
    assert [revision.graph_version_after for revision in revisions] == ["v2", "v3"]
    assert all(
        revision.graph_version_before != revision.graph_version_after
        for revision in revisions
    )


def test_unknown_ids_raise_without_consuming_version(
    service: KnowledgeGraphService, actor
) -> None:
    with pytest.raises(GraphNotFoundError):
        service.apply_correction(
            UpdatePointCommand(
                course_id=COURSE,
                knowledge_point_id="kp_missing",
                changes=PointPatch(description="x"),
            ),
            actor=actor,
        )
    with pytest.raises(GraphNotFoundError):
        service.apply_correction(
            SetRelationStatusCommand(
                course_id=COURSE,
                relation_id="rel_missing",
                status=RelationStatus.REJECTED,
            ),
            actor=actor,
        )
    assert service.store.current_version(COURSE) == "v0"
    assert service.list_revisions(COURSE) == ()


def test_disabled_point_is_not_resurrected_by_rebuild(
    service: KnowledgeGraphService, actor
) -> None:
    chunk = make_chunk("递归是一种通过函数调用自身来解决问题的方法。", chunk_id="chunk-rec")
    service.build_graph([chunk])
    point = find(service, "递归")
    service.disable_knowledge_point(COURSE, point.knowledge_point_id, actor=actor)

    result = service.build_graph([chunk])
    assert any("kept DISABLED" in warning for warning in result.warnings)
    refreshed = service.get_knowledge_point(point.knowledge_point_id)
    assert refreshed.status is KnowledgePointStatus.DISABLED
    assert refreshed.name == "递归"


def test_merged_point_is_not_resurrected_by_rebuild(
    tree_graph: KnowledgeGraphService, actor
) -> None:
    binary_tree = find(tree_graph, "二叉树")
    bst = find(tree_graph, "二叉搜索树")
    tree_graph.apply_correction(
        MergePointsCommand(
            course_id=COURSE,
            canonical_point_id=binary_tree.knowledge_point_id,
            merged_point_ids=(bst.knowledge_point_id,),
        ),
        actor=actor,
    )
    chunk = make_chunk(
        "二叉树是一种每个结点最多有两个子结点的树。\n"
        "二叉搜索树是二叉树的一种。\n"
        "平衡二叉树是二叉搜索树的一种。",
        chunk_id="chunk-tree",
        chapter_id="ch-tree",
        section_path=("第3章 树",),
    )
    tree_graph.build_graph([chunk])

    merged = tree_graph.get_knowledge_point(bst.knowledge_point_id)
    assert merged.status is KnowledgePointStatus.MERGED
    assert merged.merged_into == binary_tree.knowledge_point_id
    assert find(tree_graph, "二叉搜索树").knowledge_point_id == binary_tree.knowledge_point_id
    assert find(tree_graph, "二叉树").knowledge_point_id == binary_tree.knowledge_point_id
