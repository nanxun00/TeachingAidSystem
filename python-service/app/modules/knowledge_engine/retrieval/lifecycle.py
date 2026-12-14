"""Retrieval-side invalidation and Chunk Set index restoration."""

from __future__ import annotations

from typing import Literal

from app.contracts.identity import VerifiedUserContext
from app.core.exceptions import DependencyUnavailableError
from app.modules.knowledge_engine.retrieval.catalog import (
    CourseIndexCatalog,
    CourseIndexDescriptor,
)
from app.modules.knowledge_engine.retrieval.catalog_store import (
    ChunkSetSnapshotLoader,
)


type ResourceIndexStatus = Literal[
    "ACTIVE",
    "SUPERSEDED",
    "REVOKED",
    "DELETED",
]


class RetrievalIndexLifecycleService:
    """Applies explicit caller-provided status without consuming event protocols."""

    def __init__(
        self,
        *,
        catalog: CourseIndexCatalog,
        snapshot_loader: ChunkSetSnapshotLoader | None = None,
    ) -> None:
        self._catalog = catalog
        self._snapshot_loader = snapshot_loader

    async def apply_resource_status(
        self,
        *,
        resource_id: str,
        resource_version: str | int | None,
        status: ResourceIndexStatus,
        course_id: str | None = None,
    ) -> tuple[str, ...]:
        if status == "ACTIVE":
            raise ValueError(
                "ACTIVE requires index publication through "
                "CourseIndexBuildCoordinator"
            )
        if status not in ("SUPERSEDED", "REVOKED", "DELETED"):
            raise ValueError("unsupported retrieval resource status")
        return await self._catalog.delete_resource(
            resource_id,
            resource_version=resource_version,
            course_id=course_id,
        )

    async def remove_chunk_set(self, chunk_set_id: str) -> None:
        await self._catalog.delete(chunk_set_id)

    async def restore_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> CourseIndexDescriptor:
        loader = self._snapshot_loader
        if loader is None:
            raise DependencyUnavailableError(
                "chunk set snapshot loader is not configured"
            )
        snapshot = await loader.load_chunk_set(
            document_id,
            chunk_set_id,
            principal=principal,
        )
        return await self._catalog.upsert(snapshot)
