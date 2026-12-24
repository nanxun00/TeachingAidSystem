"""Durable SQL repository contract tests using an isolated SQLite file."""

import asyncio
import os
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts.resources import ObjectRef, ResourceRef
from app.core.config import Settings
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.processor import (
    ChunkingConfig,
    process_text_resource,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    SqlAlchemyDocumentRepository,
    create_document_schema,
)


CREATED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def database_url(path: Path) -> str:
    return f"sqlite+aiosqlite:///{path.as_posix()}"


def test_database_url_is_hidden_from_settings_serialization() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://user:secret@localhost/db",
    )

    assert settings.database_url is not None
    assert "secret" not in settings.model_dump_json()


def make_resource(
    *,
    version: str | int = 3,
) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version=version,
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
        ),
        file_name="trees.md",
        mime_type="text/markdown",
    )


def test_saved_result_survives_engine_restart(tmp_path: Path) -> None:
    path = tmp_path / "document.db"
    source = "# 图\n\n图的边可以带权值。".encode()
    result = process_text_resource(
        make_resource(),
        source,
        created_at=CREATED_AT,
    )
    result = replace(result, raw_artifact_json='{"raw":true}')

    async def scenario() -> None:
        first_engine = create_async_engine(database_url(path))
        await create_document_schema(first_engine)
        first_repository = SqlAlchemyDocumentRepository(first_engine)
        stored = await first_repository.save(result, tenant_id="tenant-a")
        assert stored.chunk_set.status == "READY"
        await first_repository.activate_chunk_set(
            result.document.document_id,
            result.chunk_set.chunk_set_id,
            tenant_id="tenant-a",
        )
        await first_engine.dispose()

        second_engine = create_async_engine(database_url(path))
        second_repository = SqlAlchemyDocumentRepository(second_engine)
        loaded = await second_repository.get_result(
            result.document.document_id,
            tenant_id="tenant-a",
        )
        assert loaded.raw_artifact_json == '{"raw":true}'
        assert loaded.cleaning_report == result.cleaning_report
        assert loaded.chunk_set.chunk_set_id == result.chunk_set.chunk_set_id
        assert [chunk.content for chunk in loaded.chunks] == [
            chunk.content for chunk in result.chunks
        ]
        await second_engine.dispose()

    asyncio.run(scenario())


def test_durable_repository_keeps_one_active_and_supports_rollback(
    tmp_path: Path,
) -> None:
    path = tmp_path / "versions.db"
    resource = make_resource()
    source = ("丙" * 180).encode()
    first = process_text_resource(
        resource,
        source,
        created_at=CREATED_AT,
        chunking=ChunkingConfig(max_chars=100, overlap_chars=10),
    )
    second = process_text_resource(
        resource,
        source,
        created_at=CREATED_AT + timedelta(minutes=1),
        chunking=ChunkingConfig(max_chars=80, overlap_chars=5),
    )

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        repository = SqlAlchemyDocumentRepository(engine)

        saved_first = await repository.save(first, tenant_id="tenant-a")
        saved_second = await repository.save(second, tenant_id="tenant-a")
        assert saved_first.chunk_set.status == "READY"
        assert saved_second.chunk_set.status == "READY"

        chunk_sets = await repository.list_chunk_sets(
            first.document.document_id,
            tenant_id="tenant-a",
        )
        assert {
            chunk_set.chunk_set_id: chunk_set.status
            for chunk_set in chunk_sets
        } == {
            first.chunk_set.chunk_set_id: "READY",
            second.chunk_set.chunk_set_id: "READY",
        }

        with pytest.raises(ResourceNotFoundError):
            await repository.list_chunks(
                first.document.document_id,
                page=1,
                page_size=20,
                tenant_id="tenant-a",
            )

        ready_page = await repository.list_chunks(
            first.document.document_id,
            page=1,
            page_size=20,
            tenant_id="tenant-a",
            chunk_set_id=second.chunk_set.chunk_set_id,
        )
        assert {
            chunk.chunk_set_id for chunk in ready_page.items
        } == {second.chunk_set.chunk_set_id}

        activated = await repository.activate_chunk_set(
            first.document.document_id,
            second.chunk_set.chunk_set_id,
            tenant_id="tenant-a",
        )
        assert activated.status == "ACTIVE"
        active_page = await repository.list_chunks(
            first.document.document_id,
            page=1,
            page_size=20,
            tenant_id="tenant-a",
        )
        assert {
            chunk.chunk_set_id for chunk in active_page.items
        } == {second.chunk_set.chunk_set_id}

        rolled_back = await repository.rollback_chunk_set(
            first.document.document_id,
            first.chunk_set.chunk_set_id,
            tenant_id="tenant-a",
        )
        assert rolled_back.status == "ACTIVE"
        chunk_sets = await repository.list_chunk_sets(
            first.document.document_id,
            tenant_id="tenant-a",
        )
        assert {
            chunk_set.chunk_set_id: chunk_set.status
            for chunk_set in chunk_sets
        } == {
            first.chunk_set.chunk_set_id: "ACTIVE",
            second.chunk_set.chunk_set_id: "SUPERSEDED",
        }
        await engine.dispose()

    asyncio.run(scenario())


