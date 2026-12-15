"""实体对齐：合并候选、理由、跨课程阻断与确定性。"""

from __future__ import annotations

from app.modules.knowledge_graph.alignment.resolver import (
    CandidateAligner,
    candidate_id,
    merge_candidates,
)
from app.modules.knowledge_graph.alignment.similarity import score_pair
from app.modules.knowledge_graph.entities import ids
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import (
    AlignmentReason,
    ExtractionProvenance,
    PointCandidate,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from tests.knowledge_graph.conftest import make_source


def make_candidate(
    name: str,
    *,
    aliases: tuple[str, ...] = (),
    description: str | None = None,
    course_id: str = "course-ds-demo",
    confidence: float = 0.8,
    chunk_id: str = "chunk-test-1",
    section_path: tuple[str, ...] = ("第3章 树",),
) -> PointCandidate:
    return PointCandidate(
        course_id=course_id,
        name=name,
        aliases=aliases,
        description=description,
        section_path=section_path,
        confidence=confidence,
        source_references=(make_source(chunk_id),),
        extraction=ExtractionProvenance(extractor="test", extractor_version="1.0.0"),
    )


def test_candidate_id_matches_deterministic_rule() -> None:
    candidate = make_candidate("二叉搜索树")
    assert candidate_id(candidate) == ids.knowledge_point_id(
        "course-ds-demo", norm.name_key("二叉搜索树")
    )
    assert candidate_id(candidate) == candidate_id(make_candidate("二叉搜索树"))


def test_same_name_candidates_collapse_before_scoring() -> None:
    aligner = CandidateAligner()
    clusters = aligner.cluster(
        [
            make_candidate("递归", chunk_id="c1"),
            make_candidate("递归", chunk_id="c2", description="函数调用自身"),
        ]
    )
    assert len(clusters) == 1
    cluster = clusters[0]
    assert cluster.canonical.description == "函数调用自身"
    assert len(cluster.canonical.source_references) == 2


def test_alias_match_merges_with_reason() -> None:
    aligner = CandidateAligner()
    report = aligner.align(
        [
            make_candidate("二叉搜索树", aliases=("BST",)),
            make_candidate("BST", chunk_id="c2", confidence=0.6),
        ]
    )
    assert len(report.merges) == 1
    merge = report.merges[0]
    assert merge.canonical_name == "二叉搜索树"
    assert merge.merged_names == ("BST",)
    assert AlignmentReason.ALIAS_MATCH in merge.reasons
    assert merge.similarity >= 0.9


def test_absorbed_name_becomes_alias() -> None:
    aligner = CandidateAligner()
    clusters = aligner.cluster(
        [
            make_candidate("二叉搜索树", aliases=("BST",)),
            make_candidate("BST", chunk_id="c2"),
        ]
    )
    assert len(clusters) == 1
    canonical = clusters[0].canonical
    assert "BST" in canonical.aliases


def test_containment_and_description_can_reach_threshold() -> None:
    left = make_candidate(
        "平衡二叉树", description="左右子树高度差不超过1的二叉搜索树"
    )
    right = make_candidate(
        "平衡二叉树结构",
        chunk_id="c2",
        description="左右子树高度差不超过1的二叉搜索树",
    )
    score = score_pair(left, right)
    assert score.similarity >= 0.82
    assert AlignmentReason.NAME_SIMILARITY in score.reasons
    assert AlignmentReason.DESCRIPTION_SIMILARITY in score.reasons
    assert AlignmentReason.SAME_SECTION in score.reasons

    report = CandidateAligner().align([left, right])
    assert len(report.merges) == 1


def test_similar_names_below_threshold_are_reported_for_review() -> None:
    settings = KnowledgeGraphSettings()
    report = CandidateAligner(settings).align(
        [
            make_candidate("二叉树"),
            make_candidate("二叉树的遍历", chunk_id="c2", section_path=("第3章 树",)),
        ]
    )
    assert report.merges == ()
    assert len(report.blocked) == 1
    blocked = report.blocked[0]
    assert blocked.reason == "BELOW_THRESHOLD"
    assert settings.alignment_candidate_floor <= blocked.similarity < settings.alignment_merge_threshold


def test_cross_course_same_name_is_blocked_not_merged() -> None:
    report = CandidateAligner().align(
        [
            make_candidate("栈"),
            make_candidate("栈", chunk_id="c2", course_id="course-other"),
        ]
    )
    assert report.merges == ()
    reasons = {item.reason for item in report.blocked}
    assert "CROSS_COURSE" in reasons
    assert score_pair(
        make_candidate("栈"), make_candidate("栈", course_id="course-other")
    ).cross_course


def test_lower_threshold_merges_more() -> None:
    candidates = [
        make_candidate("二叉树"),
        make_candidate("二叉树的遍历", chunk_id="c2"),
    ]
    assert CandidateAligner().align(candidates).merges == ()
    relaxed = KnowledgeGraphSettings(alignment_merge_threshold=0.6)
    assert len(CandidateAligner(relaxed).align(candidates).merges) == 1


def test_merge_candidates_unions_evidence() -> None:
    canonical = make_candidate("二叉搜索树", aliases=("BST",), description="短")
    member = make_candidate(
        "BST树", aliases=("二叉搜索树",), description="更长的定义文本", chunk_id="c2"
    )
    merged = merge_candidates(canonical, (canonical, member))
    assert merged.description == "更长的定义文本"
    assert set(merged.aliases) >= {"BST", "BST树"}
    assert len(merged.source_references) == 2


def test_alignment_is_deterministic() -> None:
    candidates = [
        make_candidate("二叉搜索树", aliases=("BST",)),
        make_candidate("BST", chunk_id="c2"),
        make_candidate("平衡二叉树", chunk_id="c3"),
    ]
    first = CandidateAligner().align(candidates)
    second = CandidateAligner().align(list(reversed(candidates)))
    assert first.model_dump() == second.model_dump()
