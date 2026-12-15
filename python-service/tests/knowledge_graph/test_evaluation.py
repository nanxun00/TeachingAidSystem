"""标注评测集上的实测指标。

两组数据：

- 开发集 `mock_chunks.json` + `gold_labels.json`：抽取器与该语料同源开发，
  指标偏乐观，只能作为回归基线，不能外推为真实课程上的质量。
- 留出集 `holdout_chunks.json` + `holdout_gold.json`：抽取器冻结后另写，
  句式与开发集不同，用于暴露真实的召回损失。

本文件记录实测数字并做回归下限断言，不为了让数字好看而放宽断言。
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.relations.semantics import canonical_edge
from app.modules.knowledge_graph.schemas import RelationType
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from tests.knowledge_graph.conftest import (
    FIXTURE_ROOT,
    assemble_chunks,
    make_chunk,
)

_SYMMETRIC = {RelationType.RELATED, RelationType.PARALLEL}


@dataclass(frozen=True, slots=True)
class Metrics:
    concept_precision: float
    concept_recall: float
    relation_precision: float
    relation_recall: float
    relation_f1: float
    alias_recall: float
    mentions_total: int
    mention_coverage: float
    source_completeness: float
    missing_concepts: tuple[str, ...]
    extra_concepts: tuple[str, ...]
    missing_relations: tuple[str, ...]
    extra_relations: tuple[str, ...]

    def as_dict(self) -> dict:
        return {
            "conceptPrecision": round(self.concept_precision, 4),
            "conceptRecall": round(self.concept_recall, 4),
            "relationPrecision": round(self.relation_precision, 4),
            "relationRecall": round(self.relation_recall, 4),
            "relationF1": round(self.relation_f1, 4),
            "aliasRecall": round(self.alias_recall, 4),
            "mentionsTotal": self.mentions_total,
            "mentionCoverage": round(self.mention_coverage, 4),
            "sourceCompleteness": round(self.source_completeness, 4),
            "missingConcepts": list(self.missing_concepts),
            "extraConcepts": list(self.extra_concepts),
            "missingRelations": list(self.missing_relations),
            "extraRelations": list(self.extra_relations),
        }


def _relation_key(source: str, relation_type: str, target: str) -> tuple[str, str, str]:
    parsed = RelationType(relation_type)
    folded, left, right = canonical_edge(
        parsed, norm.name_key(source), norm.name_key(target)
    )
    if folded in _SYMMETRIC and left > right:
        left, right = right, left
    return (left, folded.value, right)


def load_pair(chunks_file: str, gold_file: str) -> tuple[dict, dict]:
    corpus = json.loads((FIXTURE_ROOT / chunks_file).read_text(encoding="utf-8"))
    gold = json.loads((FIXTURE_ROOT / gold_file).read_text(encoding="utf-8"))
    return corpus, gold


def measure(chunks_file: str, gold_file: str) -> Metrics:
    corpus = json.loads((FIXTURE_ROOT / chunks_file).read_text(encoding="utf-8"))
    gold = json.loads((FIXTURE_ROOT / gold_file).read_text(encoding="utf-8"))
    chunks = assemble_chunks(corpus)
    service = KnowledgeGraphService(settings=KnowledgeGraphSettings())
    extraction = service.extract_candidates(chunks)

    gold_keys: dict[str, str] = {}
    for concept in gold["concepts"]:
        gold_keys[norm.name_key(concept["name"])] = concept["name"]
        for alias in concept.get("aliases", []):
            gold_keys[norm.name_key(alias)] = concept["name"]

    extracted_keys: dict[str, str] = {}
    for point in extraction.points:
        for name in (point.name, *point.aliases):
            key = norm.name_key(name)
            if key and key not in extracted_keys:
                extracted_keys[key] = point.name

    matched = set(extracted_keys) & set(gold_keys)
    # 概念级召回：一个概念的任一写法被抽到就算命中；别名覆盖率单独统计。
    recalled_concepts = {
        gold_keys[key] for key in matched
    }
    concept_recall = (
        len(recalled_concepts) / len(gold["concepts"]) if gold["concepts"] else 0.0
    )
    concept_precision = len(matched) / len(extracted_keys) if extracted_keys else 0.0
    gold_aliases = {
        norm.name_key(alias)
        for concept in gold["concepts"]
        for alias in concept.get("aliases", [])
    }
    alias_recall = (
        len(gold_aliases & set(extracted_keys)) / len(gold_aliases)
        if gold_aliases
        else 1.0
    )

    extracted_relations = {
        _relation_key(item.source_name, item.relation_type.value, item.target_name)
        for item in extraction.relations
    }
    gold_relations = {
        _relation_key(item["source"], item["type"], item["target"])
        for item in gold["relations"]
    }
    true_positive = extracted_relations & gold_relations
    relation_precision = (
        len(true_positive) / len(extracted_relations) if extracted_relations else 0.0
    )
    relation_recall = (
        len(true_positive) / len(gold_relations) if gold_relations else 0.0
    )
    relation_f1 = (
        2 * relation_precision * relation_recall / (relation_precision + relation_recall)
        if relation_precision + relation_recall
        else 0.0
    )

    mentions_total = 0
    covered_mentions = 0
    for concept in gold["concepts"]:
        surfaces = [concept["name"], *concept.get("aliases", [])]
        count = sum(
            chunk.content.count(surface) for chunk in chunks for surface in surfaces
        )
        mentions_total += count
        if norm.name_key(concept["name"]) in matched or any(
            norm.name_key(alias) in matched for alias in concept.get("aliases", [])
        ):
            covered_mentions += count

    sourced_points = sum(1 for point in extraction.points if point.source_references)
    sourced_relations = sum(
        1 for relation in extraction.relations if relation.source_references
    )
    source_completeness = (
        (sourced_points + sourced_relations)
        / (len(extraction.points) + len(extraction.relations))
        if extraction.points or extraction.relations
        else 1.0
    )

    missing_concepts = tuple(
        sorted(
            concept["name"]
            for concept in gold["concepts"]
            if norm.name_key(concept["name"]) not in matched
            and not any(
                norm.name_key(alias) in matched
                for alias in concept.get("aliases", [])
            )
        )
    )
    extra_concepts = tuple(
        sorted({extracted_keys[key] for key in set(extracted_keys) - matched})
    )
    missing_relations = tuple(
        sorted(
            f"{gold_keys[left]} -{kind}-> {gold_keys[right]}"
            for left, kind, right in gold_relations - extracted_relations
            if left in gold_keys and right in gold_keys
        )
    )
    extra_relations = tuple(
        sorted(
            f"{extracted_keys.get(left, left)} -{kind}-> "
            f"{extracted_keys.get(right, right)}"
            for left, kind, right in extracted_relations - gold_relations
        )
    )

    return Metrics(
        concept_precision=concept_precision,
        concept_recall=concept_recall,
        relation_precision=relation_precision,
        relation_recall=relation_recall,
        relation_f1=relation_f1,
        alias_recall=alias_recall,
        mentions_total=mentions_total,
        mention_coverage=(
            covered_mentions / mentions_total if mentions_total else 0.0
        ),
        source_completeness=source_completeness,
        missing_concepts=missing_concepts,
        extra_concepts=extra_concepts,
        missing_relations=missing_relations,
        extra_relations=extra_relations,
    )


DEV_METRICS = measure("mock_chunks.json", "gold_labels.json")
HOLDOUT_METRICS = measure("holdout_chunks.json", "holdout_gold.json")


def test_report_dev_metrics() -> None:
    """开发集指标：与语料同源开发，偏乐观，仅作回归下限。"""
    report = DEV_METRICS.as_dict()
    print("dev-metrics:", json.dumps(report, ensure_ascii=False))
    assert DEV_METRICS.source_completeness == 1.0
    assert DEV_METRICS.concept_precision >= 0.95
    assert DEV_METRICS.concept_recall >= 0.90
    assert DEV_METRICS.relation_f1 >= 0.90
    assert DEV_METRICS.mentions_total >= 100


def test_report_holdout_metrics() -> None:
    """留出集指标：抽取器冻结后另写的语料，反映句式覆盖不足带来的召回损失。"""
    report = HOLDOUT_METRICS.as_dict()
    print("holdout-metrics:", json.dumps(report, ensure_ascii=False))
    assert HOLDOUT_METRICS.source_completeness == 1.0
    # 下限取首次实测（P=0.7222/R=0.7222/F1=0.7222）附近，只作回归护栏；
    # 不因为指标不理想而下调标准，也不在此集合上继续调参。
    assert HOLDOUT_METRICS.concept_precision >= 0.75
    assert HOLDOUT_METRICS.concept_recall >= 0.85
    assert HOLDOUT_METRICS.relation_precision >= 0.70
    assert HOLDOUT_METRICS.relation_f1 >= 0.65


def test_key_queries_are_correct(store, auto_confirm_settings, fixed_clock) -> None:
    """固定图谱样例上的关键查询正确率。"""
    corpus = json.loads(
        (FIXTURE_ROOT / "mock_chunks.json").read_text(encoding="utf-8")
    )
    service = KnowledgeGraphService(
        store=store, settings=auto_confirm_settings, clock=fixed_clock
    )
    service.build_graph(assemble_chunks(corpus))

    def find(name: str):
        matches = service.store.find_points("course-ds-demo", norm.name_key(name))
        assert matches, name
        return matches[0]

    checks: list[bool] = []
    # 1. 先修路径：栈是深度优先遍历的先修。
    report = service.prerequisites(find("深度优先遍历").knowledge_point_id, max_depth=2)
    checks.append("栈" in {node.name for node in report.nodes})
    # 2. 后继路径：递归的后继包含遍历。
    report = service.successors(find("递归").knowledge_point_id, max_depth=2)
    checks.append("遍历" in {node.name for node in report.nodes})
    # 3. 子图扩展：遍历一跳内有前序遍历。
    subgraph = service.query_subgraph(
        "course-ds-demo", [find("遍历").knowledge_point_id], depth=1
    )
    checks.append("前序遍历" in {node.name for node in subgraph.nodes})
    # 4. 关系类型与方向：二叉树 CONTAINS 二叉搜索树。
    relations = service.store.list_relations("course-ds-demo")
    checks.append(
        any(
            relation.relation_type is RelationType.CONTAINS
            and relation.source_knowledge_point_id
            == find("二叉树").knowledge_point_id
            and relation.target_knowledge_point_id
            == find("二叉搜索树").knowledge_point_id
            for relation in relations
        )
    )
    # 5. 导出节点数等于课程内已确认知识点数。
    view = service.export_graph("course-ds-demo", include_pending=False)
    checks.append(len(view.nodes) == service.store.point_count("course-ds-demo"))
    # 6. 跨课程不串数据。
    checks.append(service.export_graph("course-other", include_pending=True).nodes == ())

    print("key-query-correctness:", f"{sum(checks)}/{len(checks)}")
    assert all(checks)


def test_holdout_course_is_isolated(store, settings, fixed_clock) -> None:
    """留出集语料属于另一门课，构建后不应影响开发课程。"""
    service = KnowledgeGraphService(store=store, settings=settings, clock=fixed_clock)
    holdout = json.loads(
        (FIXTURE_ROOT / "holdout_chunks.json").read_text(encoding="utf-8")
    )
    service.build_graph(assemble_chunks(holdout))
    assert service.store.point_count("course-net-demo") > 0
    assert service.store.point_count("course-ds-demo") == 0
    assert make_chunk("").course_id == "course-ds-demo"
