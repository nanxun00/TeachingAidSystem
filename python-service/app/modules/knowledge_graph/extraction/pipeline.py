"""把单块候选合并为课程级候选集。

规则抽取逐块进行，本模块负责跨块去重、来源合并和置信度校正，并保证每条关系
的端点都能在候选集中找到，避免生成悬空边。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.contracts.resources import DocumentChunk
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.extraction import points as point_extraction
from app.modules.knowledge_graph.extraction import relations as relation_extraction
from app.modules.knowledge_graph.schemas import (
    ExtractionProvenance,
    ExtractionResult,
    PointCandidate,
    RelationCandidate,
    RelationType,
    SourceReference,
)

RULES_EXTRACTOR: str = "rule-based"
RULES_EXTRACTOR_VERSION: str = "1.0.0"

_MAX_CONFIDENCE = 0.95


@dataclass(slots=True)
class _PointAccumulator:
    name: str
    confidence: float
    aliases: list[str] = field(default_factory=list)
    descriptions: list[str] = field(default_factory=list)
    sources: list[SourceReference] = field(default_factory=list)
    chapter_id: str | None = None
    section_path: tuple[str, ...] = ()
    provenance: ExtractionProvenance | None = None
    chunk_ids: set[str] = field(default_factory=set)

    def absorb(self, candidate: PointCandidate) -> None:
        self.confidence = max(self.confidence, candidate.confidence)
        for alias in candidate.aliases:
            if alias not in self.aliases and norm.name_key(alias) != norm.name_key(self.name):
                self.aliases.append(alias)
        if candidate.description:
            self.descriptions.append(candidate.description)
        for reference in candidate.source_references:
            self._add_source(reference)
        if self.chapter_id is None and candidate.chapter_id:
            self.chapter_id = candidate.chapter_id
        if len(candidate.section_path) > len(self.section_path):
            self.section_path = candidate.section_path
        if self.provenance is None and candidate.extraction:
            self.provenance = candidate.extraction

    def _add_source(self, reference: SourceReference) -> None:
        key = (reference.chunk_id, str(reference.resource_version))
        if all((item.chunk_id, str(item.resource_version)) != key for item in self.sources):
            self.sources.append(reference)
        self.chunk_ids.add(reference.chunk_id)

    @property
    def description(self) -> str | None:
        if not self.descriptions:
            return None
        return max(self.descriptions, key=len)

    def to_candidate(self, *, course_id: str) -> PointCandidate:
        chunks_seen = max(1, len(self.chunk_ids))
        bonus = min(0.06, 0.02 * (chunks_seen - 1))
        confidence = min(_MAX_CONFIDENCE, round(self.confidence + bonus, 3))
        return PointCandidate(
            course_id=course_id,
            name=self.name,
            aliases=tuple(self.aliases),
            description=self.description,
            chapter_id=self.chapter_id,
            section_path=self.section_path,
            confidence=confidence,
            source_references=tuple(self.sources),
            extraction=self.provenance
            or ExtractionProvenance(
                extractor=RULES_EXTRACTOR, extractor_version=RULES_EXTRACTOR_VERSION
            ),
        )


@dataclass(slots=True)
class _RelationAccumulator:
    source_name: str
    target_name: str
    relation_type: RelationType
    confidence: float
    evidence_text: str | None = None
    sources: list[SourceReference] = field(default_factory=list)
    provenance: ExtractionProvenance | None = None

    def absorb(self, candidate: RelationCandidate) -> None:
        if candidate.confidence > self.confidence:
            self.confidence = candidate.confidence
            self.evidence_text = candidate.evidence_text or self.evidence_text
        for reference in candidate.source_references:
            key = (reference.chunk_id, str(reference.resource_version))
            if all((item.chunk_id, str(item.resource_version)) != key for item in self.sources):
                self.sources.append(reference)
        if self.provenance is None and candidate.extraction:
            self.provenance = candidate.extraction

    def to_candidate(self) -> RelationCandidate:
        return RelationCandidate(
            source_name=self.source_name,
            target_name=self.target_name,
            relation_type=self.relation_type,
            confidence=min(_MAX_CONFIDENCE, round(self.confidence, 3)),
            evidence_text=self.evidence_text,
            source_references=tuple(self.sources),
            extraction=self.provenance
            or ExtractionProvenance(
                extractor=RULES_EXTRACTOR, extractor_version=RULES_EXTRACTOR_VERSION
            ),
        )


def _single_course(chunks: Sequence[DocumentChunk]) -> str:
    if not chunks:
        raise GraphValidationError("at least one document chunk is required")
    course_ids = {chunk.course_id for chunk in chunks}
    if len(course_ids) != 1:
        raise GraphValidationError("document chunks must belong to a single course")
    return next(iter(course_ids))


def _relation_key(candidate: RelationCandidate) -> tuple[str, RelationType, str]:
    return (
        norm.name_key(candidate.source_name),
        candidate.relation_type,
        norm.name_key(candidate.target_name),
    )


def merge_extractions(*results: ExtractionResult) -> ExtractionResult:
    """合并多路抽取结果（例如规则 + 模型）并保留来源。"""
    usable = [result for result in results if result.points or result.relations]
    if not usable:
        raise GraphValidationError("no extraction result to merge")
    course_ids = {result.course_id for result in usable}
    if len(course_ids) != 1:
        raise GraphValidationError("extraction results must belong to a single course")
    resolved_course_id = next(iter(course_ids))

    points: dict[str, _PointAccumulator] = {}
    relations: dict[tuple[str, RelationType, str], _RelationAccumulator] = {}
    warnings: list[str] = []
    chunks_processed = 0
    extractor_names: list[str] = []
    extractor_versions: list[str] = []

    for result in usable:
        chunks_processed = max(chunks_processed, result.chunks_processed)
        warnings.extend(result.warnings)
        extractor_names.append(result.extractor)
        extractor_versions.append(result.extractor_version)
        for candidate in result.points:
            key = norm.name_key(candidate.name)
            accumulator = points.get(key)
            if accumulator is None:
                points[key] = _PointAccumulator(
                    name=candidate.name,
                    confidence=candidate.confidence,
                    provenance=candidate.extraction,
                )
                accumulator = points[key]
            accumulator.absorb(candidate)
        for relation in result.relations:
            key = _relation_key(relation)
            accumulator = relations.get(key)
            if accumulator is None:
                relations[key] = _RelationAccumulator(
                    source_name=relation.source_name,
                    target_name=relation.target_name,
                    relation_type=relation.relation_type,
                    confidence=relation.confidence,
                    evidence_text=relation.evidence_text,
                    provenance=relation.extraction,
                )
                accumulator = relations[key]
            accumulator.absorb(relation)

    return ExtractionResult(
        course_id=resolved_course_id,
        chunks_processed=chunks_processed,
        points=tuple(
            sorted(
                (item.to_candidate(course_id=resolved_course_id) for item in points.values()),
                key=lambda candidate: (-candidate.confidence, candidate.name),
            )
        ),
        relations=tuple(
            sorted(
                (item.to_candidate() for item in relations.values()),
                key=lambda candidate: (
                    -candidate.confidence,
                    candidate.source_name,
                    candidate.target_name,
                ),
            )
        ),
        warnings=tuple(dict.fromkeys(warnings)),
        extractor="+".join(dict.fromkeys(extractor_names)),
        extractor_version="+".join(dict.fromkeys(extractor_versions)),
    )


class RuleBasedExtractor:
    """确定性规则抽取器：同一输入重复运行得到相同的候选与置信度。"""

    name: str = RULES_EXTRACTOR
    version: str = RULES_EXTRACTOR_VERSION

    def extract(self, chunks: Sequence[DocumentChunk]) -> ExtractionResult:
        course_id = _single_course(chunks)
        points: dict[str, _PointAccumulator] = {}
        relations: dict[tuple[str, RelationType, str], _RelationAccumulator] = {}
        warnings: list[str] = []
        provenance = ExtractionProvenance(extractor=self.name, extractor_version=self.version)

        for chunk in chunks:
            chunk_points, point_warnings = point_extraction.extract_point_candidates(
                chunk, extractor=self.name, extractor_version=self.version
            )
            chunk_relations, relation_warnings = relation_extraction.extract_relation_candidates(
                chunk, extractor=self.name, extractor_version=self.version
            )
            warnings.extend(point_warnings)
            warnings.extend(relation_warnings)

            for candidate in chunk_points:
                key = norm.name_key(candidate.name)
                accumulator = points.get(key)
                if accumulator is None:
                    points[key] = _PointAccumulator(
                        name=candidate.name,
                        confidence=candidate.confidence,
                        provenance=provenance,
                    )
                    accumulator = points[key]
                accumulator.absorb(candidate)

            for candidate in chunk_relations:
                key = _relation_key(candidate)
                accumulator = relations.get(key)
                if accumulator is None:
                    relations[key] = _RelationAccumulator(
                        source_name=candidate.source_name,
                        target_name=candidate.target_name,
                        relation_type=candidate.relation_type,
                        confidence=candidate.confidence,
                        evidence_text=candidate.evidence_text,
                        provenance=provenance,
                    )
                    accumulator = relations[key]
                accumulator.absorb(candidate)

        # 关系端点必须有自己的知识点候选，否则该边没有可解析的终点。
        for accumulator in relations.values():
            for raw_name in (accumulator.source_name, accumulator.target_name):
                key = norm.name_key(raw_name)
                if key in points or not norm.is_valid_term(raw_name):
                    continue
                source_references = tuple(accumulator.sources)
                implicit_confidence = min(
                    0.9, round(accumulator.confidence * 0.85, 3)
                )
                points[key] = _PointAccumulator(
                    name=raw_name,
                    confidence=implicit_confidence,
                    provenance=provenance,
                )
                for reference in source_references:
                    points[key]._add_source(reference)

        return ExtractionResult(
            course_id=course_id,
            chunks_processed=len(chunks),
            points=tuple(
                sorted(
                    (item.to_candidate(course_id=course_id) for item in points.values()),
                    key=lambda candidate: (-candidate.confidence, candidate.name),
                )
            ),
            relations=tuple(
                sorted(
                    (item.to_candidate() for item in relations.values()),
                    key=lambda candidate: (
                        -candidate.confidence,
                        candidate.source_name,
                        candidate.target_name,
                    ),
                )
            ),
            warnings=tuple(dict.fromkeys(warnings)),
            extractor=self.name,
            extractor_version=self.version,
        )