def test_durable_repository_isolates_tenants(tmp_path: Path) -> None:
    path = tmp_path / "tenants.db"
    result = process_text_resource(
        make_resource(),
        "# 图\n\n租户隔离正文。".encode(),
        created_at=CREATED_AT,
    )

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        repository = SqlAlchemyDocumentRepository(engine)
        await repository.save(result, tenant_id="tenant-a")

        with pytest.raises(ResourceNotFoundError):
            await repository.get_document(
                result.document.document_id,
                tenant_id="tenant-b",
            )
        await engine.dispose()

    asyncio.run(scenario())


def test_durable_repository_rejects_same_version_different_content(
    tmp_path: Path,
) -> None:
    path = tmp_path / "conflict.db"
    resource = make_resource(version="03")
    first = process_text_resource(
        resource,
        "# 图\n\n第一版正文。".encode(),
        created_at=CREATED_AT,
    )
    conflicting = process_text_resource(
        resource,
        "# 图\n\n同版本不同正文。".encode(),
        created_at=CREATED_AT,
    )

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        repository = SqlAlchemyDocumentRepository(engine)
        await repository.save(first, tenant_id="tenant-a")

        with pytest.raises(ConflictError):
            await repository.save(conflicting, tenant_id="tenant-a")
        await engine.dispose()

    asyncio.run(scenario())


def test_durable_superseded_version_stops_queries(tmp_path: Path) -> None:
    path = tmp_path / "lifecycle.db"
    old = process_text_resource(
        make_resource(version="03"),
        "# 版本\n\n旧版本正文。".encode(),
        created_at=CREATED_AT,
    )
    new = process_text_resource(
        make_resource(version="04"),
        "# 版本\n\n新版本正文。".encode(),
        created_at=CREATED_AT,
    )

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        repository = SqlAlchemyDocumentRepository(engine)
        await repository.save(old, tenant_id="tenant-a")
        await repository.save(new, tenant_id="tenant-a")
        await repository.activate_chunk_set(
            old.document.document_id,
            old.chunk_set.chunk_set_id,
            tenant_id="tenant-a",
        )

        await repository.set_resource_version_status(
            tenant_id="tenant-a",
            resource_id="resource-dsa",
            resource_version="03",
            status="SUPERSEDED",
        )

        with pytest.raises(ResourceNotFoundError):
            await repository.get_document(
                old.document.document_id,
                tenant_id="tenant-a",
            )
        assert (
            await repository.get_document(
                new.document.document_id,
                tenant_id="tenant-a",
            )
        ).resource_version == "04"
        await engine.dispose()

    asyncio.run(scenario())


def test_durable_activating_new_version_supersedes_old(
    tmp_path: Path,
) -> None:
    path = tmp_path / "activate-version.db"
    old = process_text_resource(
        make_resource(version="03"),
        "# 版本\n\n旧版本正文。".encode(),
        created_at=CREATED_AT,
    )
    new = process_text_resource(
        make_resource(version="04"),
        "# 版本\n\n新版本正文。".encode(),
        created_at=CREATED_AT + timedelta(minutes=1),
    )

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        repository = SqlAlchemyDocumentRepository(engine)
        await repository.save(old, tenant_id="tenant-a")
        await repository.save(new, tenant_id="tenant-a")

        await repository.set_resource_version_status(
            tenant_id="tenant-a",
            resource_id="resource-dsa",
            resource_version="04",
            status="ACTIVE",
        )

        with pytest.raises(ResourceNotFoundError):
            await repository.get_document(
                old.document.document_id,
                tenant_id="tenant-a",
            )
        assert (
            await repository.get_document(
                new.document.document_id,
                tenant_id="tenant-a",
            )
        ).resource_version == "04"
        await engine.dispose()

    asyncio.run(scenario())


def test_alembic_migration_upgrades_and_downgrades(tmp_path: Path) -> None:
    path = tmp_path / "migration.db"
    service_root = Path(__file__).parents[1]
    env = os.environ | {
        "DATABASE_URL": database_url(path),
        "PYTHONPATH": str(service_root),
    }

    upgrade = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(service_root / "alembic.ini"),
            "upgrade",
            "head",
        ],
        cwd=service_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert upgrade.returncode == 0, upgrade.stderr

    async def table_names() -> set[str]:
        engine = create_async_engine(database_url(path))
        async with engine.connect() as connection:
            names = await connection.run_sync(
                lambda sync: set(inspect(sync).get_table_names())
            )
        await engine.dispose()
        return names

    assert {
        "document_records",
        "document_artifacts",
        "document_chunk_sets",
        "document_chunks",
    } <= asyncio.run(table_names())

    downgrade = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(service_root / "alembic.ini"),
            "downgrade",
            "base",
        ],
        cwd=service_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert downgrade.returncode == 0, downgrade.stderr
    assert asyncio.run(table_names()).isdisjoint(
        {
            "document_records",
            "document_artifacts",
            "document_chunk_sets",
            "document_chunks",
        }
    )
