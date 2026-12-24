"""Metadata persistence boundary for recoverable course index catalogs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ResourceVersion
from app.modules.knowledge_engine.retrieval.source import ChunkSetSnapshot


@dataclass(frozen=True, slots=True)
class IndexCatalogRecord:
    document_id: str
    chunk_set_id: str
    course_id: str
    resource_id: str
    resource_version: ResourceVersion
    chunk_config_hash: str
    lexical_index_version: str
    dense_index_version: str
    embedding_model_version: str
    embedding_dimension: int
    embedded_chunk_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "documentId": self.document_id,
            "chunkSetId": self.chunk_set_id,
            "courseId": self.course_id,
            "resourceId": self.resource_id,
            "resourceVersion": self.resource_version,
            "chunkConfigHash": self.chunk_config_hash,
            "lexicalIndexVersion": self.lexical_index_version,
            "denseIndexVersion": self.dense_index_version,
            "embeddingModelVersion": self.embedding_model_version,
            "embeddingDimension": self.embedding_dimension,
            "embeddedChunkCount": self.embedded_chunk_count,
        }

    @classmethod
    def from_dict(cls, value: object) -> IndexCatalogRecord:
        if not isinstance(value, dict):
            raise ValueError("index catalog record must be an object")
        resource_version = value.get("resourceVersion")
        if (
            isinstance(resource_version, bool)
            or not isinstance(resource_version, (str, int))
            or resource_version == ""
        ):
            raise ValueError("resourceVersion must be a string or integer")
        embedding_dimension = _positive_int(value, "embeddingDimension")
        embedded_chunk_count = _positive_int(
            value,
            "embeddedChunkCount",
        )
        return cls(
            document_id=_required_str(value, "documentId"),
            chunk_set_id=_required_str(value, "chunkSetId"),
            course_id=_required_str(value, "courseId"),
            resource_id=_required_str(value, "resourceId"),
            resource_version=resource_version,
            chunk_config_hash=_required_str(value, "chunkConfigHash"),
            lexical_index_version=_required_str(
                value,
                "lexicalIndexVersion",
            ),
            dense_index_version=_required_str(
                value,
                "denseIndexVersion",
            ),
            embedding_model_version=_required_str(
                value,
                "embeddingModelVersion",
            ),
            embedding_dimension=embedding_dimension,
            embedded_chunk_count=embedded_chunk_count,
        )


class IndexCatalogStore(Protocol):
    async def save(
        self,
        records: tuple[IndexCatalogRecord, ...],
    ) -> None: ...

    async def load(self) -> tuple[IndexCatalogRecord, ...]: ...


class InMemoryIndexCatalogStore:
    """Deterministic metadata store for tests and local recovery."""

    def __init__(self) -> None:
        self._records: tuple[IndexCatalogRecord, ...] = ()

    async def save(
        self,
        records: tuple[IndexCatalogRecord, ...],
    ) -> None:
        chunk_set_ids = [record.chunk_set_id for record in records]
        if len(chunk_set_ids) != len(set(chunk_set_ids)):
            raise ValueError("catalog records must have unique chunkSetIds")
        self._records = tuple(records)

    async def load(self) -> tuple[IndexCatalogRecord, ...]:
        return self._records


class ChunkSetSnapshotLoader(Protocol):
    async def load_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot: ...


def _required_str(value: dict[str, object], key: str) -> str:
    item = value.get(key)
    if not isinstance(item, str) or not item.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return item


def _positive_int(value: dict[str, object], key: str) -> int:
    item = value.get(key)
    if isinstance(item, bool) or not isinstance(item, int) or item < 1:
        raise ValueError(f"{key} must be positive")
    return item
