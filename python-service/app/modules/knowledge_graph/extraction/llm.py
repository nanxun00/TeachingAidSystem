"""可选的模型抽取适配器。

模型只提供“候选”，不提供来源和状态：来源块由调用方按当前文档块注入，状态由
构建工作流按阈值和策略决定。因此模型即使返回了 `status` 或 `sourceChunkIds`，
也不会被采纳。
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any, Final, Protocol, runtime_checkable

from app.contracts.resources import DocumentChunk
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphModelError, GraphValidationError
from app.modules.knowledge_graph.extraction.pipeline import _single_course
from app.modules.knowledge_graph.relations.semantics import parse_relation_type
from app.modules.knowledge_graph.schemas import (
    ExtractionProvenance,
    ExtractionResult,
    PointCandidate,
    RelationCandidate,
    SourceReference,
)

MODEL_EXTRACTOR: Final = "model-assisted"
MODEL_EXTRACTOR_VERSION: Final = "1.0.0"
_MAX_ITEMS_PER_CHUNK: Final = 60
_DEFAULT_POINT_CONFIDENCE: Final = 0.60
_DEFAULT_RELATION_CONFIDENCE: Final = 0.60


@runtime_checkable
class StructuredExtractionModel(Protocol):
    """同步结构化抽取模型的适配接口，由平台模型网关实现或测试替身提供。"""

    model_name: str
    prompt_version: str

    def __call__(self, payload: dict[str, Any]) -> object:
        """返回包含 `points` / `relations` 的对象或 JSON 文本。"""
        ...


def _coerce_confidence(value: object, default: float, warnings: list[str]) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        warnings.append("model confidence missing or invalid; default applied")
        return default
    return max(0.0, min(1.0, round(float(value), 3)))


def _as_mapping(raw: object, warnings: list[str]) -> Mapping[str, Any] | None:
    if isinstance(raw, Mapping):
        return raw
    if isinstance(raw, str):
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError:
            warnings.append("model output is not valid JSON")
            return None
        if isinstance(loaded, Mapping):
            return loaded
    warnings.append("model output is not an object")
    return None


def _iter_items(mapping: Mapping[str, Any], key: str, warnings: list[str]) -> list[Mapping[str, Any]]:
    raw = mapping.get(key, [])
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        warnings.append(f"model field {key} is not a list")
        return []
    items: list[Mapping[str, Any]] = []
    for item in raw[:_MAX_ITEMS_PER_CHUNK]:
        if isinstance(item, Mapping):
            items.append(item)
        else:
            warnings.append(f"model field {key} contains a non-object item")
    return items


class ModelBackedExtractor:
    """把结构化模型输出校验为抽取候选；不写库、不改变任何状态。"""

    name: str = MODEL_EXTRACTOR
    version: str = MODEL_EXTRACTOR_VERSION

    def __init__(self, model: StructuredExtractionModel) -> None:
        self._model = model

    def _provenance(self) -> ExtractionProvenance:
        return ExtractionProvenance(
            extractor=self.name,
            extractor_version=self.version,
            model=getattr(self._model, "model_name", None),
            prompt_version=getattr(self._model, "prompt_version", None),
        )

    def _parse_points(
        self,
        items: Sequence[Mapping[str, Any]],
        course_id: str,
        source: SourceReference,
        chapter_id: str | None,
        section_path: tuple[str, ...],
        warnings: list[str],
    ) -> list[PointCandidate]:
        provenance = self._provenance()
        parsed: list[PointCandidate] = []
        for item in items:
            raw_name = item.get("name")
            if not isinstance(raw_name, str):
                warnings.append("model point without a name was dropped")
                continue
            name, inline_aliases = norm.split_name_and_aliases(raw_name)
            if not norm.is_valid_term(name):
                warnings.append("model point with an invalid name was dropped")
                continue
            aliases = [
                alias
                for alias in (item.get("aliases") or [])
                if isinstance(alias, str) and norm.is_valid_term(alias)
            ]
            aliases.extend(alias for alias in inline_aliases if alias not in aliases)
            description = item.get("description")
            parsed.append(
                PointCandidate(
                    course_id=course_id,
                    name=name,
                    aliases=tuple(dict.fromkeys(aliases)),
                    description=description if isinstance(description, str) else None,
                    chapter_id=chapter_id,
                    section_path=section_path,
                    confidence=_coerce_confidence(
                        item.get("confidence"), _DEFAULT_POINT_CONFIDENCE, warnings
                    ),
                    source_references=(source,),
                    extraction=provenance,
                )
            )
        return parsed

    def _parse_relations(
        self,
        items: Sequence[Mapping[str, Any]],
        source: SourceReference,
        warnings: list[str],
    ) -> list[RelationCandidate]:
        provenance = self._provenance()
        parsed: list[RelationCandidate] = []
        for item in items:
            source_name = item.get("source") or item.get("sourceName")
            target_name = item.get("target") or item.get("targetName")
            raw_type = item.get("relationType") or item.get("type")
            if not isinstance(source_name, str) or not isinstance(target_name, str):
                warnings.append("model relation without endpoints was dropped")
                continue
            if not isinstance(raw_type, str):
                warnings.append("model relation without a type was dropped")
                continue
            source_name = norm.normalize_display_name(source_name)
            target_name = norm.normalize_display_name(target_name)
            if not (norm.is_valid_term(source_name) and norm.is_valid_term(target_name)):
                warnings.append("model relation with an invalid endpoint was dropped")
                continue
            if norm.name_key(source_name) == norm.name_key(target_name):
                warnings.append("model self relation was dropped")
                continue
            try:
                relation_type = parse_relation_type(raw_type)
            except GraphValidationError:
                warnings.append("model relation with an unknown type was dropped")
                continue
            evidence = item.get("evidenceText") or item.get("evidence")
            parsed.append(
                RelationCandidate(
                    source_name=source_name,
                    target_name=target_name,
                    relation_type=relation_type,
                    confidence=_coerce_confidence(
                        item.get("confidence"), _DEFAULT_RELATION_CONFIDENCE, warnings
                    ),
                    evidence_text=evidence if isinstance(evidence, str) else None,
                    source_references=(source,),
                    extraction=provenance,
                )
            )
        return parsed

    def extract(self, chunks: Sequence[DocumentChunk]) -> ExtractionResult:
        course_id = _single_course(chunks)
        points: list[PointCandidate] = []
        relations: list[RelationCandidate] = []
        warnings: list[str] = []

        for chunk in chunks:
            payload = {
                "courseId": chunk.course_id,
                "chunkId": chunk.chunk_id,
                "sectionPath": list(chunk.section_path or ()),
                "content": chunk.content,
            }
            try:
                raw = self._model(payload)
            except Exception as error:  # noqa: BLE001 - 统一转换为模块错误
                raise GraphModelError(
                    f"structured extraction model failed: {type(error).__name__}"
                ) from error
            mapping = _as_mapping(raw, warnings)
            if mapping is None:
                continue
            source = SourceReference.from_chunk(chunk)
            section_path = tuple(chunk.section_path or ())
            points.extend(
                self._parse_points(
                    _iter_items(mapping, "points", warnings),
                    chunk.course_id,
                    source,
                    chunk.chapter_id,
                    section_path,
                    warnings,
                )
            )
            relations.extend(
                self._parse_relations(
                    _iter_items(mapping, "relations", warnings), source, warnings
                )
            )

        return ExtractionResult(
            course_id=course_id,
            chunks_processed=len(chunks),
            points=tuple(points),
            relations=tuple(relations),
            warnings=tuple(dict.fromkeys(warnings)),
            extractor=self.name,
            extractor_version=self.version,
        )
