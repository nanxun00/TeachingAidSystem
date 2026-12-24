"""SQLAlchemy persistence for parsed documents and versioned chunk sets."""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from pydantic import JsonValue
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.contracts.common import Page
from app.contracts.resources import (
    ObjectRef,
    ParsedDocument,
    ResourceVersion,
    SourceLocator,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.cleaning import (
    CleaningAction,
    CleaningReport,
)
from app.modules.knowledge_engine.document.processor import (
    DocumentProcessingResult,
)
from app.modules.knowledge_engine.document.repository import (
    ResourceLifecycleStatus,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)


JSON_TYPE = JSON().with_variant(JSONB, "postgresql")
metadata = MetaData()

documents = Table(
    "document_records",
    metadata,
    Column("tenant_id", String(128), primary_key=True),
    Column("document_id", String(128), primary_key=True),
    Column("resource_id", String(128), nullable=False),
    Column("resource_version_kind", String(8), nullable=False),
    Column("resource_version_value", Text, nullable=False),
    Column("course_id", String(128), nullable=False),
    Column("parser_name", String(128), nullable=False),
    Column("parser_version", String(128), nullable=False),
    Column("status", String(16), nullable=False),
    Column("lifecycle_status", String(16), nullable=False),
    Column("title", Text, nullable=True),
    Column("sections_json", JSON_TYPE, nullable=False),
    Column("page_count", Integer, nullable=True),
    Column("slide_count", Integer, nullable=True),
    Column("transcript_ref_json", JSON_TYPE, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "tenant_id",
        "resource_id",
        "resource_version_kind",
        "resource_version_value",
        name="uq_document_resource_version",
    ),
)

document_artifacts = Table(
    "document_artifacts",
    metadata,
    Column("tenant_id", String(128), primary_key=True),
    Column("document_id", String(128), primary_key=True),
    Column("raw_artifact_json", Text, nullable=True),
    Column("cleaning_report_json", JSON_TYPE, nullable=True),
    ForeignKeyConstraint(
        ("tenant_id", "document_id"),
        ("document_records.tenant_id", "document_records.document_id"),
        ondelete="CASCADE",
    ),
)

chunk_sets = Table(
    "document_chunk_sets",
    metadata,
    Column("tenant_id", String(128), primary_key=True),
    Column("chunk_set_id", String(128), primary_key=True),
    Column("document_id", String(128), nullable=False),
    Column("resource_id", String(128), nullable=False),
    Column("resource_version_kind", String(8), nullable=False),
    Column("resource_version_value", Text, nullable=False),
    Column("course_id", String(128), nullable=False),
    Column("chunker_name", String(128), nullable=False),
    Column("chunker_version", String(128), nullable=False),
    Column("chunk_config_hash", String(128), nullable=False),
    Column("status", String(16), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("activated_at", DateTime(timezone=True), nullable=True),
    ForeignKeyConstraint(
        ("tenant_id", "document_id"),
        ("document_records.tenant_id", "document_records.document_id"),
        ondelete="CASCADE",
    ),
    UniqueConstraint(
        "tenant_id",
        "document_id",
        "chunk_config_hash",
        name="uq_document_chunk_config",
    ),
)
Index(
    "uq_document_active_chunk_set",
    chunk_sets.c.tenant_id,
    chunk_sets.c.document_id,
    unique=True,
    postgresql_where=chunk_sets.c.status == "ACTIVE",
    sqlite_where=chunk_sets.c.status == "ACTIVE",
)

chunks = Table(
    "document_chunks",
    metadata,
    Column("tenant_id", String(128), primary_key=True),
    Column("chunk_id", String(128), primary_key=True),
    Column("chunk_set_id", String(128), nullable=False),
    Column("chunk_config_hash", String(128), nullable=False),
    Column("document_id", String(128), nullable=False),
    Column("resource_id", String(128), nullable=False),
    Column("resource_version_kind", String(8), nullable=False),
    Column("resource_version_value", Text, nullable=False),
    Column("course_id", String(128), nullable=False),
    Column("chapter_id", String(128), nullable=True),
    Column("parent_chunk_id", String(128), nullable=True),
    Column("chunk_index", Integer, nullable=False),
    Column("content", Text, nullable=False),
    Column("content_hash", String(128), nullable=False),
    Column("section_path_json", JSON_TYPE, nullable=True),
    Column("source_locator_json", JSON_TYPE, nullable=False),
    Column("chunker_name", String(128), nullable=False),
    Column("chunker_version", String(128), nullable=False),
    Column("metadata_json", JSON_TYPE, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    ForeignKeyConstraint(
        ("tenant_id", "chunk_set_id"),
        ("document_chunk_sets.tenant_id", "document_chunk_sets.chunk_set_id"),
        ondelete="CASCADE",
    ),
    UniqueConstraint(
        "tenant_id",
        "chunk_set_id",
        "chunk_index",
        name="uq_chunk_set_index",
    ),
)


async def create_document_schema(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(metadata.create_all)


class SqlAlchemyDocumentRepository:
    """Transactional SQL implementation of the Document repository contract."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def save(
        self,
        result: DocumentProcessingResult,
        *,
        tenant_id: str = "default",
    ) -> DocumentProcessingResult:
        _require_tenant(tenant_id)
        document = result.document
        version_kind, version_value = _resource_version_parts(
            document.resource_version
        )
        try:
            async with self._engine.begin() as connection:
                by_identity = (
                    await connection.execute(
                        select(documents.c.document_id).where(
                            documents.c.tenant_id == tenant_id,
                            documents.c.resource_id == document.resource_id,
                            documents.c.resource_version_kind == version_kind,
                            documents.c.resource_version_value == version_value,
                        )
                    )
                ).scalar_one_or_none()
                if (
                    by_identity is not None
                    and by_identity != document.document_id
                ):
                    raise ConflictError(
                        "resource version already has different content"
                    )

                existing_document = await self._document_row(
                    connection,
                    document.document_id,
                    tenant_id,
                    require_active=False,
                )
                if existing_document is not None:
                    if existing_document.lifecycle_status != "ACTIVE":
                        raise ConflictError(
                            "resource version is no longer active"
                        )
                    if _document_definition(existing_document) != (
                        _document_definition_from_contract(document)
                    ):
                        raise ConflictError(
                            "document id already has different metadata"
                        )
                else:
                    self._validate_result(result)
                    await connection.execute(
                        documents.insert().values(
                            tenant_id=tenant_id,
                            document_id=document.document_id,
                            resource_id=document.resource_id,
                            resource_version_kind=version_kind,
                            resource_version_value=version_value,
                            course_id=document.course_id,
                            parser_name=document.parser_name,
                            parser_version=document.parser_version,
                            status=document.status,
                            lifecycle_status="ACTIVE",
                            title=document.title,
                            sections_json=list(document.sections),
                            page_count=document.page_count,
                            slide_count=document.slide_count,
                            transcript_ref_json=(
                                document.transcript_ref.model_dump(mode="json")
                                if document.transcript_ref is not None
                                else None
                            ),
                            created_at=_utc(document.created_at),
                        )
                    )
                    await connection.execute(
                        document_artifacts.insert().values(
                            tenant_id=tenant_id,
                            document_id=document.document_id,
                            raw_artifact_json=result.raw_artifact_json,
                            cleaning_report_json=(
                                asdict(result.cleaning_report)
                                if result.cleaning_report is not None
                                else None
                            ),
                        )
                    )

                existing_set = await self._chunk_set_row(
                    connection,
                    tenant_id,
                    result.chunk_set.chunk_set_id,
                )
                if existing_set is not None:
                    existing_result = await self._load_result(
                        connection,
                        tenant_id,
                        document.document_id,
                        result.chunk_set.chunk_set_id,
                    )
                    if _same_result(existing_result, result):
                        return existing_result
                    raise ConflictError(
                        "chunk set id already has different content"
                    )

                self._validate_result(result)
                stored_set = result.chunk_set.model_copy(
                    update={"status": "READY", "activated_at": None}
                )
                await connection.execute(
                    chunk_sets.insert().values(
                        tenant_id=tenant_id,
                        chunk_set_id=stored_set.chunk_set_id,
                        document_id=stored_set.document_id,
                        resource_id=stored_set.resource_id,
                        resource_version_kind=version_kind,
                        resource_version_value=version_value,
                        course_id=stored_set.course_id,
                        chunker_name=stored_set.chunker_name,
                        chunker_version=stored_set.chunker_version,
                        chunk_config_hash=stored_set.chunk_config_hash,
                        status=stored_set.status,
                        created_at=_utc(stored_set.created_at),
                        activated_at=(
                            _utc(stored_set.activated_at)
                            if stored_set.activated_at is not None
                            else None
                        ),
                    )
                )
                await connection.execute(
                    chunks.insert(),
                    [
                        {
                            "tenant_id": tenant_id,
                            "chunk_id": chunk.chunk_id,
                            "chunk_set_id": stored_set.chunk_set_id,
                            "chunk_config_hash": chunk.chunk_config_hash,
                            "document_id": chunk.document_id,
                            "resource_id": chunk.resource_id,
                            "resource_version_kind": version_kind,
                            "resource_version_value": version_value,
                            "course_id": chunk.course_id,
                            "chapter_id": chunk.chapter_id,
                            "parent_chunk_id": chunk.parent_chunk_id,
                            "chunk_index": chunk.chunk_index,
                            "content": chunk.content,
                            "content_hash": chunk.content_hash,
                            "section_path_json": chunk.section_path,
                            "source_locator_json": chunk.source_locator.model_dump(
                                mode="json"
                            ),
                            "chunker_name": chunk.chunker_name,
                            "chunker_version": chunk.chunker_version,
                            "metadata_json": chunk.metadata,
                            "created_at": _utc(chunk.created_at),
                        }
                        for chunk in result.chunks
                    ],
                )
                return _result_with_chunk_set(result, stored_set)
        except IntegrityError as exc:
            try:
                async with self._engine.connect() as connection:
                    existing = await self._load_result(
                        connection,
                        tenant_id,
                        document.document_id,
                        result.chunk_set.chunk_set_id,
                    )
            except ResourceNotFoundError:
                existing = None
            if existing is not None and _same_result(existing, result):
                return existing
            raise ConflictError(
                "concurrent document or chunk set write conflicted"
            ) from exc

    async def get_result(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
        chunk_set_id: str | None = None,
    ) -> DocumentProcessingResult:
        _require_tenant(tenant_id)
        async with self._engine.connect() as connection:
            return await self._load_result(
                connection,
                tenant_id,
                document_id,
                chunk_set_id,
            )

    async def get_document(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
    ) -> ParsedDocument:
        _require_tenant(tenant_id)
        async with self._engine.connect() as connection:
            row = await self._document_row(connection, document_id, tenant_id)
            if row is None:
                raise ResourceNotFoundError("document not found")
            return _document_from_row(row)

    async def list_chunks(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        tenant_id: str = "default",
        chunk_set_id: str | None = None,
    ) -> Page[DocumentChunk]:
        _require_tenant(tenant_id)
        if page < 1 or page_size < 1:
            raise ValueError("page and page_size must be positive")
        async with self._engine.connect() as connection:
            selected_set_id = chunk_set_id or await self._active_set_id(
                connection,
                tenant_id,
                document_id,
            )
            if selected_set_id is None:
                raise ResourceNotFoundError("active chunk set not found")
            set_row = await self._chunk_set_row(
                connection,
                tenant_id,
                selected_set_id,
            )
            if set_row is None or set_row.document_id != document_id:
                raise ResourceNotFoundError("chunk set not found")
            document_row = await self._document_row(
                connection,
                document_id,
                tenant_id,
            )
            if document_row is None:
                raise ResourceNotFoundError("document not found")
            total = (
                await connection.execute(
                    select(func.count()).select_from(chunks).where(
                        chunks.c.tenant_id == tenant_id,
                        chunks.c.chunk_set_id == selected_set_id,
                    )
                )
            ).scalar_one()
            rows = (
                await connection.execute(
                    select(chunks)
                    .where(
                        chunks.c.tenant_id == tenant_id,
                        chunks.c.chunk_set_id == selected_set_id,
                    )
                    .order_by(chunks.c.chunk_index)
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).mappings().all()
            items = [_chunk_from_row(row) for row in rows]
            return Page(
                items=items,
                page=page,
                page_size=page_size,
                total=total,
                has_next=(page - 1) * page_size + len(items) < total,
            )

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
    ) -> list[DocumentChunkSet]:
        _require_tenant(tenant_id)
        async with self._engine.connect() as connection:
            if await self._document_row(connection, document_id, tenant_id) is None:
                raise ResourceNotFoundError("document not found")
            rows = (
                await connection.execute(
                    select(chunk_sets)
                    .where(
                        chunk_sets.c.tenant_id == tenant_id,
                        chunk_sets.c.document_id == document_id,
                    )
                    .order_by(
                        chunk_sets.c.created_at,
                        chunk_sets.c.chunk_set_id,
                    )
                )
            ).mappings().all()
            return [_chunk_set_from_row(row) for row in rows]

    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        tenant_id: str = "default",
    ) -> DocumentChunkSet:
        _require_tenant(tenant_id)
        try:
            async with self._engine.begin() as connection:
                if await self._document_row(
                    connection,
                    document_id,
                    tenant_id,
                ) is None:
                    raise ResourceNotFoundError("document not found")
                target = (
                    await connection.execute(
                        select(chunk_sets)
                        .where(
                            chunk_sets.c.tenant_id == tenant_id,
                            chunk_sets.c.chunk_set_id == chunk_set_id,
                            chunk_sets.c.document_id == document_id,
                        )
                        .with_for_update()
                    )
                ).mappings().one_or_none()
                if target is None:
                    raise ResourceNotFoundError("chunk set not found")
                if target.status == "FAILED":
                    raise ConflictError(
                        "failed chunk set cannot be activated"
                    )
                if target.status == "ACTIVE":
                    return _chunk_set_from_row(target)

                now = datetime.now(UTC)
                await connection.execute(
                    update(chunk_sets)
                    .where(
                        chunk_sets.c.tenant_id == tenant_id,
                        chunk_sets.c.document_id == document_id,
                        chunk_sets.c.status == "ACTIVE",
                    )
                    .values(status="SUPERSEDED")
                )
                await connection.execute(
                    update(chunk_sets)
                    .where(
                        chunk_sets.c.tenant_id == tenant_id,
                        chunk_sets.c.chunk_set_id == chunk_set_id,
                    )
                    .values(status="ACTIVE", activated_at=now)
                )
                activated = (
                    await connection.execute(
                        select(chunk_sets).where(
                            chunk_sets.c.tenant_id == tenant_id,
                            chunk_sets.c.chunk_set_id == chunk_set_id,
                        )
                    )
                ).mappings().one()
                return _chunk_set_from_row(activated)
        except IntegrityError as exc:
            raise ConflictError(
                "another chunk set became active concurrently"
            ) from exc

    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        tenant_id: str = "default",
    ) -> DocumentChunkSet:
        return await self.activate_chunk_set(
            document_id,
            chunk_set_id,
            tenant_id=tenant_id,
        )

    async def set_resource_version_status(
        self,
        *,
        tenant_id: str,
        resource_id: str,
        resource_version: str | int,
        status: ResourceLifecycleStatus,
    ) -> None:
        _require_tenant(tenant_id)
        kind, value = _resource_version_parts(resource_version)
        async with self._engine.begin() as connection:
            target_document_id = (
                await connection.execute(
                    select(documents.c.document_id).where(
                        documents.c.tenant_id == tenant_id,
                        documents.c.resource_id == resource_id,
                        documents.c.resource_version_kind == kind,
                        documents.c.resource_version_value == value,
                    )
                )
            ).scalar_one_or_none()
            if target_document_id is None:
                raise ResourceNotFoundError("resource version not found")
            if status == "ACTIVE":
                await connection.execute(
                    update(documents)
                    .where(
                        documents.c.tenant_id == tenant_id,
                        documents.c.resource_id == resource_id,
                        documents.c.document_id != target_document_id,
                        documents.c.lifecycle_status == "ACTIVE",
                    )
                    .values(lifecycle_status="SUPERSEDED")
                )
            await connection.execute(
                update(documents)
                .where(
                    documents.c.tenant_id == tenant_id,
                    documents.c.document_id == target_document_id,
                )
                .values(lifecycle_status=status)
            )

    def _validate_result(self, result: DocumentProcessingResult) -> None:
        document = result.document
        chunk_set = result.chunk_set
        if (
            chunk_set.document_id != document.document_id
            or chunk_set.resource_id != document.resource_id
            or chunk_set.resource_version != document.resource_version
            or chunk_set.course_id != document.course_id
            or any(
                chunk.chunk_set_id != chunk_set.chunk_set_id
                or chunk.document_id != document.document_id
                or chunk.resource_id != document.resource_id
                or chunk.resource_version != document.resource_version
                for chunk in result.chunks
            )
        ):
            raise ConflictError("chunk set does not match document content")

    async def _document_row(
        self,
        connection: AsyncConnection,
        document_id: str,
        tenant_id: str,
        *,
        require_active: bool = True,
    ) -> Any:
        statement = select(documents).where(
            documents.c.tenant_id == tenant_id,
            documents.c.document_id == document_id,
        )
        if require_active:
            statement = statement.where(
                documents.c.lifecycle_status == "ACTIVE"
            )
        return (
            await connection.execute(
                statement
            )
        ).mappings().one_or_none()

    async def _chunk_set_row(
        self,
        connection: AsyncConnection,
        tenant_id: str,
        chunk_set_id: str,
    ) -> Any:
        return (
            await connection.execute(
                select(chunk_sets).where(
                    chunk_sets.c.tenant_id == tenant_id,
                    chunk_sets.c.chunk_set_id == chunk_set_id,
                )
            )
        ).mappings().one_or_none()

    async def _active_set_id(
        self,
        connection: AsyncConnection,
        tenant_id: str,
        document_id: str,
    ) -> str | None:
        return (
            await connection.execute(
                select(chunk_sets.c.chunk_set_id).where(
                    chunk_sets.c.tenant_id == tenant_id,
                    chunk_sets.c.document_id == document_id,
                    chunk_sets.c.status == "ACTIVE",
                )
            )
        ).scalar_one_or_none()

    async def _load_result(
        self,
        connection: AsyncConnection,
        tenant_id: str,
        document_id: str,
        chunk_set_id: str | None,
    ) -> DocumentProcessingResult:
        document_row = await self._document_row(
            connection,
            document_id,
            tenant_id,
        )
        if document_row is None:
            raise ResourceNotFoundError("document not found")
        selected_set_id = chunk_set_id or await self._active_set_id(
            connection,
            tenant_id,
            document_id,
        )
        if selected_set_id is None:
            raise ResourceNotFoundError("active chunk set not found")
        set_row = await self._chunk_set_row(
            connection,
            tenant_id,
            selected_set_id,
        )
        if set_row is None or set_row.document_id != document_id:
            raise ResourceNotFoundError("chunk set not found")
        artifact_row = (
            await connection.execute(
                select(document_artifacts).where(
                    document_artifacts.c.tenant_id == tenant_id,
                    document_artifacts.c.document_id == document_id,
                )
            )
        ).mappings().one_or_none()
        chunk_rows = (
            await connection.execute(
                select(chunks)
                .where(
                    chunks.c.tenant_id == tenant_id,
                    chunks.c.chunk_set_id == selected_set_id,
                )
                .order_by(chunks.c.chunk_index)
            )
        ).mappings().all()
        return DocumentProcessingResult(
            document=_document_from_row(document_row),
            chunk_set=_chunk_set_from_row(set_row),
            chunks=tuple(_chunk_from_row(row) for row in chunk_rows),
            raw_artifact_json=(
                artifact_row.raw_artifact_json
                if artifact_row is not None
                else None
            ),
            cleaning_report=(
                _cleaning_report_from_json(
                    artifact_row.cleaning_report_json
                )
                if artifact_row is not None
                and artifact_row.cleaning_report_json is not None
                else None
            ),
        )


def _require_tenant(tenant_id: str) -> None:
    if not tenant_id.strip():
        raise ValueError("tenant_id must be non-empty")


def _resource_version_parts(
    version: ResourceVersion,
) -> tuple[str, str]:
    return (
        ("int", str(version))
        if isinstance(version, int) and not isinstance(version, bool)
        else ("str", str(version))
    )


def _resource_version_from_row(row: Any) -> ResourceVersion:
    if row.resource_version_kind == "int":
        return int(row.resource_version_value)
    return str(row.resource_version_value)


def _document_definition(row: Any) -> dict[str, object]:
    return {
        "resource_id": row.resource_id,
        "resource_version": (
            row.resource_version_kind,
            row.resource_version_value,
        ),
        "course_id": row.course_id,
        "parser_name": row.parser_name,
        "parser_version": row.parser_version,
        "status": row.status,
        "title": row.title,
        "sections": row.sections_json,
        "page_count": row.page_count,
        "slide_count": row.slide_count,
        "transcript_ref": row.transcript_ref_json,
    }


def _document_definition_from_contract(
    document: ParsedDocument,
) -> dict[str, object]:
    return {
        "resource_id": document.resource_id,
        "resource_version": _resource_version_parts(
            document.resource_version
        ),
        "course_id": document.course_id,
        "parser_name": document.parser_name,
        "parser_version": document.parser_version,
        "status": document.status,
        "title": document.title,
        "sections": list(document.sections),
        "page_count": document.page_count,
        "slide_count": document.slide_count,
        "transcript_ref": (
            document.transcript_ref.model_dump(mode="json")
            if document.transcript_ref is not None
            else None
        ),
    }


def _document_from_row(row: Any) -> ParsedDocument:
    transcript_ref = (
        ObjectRef.model_validate(row.transcript_ref_json)
        if row.transcript_ref_json is not None
        else None
    )
    return ParsedDocument(
        resource_id=row.resource_id,
        resource_version=_resource_version_from_row(row),
        document_id=row.document_id,
        course_id=row.course_id,
        parser_name=row.parser_name,
        parser_version=row.parser_version,
        status=row.status,
        title=row.title,
        sections=list(row.sections_json),
        page_count=row.page_count,
        slide_count=row.slide_count,
        transcript_ref=transcript_ref,
        created_at=_utc(row.created_at),
    )


def _chunk_set_from_row(row: Any) -> DocumentChunkSet:
    return DocumentChunkSet(
        resource_id=row.resource_id,
        resource_version=_resource_version_from_row(row),
        chunk_set_id=row.chunk_set_id,
        document_id=row.document_id,
        course_id=row.course_id,
        chunker_name=row.chunker_name,
        chunker_version=row.chunker_version,
        chunk_config_hash=row.chunk_config_hash,
        status=row.status,
        created_at=_utc(row.created_at),
        activated_at=(
            _utc(row.activated_at)
            if row.activated_at is not None
            else None
        ),
    )


def _chunk_from_row(row: Any) -> DocumentChunk:
    return DocumentChunk(
        resource_id=row.resource_id,
        resource_version=_resource_version_from_row(row),
        chunk_id=row.chunk_id,
        chunk_set_id=row.chunk_set_id,
        chunk_config_hash=row.chunk_config_hash,
        document_id=row.document_id,
        course_id=row.course_id,
        chapter_id=row.chapter_id,
        parent_chunk_id=row.parent_chunk_id,
        chunk_index=row.chunk_index,
        content=row.content,
        content_hash=row.content_hash,
        section_path=row.section_path_json,
        source_locator=SourceLocator.model_validate(row.source_locator_json),
        chunker_name=row.chunker_name,
        chunker_version=row.chunker_version,
        metadata=row.metadata_json,
        created_at=_utc(row.created_at),
    )


def _cleaning_report_from_json(value: object) -> CleaningReport:
    if not isinstance(value, dict):
        raise ValueError("cleaning report must be a JSON object")
    removed = value.get("removed", [])
    review_required = value.get("review_required", [])
    return CleaningReport(
        rule_version=str(value["rule_version"]),
        removed=tuple(_cleaning_action_from_json(item) for item in removed),
        review_required=tuple(
            _cleaning_action_from_json(item) for item in review_required
        ),
    )


def _cleaning_action_from_json(value: object) -> CleaningAction:
    if not isinstance(value, dict):
        raise ValueError("cleaning action must be a JSON object")
    metadata_value = value.get("source_metadata", [])
    if not isinstance(metadata_value, list):
        raise ValueError("cleaning metadata must be a JSON array")
    metadata_pairs: list[tuple[str, JsonValue]] = []
    for item in metadata_value:
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError("cleaning metadata entries must be pairs")
        metadata_pairs.append((str(item[0]), item[1]))  # type: ignore[arg-type]
    return CleaningAction(
        rule_id=value["rule_id"],  # type: ignore[arg-type]
        reason=str(value["reason"]),
        text=str(value["text"]),
        paragraph_index=int(value["paragraph_index"]),
        page_index=(
            int(value["page_index"])
            if value.get("page_index") is not None
            else None
        ),
        slide_index=(
            int(value["slide_index"])
            if value.get("slide_index") is not None
            else None
        ),
        source_metadata=tuple(metadata_pairs),
    )


def _same_result(
    left: DocumentProcessingResult,
    right: DocumentProcessingResult,
) -> bool:
    return (
        left.raw_artifact_json == right.raw_artifact_json
        and left.cleaning_report == right.cleaning_report
        and left.document.model_dump(exclude={"created_at"})
        == right.document.model_dump(exclude={"created_at"})
        and [
            chunk.model_dump(exclude={"created_at"})
            for chunk in left.chunks
        ]
        == [
            chunk.model_dump(exclude={"created_at"})
            for chunk in right.chunks
        ]
    )


def _result_with_chunk_set(
    result: DocumentProcessingResult,
    chunk_set: DocumentChunkSet,
) -> DocumentProcessingResult:
    return DocumentProcessingResult(
        document=result.document.model_copy(deep=True),
        chunk_set=chunk_set.model_copy(deep=True),
        chunks=tuple(chunk.model_copy(deep=True) for chunk in result.chunks),
        raw_artifact_json=result.raw_artifact_json,
        cleaning_report=result.cleaning_report,
    )


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
