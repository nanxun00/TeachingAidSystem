"""Course-level catalog of independent Chunk Set retrieval indexes."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json

from app.contracts.identity import VerifiedUserContext
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.retrieval.fusion import (
    reciprocal_rank_fusion,
)
from app.modules.knowledge_engine.retrieval.catalog_store import (
    ChunkSetSnapshotLoader,
    IndexCatalogRecord,
    IndexCatalogStore,
)
from app.modules.knowledge_engine.retrieval.index import (
    RetrievalIndex,
    RetrievalIndexDescriptor,
    ScoredChunk,
)
from app.modules.knowledge_engine.retrieval.source import (
    ChunkSetSnapshot,
    validate_chunk_set_snapshot,
)


@dataclass(frozen=True, slots=True)
class CourseIndexDescriptor:
    course_id: str
    chunk_set_ids: tuple[str, ...]
    index_version: str
    embedding_model_version: str
    embedding_dimension: int
    chunk_count: int


@dataclass(frozen=True, slots=True)
class CourseChannelSearch:
    descriptor: CourseIndexDescriptor
    bm25: list[ScoredChunk]
    dense: list[ScoredChunk]


@dataclass(frozen=True, slots=True)
class PreparedChunkSetIndex:
    """A built and validated index pair that is not visible to searches yet."""

    snapshot: ChunkSetSnapshot
    lexical_index: RetrievalIndex
    dense_index: RetrievalIndex


_CourseIndexEntry = PreparedChunkSetIndex


class CourseIndexCatalog:
    """Owns per-Chunk-Set index pairs and searches them as one course."""

    def __init__(
        self,
        *,
        lexical_index_factory: Callable[[], RetrievalIndex],
        dense_index_factory: Callable[[], RetrievalIndex],
    ) -> None:
        self._lexical_index_factory = lexical_index_factory
        self._dense_index_factory = dense_index_factory
        self._entries: dict[str, _CourseIndexEntry] = {}
        self._lock = asyncio.Lock()

    async def upsert(
        self,
        snapshot: ChunkSetSnapshot,
    ) -> CourseIndexDescriptor:
        prepared = await self.prepare(snapshot)
        return await self.commit(prepared)

    async def prepare(
        self,
        snapshot: ChunkSetSnapshot,
    ) -> PreparedChunkSetIndex:
        """Build and validate indexes without publishing them to searches."""

        return await self._build_entry(snapshot)

    async def commit(
        self,
        prepared: PreparedChunkSetIndex,
    ) -> CourseIndexDescriptor:
        """Atomically publish one prepared index pair in the catalog."""

        async with self._lock:
            self._publish_locked(prepared)
            return _course_descriptor(
                prepared.snapshot.chunk_set.course_id,
                self._entries_for_course(
                    prepared.snapshot.chunk_set.course_id
                ),
            )

    async def rebuild_course(
        self,
        course_id: str,
    ) -> CourseIndexDescriptor:
        """Build and validate a complete replacement before switching."""

        async with self._lock:
            existing = self._entries_for_course(course_id)
        if not existing:
            raise ConflictError("course index is not built")
        rebuilt_entries = await asyncio.gather(
            *(
                self._build_entry(entry.snapshot)
                for entry in existing
            )
        )
        rebuilt_by_chunk_set = {
            entry.snapshot.chunk_set.chunk_set_id: entry
            for entry in rebuilt_entries
        }
        async with self._lock:
            current = self._entries_for_course(course_id)
            if _entry_versions(current) != _entry_versions(existing):
                raise ConflictError(
                    "course index changed while rebuilding"
                )
            self._entries.update(rebuilt_by_chunk_set)
            return _course_descriptor(
                course_id,
                tuple(rebuilt_by_chunk_set.values()),
            )

    async def delete(self, chunk_set_id: str) -> None:
        async with self._lock:
            self._entries.pop(chunk_set_id, None)

    async def delete_resource(
        self,
        resource_id: str,
        *,
        resource_version: str | int | None = None,
        course_id: str | None = None,
    ) -> tuple[str, ...]:
        """Remove indexes for one resource version without touching Document."""

        async with self._lock:
            matching_chunk_set_ids = tuple(
                sorted(
                    chunk_set_id
                    for chunk_set_id, entry in self._entries.items()
                    if _matches_resource(
                        entry,
                        resource_id=resource_id,
                        resource_version=resource_version,
                        course_id=course_id,
                    )
                )
            )
            for chunk_set_id in matching_chunk_set_ids:
                self._entries.pop(chunk_set_id, None)
        return matching_chunk_set_ids

    async def descriptor(
        self,
        course_id: str,
    ) -> CourseIndexDescriptor | None:
        async with self._lock:
            entries = self._entries_for_course(course_id)
        if not entries:
            return None
        return _course_descriptor(course_id, entries)

    async def records(self) -> tuple[IndexCatalogRecord, ...]:
        async with self._lock:
            entries = tuple(
                sorted(
                    self._entries.values(),
                    key=lambda entry: entry.snapshot.chunk_set.chunk_set_id,
                )
            )
        return tuple(_catalog_record(entry) for entry in entries)

    async def persist(
        self,
        store: IndexCatalogStore,
    ) -> tuple[IndexCatalogRecord, ...]:
        records = await self.records()
        await store.save(records)
        return records

    async def restore(
        self,
        store: IndexCatalogStore,
        *,
        snapshot_loader: ChunkSetSnapshotLoader,
        principal: VerifiedUserContext,
    ) -> tuple[CourseIndexDescriptor, ...]:
        records = await store.load()
        if not records:
            return ()
        snapshots = await asyncio.gather(
            *(
                snapshot_loader.load_chunk_set(
                    record.document_id,
                    record.chunk_set_id,
                    principal=principal,
                )
                for record in records
            )
        )
        prepared = await asyncio.gather(
            *(self.prepare(snapshot) for snapshot in snapshots)
        )
        for record, entry in zip(records, prepared, strict=True):
            _validate_restored_record(record, entry)

        async with self._lock:
            backup = dict(self._entries)
            try:
                for entry in prepared:
                    self._publish_locked(entry)
            except Exception:
                self._entries = backup
                raise
            course_ids = sorted(
                {
                    entry.snapshot.chunk_set.course_id
                    for entry in prepared
                }
            )
            return tuple(
                _course_descriptor(
                    course_id,
                    self._entries_for_course(course_id),
                )
                for course_id in course_ids
            )

    async def validate(self) -> bool:
        async with self._lock:
            entries = tuple(self._entries.values())
        if not entries:
            return False
        return await _validate_entries(entries)

    async def search_channels(
        self,
        query: str,
        *,
        course_id: str,
        limit: int,
        rrf_k: int,
    ) -> CourseChannelSearch:
        async with self._lock:
            entries = self._entries_for_course(course_id)
        if not entries:
            raise ConflictError("course index is not built")
        if not await _validate_entries(entries):
            raise ConflictError("course index is invalid")

        lexical_results, dense_results = await asyncio.gather(
            asyncio.gather(
                *(
                    entry.lexical_index.search(
                        query,
                        course_id=course_id,
                        limit=limit,
                    )
                    for entry in entries
                )
            ),
            asyncio.gather(
                *(
                    entry.dense_index.search(
                        query,
                        course_id=course_id,
                        limit=limit,
                    )
                    for entry in entries
                )
            ),
        )
        descriptor = _course_descriptor(course_id, entries)
        return CourseChannelSearch(
            descriptor=descriptor,
            bm25=_fuse_chunk_set_channel(
                entries,
                lexical_results,
                rrf_k=rrf_k,
                limit=limit,
            ),
            dense=_fuse_chunk_set_channel(
                entries,
                dense_results,
                rrf_k=rrf_k,
                limit=limit,
            ),
        )

    def _entries_for_course(
        self,
        course_id: str,
    ) -> tuple[_CourseIndexEntry, ...]:
        return tuple(
            sorted(
                (
                    entry
                    for entry in self._entries.values()
                    if entry.snapshot.chunk_set.course_id == course_id
                ),
                key=lambda entry: entry.snapshot.chunk_set.chunk_set_id,
            )
        )

    def _ensure_catalog_compatibility(
        self,
        candidate: _CourseIndexEntry,
    ) -> None:
        candidate_set = candidate.snapshot.chunk_set
        candidate_content = _entry_content_key(candidate)
        candidate_chunk_ids = {
            chunk.chunk_id
            for chunk in candidate.snapshot.chunks
        }
        for chunk_set_id, existing in self._entries.items():
            if chunk_set_id == candidate_set.chunk_set_id:
                if _entry_content_key(existing) != candidate_content:
                    raise ConflictError(
                        "chunk set id already has different content"
                    )
                continue
            existing_chunk_ids = {
                chunk.chunk_id
                for chunk in existing.snapshot.chunks
            }
            if candidate_chunk_ids.intersection(existing_chunk_ids):
                raise ConflictError(
                    "course index contains duplicate chunk ids"
                )
            if (
                existing.snapshot.chunk_set.course_id
                != candidate_set.course_id
            ):
                continue
            _ensure_embedding_compatibility(
                existing.dense_index.descriptor,
                candidate.dense_index.descriptor,
            )

    def _publish_locked(
        self,
        prepared: PreparedChunkSetIndex,
    ) -> None:
        self._ensure_catalog_compatibility(prepared)
        self._entries = {
            chunk_set_id: entry
            for chunk_set_id, entry in self._entries.items()
            if not _same_resource_identity(entry, prepared)
        }
        self._entries[
            prepared.snapshot.chunk_set.chunk_set_id
        ] = prepared

    async def _build_entry(
        self,
        snapshot: ChunkSetSnapshot,
    ) -> PreparedChunkSetIndex:
        validate_chunk_set_snapshot(snapshot)
        lexical_index = self._lexical_index_factory()
        dense_index = self._dense_index_factory()
        lexical_descriptor, dense_descriptor = await asyncio.gather(
            lexical_index.build(snapshot.chunks),
            dense_index.build(snapshot.chunks),
        )
        _validate_entry_descriptors(
            snapshot,
            lexical_descriptor,
            dense_descriptor,
        )
        lexical_valid, dense_valid = await asyncio.gather(
            lexical_index.validate(),
            dense_index.validate(),
        )
        if not lexical_valid or not dense_valid:
            raise ConflictError("course Chunk Set index validation failed")
        return PreparedChunkSetIndex(
            snapshot=snapshot,
            lexical_index=lexical_index,
            dense_index=dense_index,
        )


def _validate_entry_descriptors(
    snapshot: ChunkSetSnapshot,
    lexical: RetrievalIndexDescriptor,
    dense: RetrievalIndexDescriptor,
) -> None:
    if (
        lexical.strategy != "bm25"
        or dense.strategy != "dense"
        or lexical.chunk_set_id != snapshot.chunk_set.chunk_set_id
        or dense.chunk_set_id != snapshot.chunk_set.chunk_set_id
        or lexical.chunk_config_hash
        != snapshot.chunk_set.chunk_config_hash
        or dense.chunk_config_hash != snapshot.chunk_set.chunk_config_hash
        or lexical.chunk_count != len(snapshot.chunks)
        or dense.chunk_count != len(snapshot.chunks)
        or dense.embedding_model_version is None
        or dense.embedding_dimension is None
    ):
        raise ConflictError("course Chunk Set index descriptor mismatch")


def _ensure_embedding_compatibility(
    existing: RetrievalIndexDescriptor | None,
    candidate: RetrievalIndexDescriptor | None,
) -> None:
    if existing is None or candidate is None:
        raise ConflictError("course index is missing a descriptor")
    if (
        existing.embedding_model_version
        != candidate.embedding_model_version
    ):
        raise ConflictError("course index embedding model mismatch")
    if existing.embedding_dimension != candidate.embedding_dimension:
        raise ConflictError("course index embedding dimension mismatch")


def _course_descriptor(
    course_id: str,
    entries: tuple[_CourseIndexEntry, ...],
) -> CourseIndexDescriptor:
    if not entries:
        raise ConflictError("course index is not built")
    if any(
        entry.snapshot.chunk_set.course_id != course_id
        for entry in entries
    ):
        raise ConflictError("course descriptor contains another course")
    descriptors: list[RetrievalIndexDescriptor] = []
    payload: list[dict[str, object]] = []
    for entry in sorted(
        entries,
        key=lambda item: item.snapshot.chunk_set.chunk_set_id,
    ):
        lexical = entry.lexical_index.descriptor
        dense = entry.dense_index.descriptor
        if lexical is None or dense is None:
            raise ConflictError("course index is missing a descriptor")
        descriptors.append(dense)
        payload.append(
            {
                "chunkSetId": entry.snapshot.chunk_set.chunk_set_id,
                "chunkConfigHash": (
                    entry.snapshot.chunk_set.chunk_config_hash
                ),
                "lexicalIndexVersion": lexical.index_version,
                "denseIndexVersion": dense.index_version,
            }
        )
    first = descriptors[0]
    if first.embedding_model_version is None or first.embedding_dimension is None:
        raise ConflictError("course index is missing an embedding descriptor")
    for descriptor in descriptors[1:]:
        if (
            descriptor.embedding_model_version
            != first.embedding_model_version
            or descriptor.embedding_dimension != first.embedding_dimension
        ):
            raise ConflictError("course index embedding models are incompatible")
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    chunk_set_ids = tuple(
        entry.snapshot.chunk_set.chunk_set_id
        for entry in entries
    )
    return CourseIndexDescriptor(
        course_id=course_id,
        chunk_set_ids=chunk_set_ids,
        index_version=f"course-hybrid-rrf-v1:{fingerprint}",
        embedding_model_version=first.embedding_model_version,
        embedding_dimension=first.embedding_dimension,
        chunk_count=sum(
            entry.lexical_index.descriptor.chunk_count
            for entry in entries
            if entry.lexical_index.descriptor is not None
        ),
    )


def _fuse_chunk_set_channel(
    entries: tuple[_CourseIndexEntry, ...],
    results: tuple[list[ScoredChunk], ...],
    *,
    rrf_k: int,
    limit: int,
) -> list[ScoredChunk]:
    fused = reciprocal_rank_fusion(
        {
            entry.snapshot.chunk_set.chunk_set_id: scored
            for entry, scored in zip(entries, results, strict=True)
        },
        rrf_k=rrf_k,
        weights={
            entry.snapshot.chunk_set.chunk_set_id: 1.0
            for entry in entries
        },
        limit=limit,
    )
    return [
        ScoredChunk(chunk=item.chunk, score=item.retrieval_score)
        for item in fused
    ]


async def _validate_entries(
    entries: tuple[_CourseIndexEntry, ...],
) -> bool:
    results = await asyncio.gather(
        *(
            index.validate()
            for entry in entries
            for index in (
                entry.lexical_index,
                entry.dense_index,
            )
        )
    )
    return all(results)


def _matches_resource(
    entry: _CourseIndexEntry,
    *,
    resource_id: str,
    resource_version: str | int | None,
    course_id: str | None,
) -> bool:
    chunk_set = entry.snapshot.chunk_set
    if (
        chunk_set.resource_id != resource_id
        or (
            course_id is not None
            and chunk_set.course_id != course_id
        )
    ):
        return False
    if resource_version is None:
        return True
    return (
        chunk_set.resource_version == resource_version
        and type(chunk_set.resource_version)
        is type(resource_version)
    )


def _entry_versions(
    entries: tuple[_CourseIndexEntry, ...],
) -> tuple[tuple[str, str, str, str], ...]:
    return tuple(
        sorted(
            (
                entry.snapshot.chunk_set.chunk_set_id,
                entry.snapshot.chunk_set.chunk_config_hash,
                type(entry.snapshot.chunk_set.resource_version).__name__,
                str(entry.snapshot.chunk_set.resource_version),
            )
            for entry in entries
        )
    )


def _entry_content_key(
    entry: _CourseIndexEntry,
) -> tuple[tuple[str, str, str], ...]:
    return tuple(
        sorted(
            (
                chunk.chunk_id,
                chunk.content_hash,
                chunk.content,
            )
            for chunk in entry.snapshot.chunks
        )
    )


def _same_resource_identity(
    left: _CourseIndexEntry,
    right: _CourseIndexEntry,
) -> bool:
    left_set = left.snapshot.chunk_set
    right_set = right.snapshot.chunk_set
    return (
        left_set.course_id == right_set.course_id
        and left_set.resource_id == right_set.resource_id
    )


def _catalog_record(entry: _CourseIndexEntry) -> IndexCatalogRecord:
    lexical = entry.lexical_index.descriptor
    dense = entry.dense_index.descriptor
    if (
        lexical is None
        or dense is None
        or dense.embedding_model_version is None
        or dense.embedding_dimension is None
    ):
        raise ConflictError("course index metadata is incomplete")
    chunk_set = entry.snapshot.chunk_set
    return IndexCatalogRecord(
        document_id=chunk_set.document_id,
        chunk_set_id=chunk_set.chunk_set_id,
        course_id=chunk_set.course_id,
        resource_id=chunk_set.resource_id,
        resource_version=chunk_set.resource_version,
        chunk_config_hash=chunk_set.chunk_config_hash,
        lexical_index_version=lexical.index_version,
        dense_index_version=dense.index_version,
        embedding_model_version=dense.embedding_model_version,
        embedding_dimension=dense.embedding_dimension,
        embedded_chunk_count=lexical.chunk_count,
    )


def _validate_restored_record(
    record: IndexCatalogRecord,
    entry: _CourseIndexEntry,
) -> None:
    chunk_set = entry.snapshot.chunk_set
    lexical = entry.lexical_index.descriptor
    dense = entry.dense_index.descriptor
    if (
        lexical is None
        or dense is None
        or chunk_set.document_id != record.document_id
        or chunk_set.chunk_set_id != record.chunk_set_id
        or chunk_set.course_id != record.course_id
        or chunk_set.resource_id != record.resource_id
        or chunk_set.resource_version != record.resource_version
        or type(chunk_set.resource_version)
        is not type(record.resource_version)
        or chunk_set.chunk_config_hash != record.chunk_config_hash
        or lexical.index_version != record.lexical_index_version
        or dense.index_version != record.dense_index_version
        or dense.embedding_model_version
        != record.embedding_model_version
        or dense.embedding_dimension != record.embedding_dimension
        or lexical.chunk_count != record.embedded_chunk_count
    ):
        raise ConflictError(
            "persisted index catalog record no longer matches source"
        )
