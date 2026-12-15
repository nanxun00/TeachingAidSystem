"""Build and validate Retrieval indexes before public Chunk Set activation."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol

from app.contracts.identity import VerifiedUserContext
from app.modules.knowledge_engine.schemas import DocumentChunkSet
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.retrieval.catalog import (
    CourseIndexCatalog,
    CourseIndexDescriptor,
)
from app.modules.knowledge_engine.retrieval.index import (
    RetrievalIndex,
    RetrievalIndexDescriptor,
)
from app.modules.knowledge_engine.retrieval.source import (
    ChunkSetSnapshot,
    validate_chunk_set_snapshot,
)


class ChunkSetActivationService(Protocol):
    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet: ...


class ChunkSetLifecycleService(Protocol):
    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> list[DocumentChunkSet]: ...

    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet: ...

    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet: ...


@dataclass(frozen=True, slots=True)
class HybridIndexDescriptor:
    strategy: str
    index_version: str
    chunk_set_id: str
    chunk_config_hash: str
    embedding_model_version: str
    embedding_dimension: int
    chunk_count: int
    lexical_index_version: str
    dense_index_version: str


@dataclass(frozen=True, slots=True)
class IndexBuildResult:
    descriptor: HybridIndexDescriptor
    chunk_set: DocumentChunkSet


@dataclass(frozen=True, slots=True)
class CourseIndexBuildResult:
    descriptor: CourseIndexDescriptor
    chunk_set: DocumentChunkSet


class CourseIndexBuildCoordinator:
    """Builds, validates, activates, then publishes a course index."""

    def __init__(self, *, catalog: CourseIndexCatalog) -> None:
        self._catalog = catalog

    async def build_validate_activate_and_index(
        self,
        snapshot: ChunkSetSnapshot,
        *,
        principal: VerifiedUserContext,
        lifecycle_service: ChunkSetLifecycleService,
    ) -> CourseIndexBuildResult:
        prepared = await self._catalog.prepare(snapshot)
        chunk_sets = await lifecycle_service.list_chunk_sets(
            snapshot.document.document_id,
            principal=principal,
        )
        previous_active = next(
            (
                chunk_set
                for chunk_set in chunk_sets
                if chunk_set.status == "ACTIVE"
                and chunk_set.chunk_set_id
                != snapshot.chunk_set.chunk_set_id
            ),
            None,
        )
        already_active = any(
            chunk_set.status == "ACTIVE"
            and chunk_set.chunk_set_id == snapshot.chunk_set.chunk_set_id
            for chunk_set in chunk_sets
        )
        if already_active:
            activated = snapshot.chunk_set
        else:
            activated = await lifecycle_service.activate_chunk_set(
                snapshot.document.document_id,
                snapshot.chunk_set.chunk_set_id,
                principal=principal,
            )
        if (
            activated.document_id != snapshot.document.document_id
            or activated.chunk_set_id
            != snapshot.chunk_set.chunk_set_id
        ):
            raise ConflictError(
                "document service activated a different Chunk Set"
            )
        try:
            descriptor = await self._catalog.commit(prepared)
        except Exception:
            if previous_active is not None:
                await lifecycle_service.rollback_chunk_set(
                    snapshot.document.document_id,
                    previous_active.chunk_set_id,
                    principal=principal,
                )
            raise
        return CourseIndexBuildResult(
            descriptor=descriptor,
            chunk_set=activated,
        )


class RetrievalIndexBuildCoordinator:
    """Coordinates indexing while delegating activation to Document."""

    def __init__(
        self,
        *,
        lexical_index: RetrievalIndex,
        dense_index: RetrievalIndex,
    ) -> None:
        self._lexical_index = lexical_index
        self._dense_index = dense_index

    async def build_and_activate(
        self,
        snapshot: ChunkSetSnapshot,
        *,
        principal: VerifiedUserContext,
        activation_service: ChunkSetActivationService,
    ) -> IndexBuildResult:
        validate_chunk_set_snapshot(snapshot)
        lexical_descriptor, dense_descriptor = await asyncio.gather(
            self._lexical_index.build(snapshot.chunks),
            self._dense_index.build(snapshot.chunks),
        )
        _ensure_compatible_descriptors(
            lexical_descriptor,
            dense_descriptor,
        )
        lexical_valid, dense_valid = await asyncio.gather(
            self._lexical_index.validate(),
            self._dense_index.validate(),
        )
        if not lexical_valid or not dense_valid:
            raise ConflictError("retrieval index validation failed")
        embedding_model_version = dense_descriptor.embedding_model_version
        embedding_dimension = dense_descriptor.embedding_dimension
        if embedding_model_version is None or embedding_dimension is None:
            raise ConflictError("dense index has no embedding descriptor")

        descriptor = HybridIndexDescriptor(
            strategy="hybrid-rrf",
            index_version=(
                f"hybrid-rrf-v1:{lexical_descriptor.index_version}+"
                f"{dense_descriptor.index_version}"
            ),
            chunk_set_id=lexical_descriptor.chunk_set_id,
            chunk_config_hash=lexical_descriptor.chunk_config_hash,
            embedding_model_version=embedding_model_version,
            embedding_dimension=embedding_dimension,
            chunk_count=lexical_descriptor.chunk_count,
            lexical_index_version=lexical_descriptor.index_version,
            dense_index_version=dense_descriptor.index_version,
        )
        activated = await activation_service.activate_chunk_set(
            snapshot.document.document_id,
            snapshot.chunk_set.chunk_set_id,
            principal=principal,
        )
        if (
            activated.document_id != snapshot.document.document_id
            or activated.chunk_set_id
            != descriptor.chunk_set_id
        ):
            raise ConflictError(
                "document service activated a different Chunk Set"
            )
        return IndexBuildResult(
            descriptor=descriptor,
            chunk_set=activated,
        )


def _ensure_compatible_descriptors(
    lexical: RetrievalIndexDescriptor,
    dense: RetrievalIndexDescriptor,
) -> None:
    if (
        lexical.strategy != "bm25"
        or dense.strategy != "dense"
        or lexical.chunk_set_id != dense.chunk_set_id
        or lexical.chunk_config_hash != dense.chunk_config_hash
        or lexical.chunk_count != dense.chunk_count
        or dense.embedding_model_version is None
        or dense.embedding_dimension is None
    ):
        raise ConflictError(
            "dense and lexical indexes target different Chunk Sets"
        )
