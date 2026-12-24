"""Optional PostgreSQL integration test for the durable Document repository."""

import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts.tasks import AITask
from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.processor import (
    process_text_resource,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    SqlAlchemyDocumentRepository,
)
from app.modules.knowledge_engine.document.sqlalchemy_task_store import (
    SqlAlchemyDocumentTaskStore,
)


CREATED_AT = datetime(2026, 12, 8, 17, 0, tzinfo=UTC)


def test_postgres_repository_round_trip() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    resource = ResourceRef(
        resource_id=f"resource-{suffix}",
        resource_version=1,
        course_id="course-postgres",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-postgres/{suffix}.md",
        ),
        file_name="postgres.md",
        mime_type="text/markdown",
    )
    result = process_text_resource(
        resource,
        "# PostgreSQL\n\nDurable repository round trip.".encode(),
        created_at=datetime(2026, 12, 7, tzinfo=UTC),
    )

    async def scenario() -> None:
        engine = create_async_engine(url)
        repository = SqlAlchemyDocumentRepository(engine)
        saved = await repository.save(result, tenant_id=f"tenant-{suffix}")
        await repository.activate_chunk_set(
            result.document.document_id,
            result.chunk_set.chunk_set_id,
            tenant_id=f"tenant-{suffix}",
        )
        loaded = await repository.get_result(
            result.document.document_id,
            tenant_id=f"tenant-{suffix}",
        )
        assert loaded.document.document_id == result.document.document_id
        assert loaded.chunk_set.chunk_set_id == saved.chunk_set.chunk_set_id
        assert [chunk.content for chunk in loaded.chunks] == [
            chunk.content for chunk in result.chunks
        ]
        await engine.dispose()

    asyncio.run(scenario())


def test_postgres_repository_survives_engine_restart() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    result = _make_result(suffix)

    async def scenario() -> None:
        first_engine = create_async_engine(url)
        first_repository = SqlAlchemyDocumentRepository(first_engine)
        await first_repository.save(
            result,
            tenant_id=f"tenant-{suffix}",
        )
        await first_repository.activate_chunk_set(
            result.document.document_id,
            result.chunk_set.chunk_set_id,
            tenant_id=f"tenant-{suffix}",
        )
        await first_engine.dispose()

        second_engine = create_async_engine(url)
        second_repository = SqlAlchemyDocumentRepository(second_engine)
        loaded = await second_repository.get_result(
            result.document.document_id,
            tenant_id=f"tenant-{suffix}",
        )
        assert loaded.document.document_id == result.document.document_id
        assert loaded.chunk_set.chunk_set_id == result.chunk_set.chunk_set_id
        await second_engine.dispose()

    asyncio.run(scenario())


def test_postgres_concurrent_identical_save_is_idempotent() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    result = _make_result(suffix)
    tenant_id = f"tenant-{suffix}"

    async def scenario() -> None:
        first_engine = create_async_engine(url)
        second_engine = create_async_engine(url)
        first_repository = SqlAlchemyDocumentRepository(first_engine)
        second_repository = SqlAlchemyDocumentRepository(second_engine)
        try:
            first, second = await asyncio.gather(
                first_repository.save(result, tenant_id=tenant_id),
                second_repository.save(result, tenant_id=tenant_id),
            )
            assert first.document.document_id == second.document.document_id
            assert first.chunk_set.chunk_set_id == second.chunk_set.chunk_set_id
        finally:
            await first_engine.dispose()
            await second_engine.dispose()

    asyncio.run(scenario())


def test_postgres_concurrent_conflicting_save_has_one_winner() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    first_result = _make_result(suffix, version="01")
    second_resource = _make_resource(suffix, version="01")
    second_result = process_text_resource(
        second_resource,
        "# PostgreSQL\n\nDifferent content for the same version.".encode(),
        created_at=CREATED_AT,
    )
    tenant_id = f"tenant-{suffix}"

    async def scenario() -> None:
        first_engine = create_async_engine(url)
        second_engine = create_async_engine(url)
        first_repository = SqlAlchemyDocumentRepository(first_engine)
        second_repository = SqlAlchemyDocumentRepository(second_engine)
        try:
            outcomes = await asyncio.gather(
                first_repository.save(
                    first_result,
                    tenant_id=tenant_id,
                ),
                second_repository.save(
                    second_result,
                    tenant_id=tenant_id,
                ),
                return_exceptions=True,
            )
            assert sum(
                isinstance(outcome, ConflictError)
                for outcome in outcomes
            ) == 1
            assert sum(
                not isinstance(outcome, Exception)
                for outcome in outcomes
            ) == 1
        finally:
            await first_engine.dispose()
            await second_engine.dispose()

    asyncio.run(scenario())


def test_postgres_new_resource_version_supersedes_old() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    old = _make_result(suffix, version="03")
    new = _make_result(suffix, version="04")
    tenant_id = f"tenant-{suffix}"

    async def scenario() -> None:
        engine = create_async_engine(url)
        repository = SqlAlchemyDocumentRepository(engine)
        try:
            await repository.save(old, tenant_id=tenant_id)
            await repository.save(new, tenant_id=tenant_id)
            await repository.set_resource_version_status(
                tenant_id=tenant_id,
                resource_id=old.document.resource_id,
                resource_version="04",
                status="ACTIVE",
            )
            with pytest.raises(ResourceNotFoundError):
                await repository.get_document(
                    old.document.document_id,
                    tenant_id=tenant_id,
                )
            loaded = await repository.get_document(
                new.document.document_id,
                tenant_id=tenant_id,
            )
            assert loaded.resource_version == "04"
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_postgres_repository_isolates_tenants() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    result = _make_result(suffix)
    first_tenant = f"tenant-a-{suffix}"
    second_tenant = f"tenant-b-{suffix}"

    async def scenario() -> None:
        engine = create_async_engine(url)
        repository = SqlAlchemyDocumentRepository(engine)
        try:
            await repository.save(result, tenant_id=first_tenant)
            await repository.save(result, tenant_id=second_tenant)
            await repository.set_resource_version_status(
                tenant_id=first_tenant,
                resource_id=result.document.resource_id,
                resource_version=result.document.resource_version,
                status="REVOKED",
            )
            with pytest.raises(ResourceNotFoundError):
                await repository.get_document(
                    result.document.document_id,
                    tenant_id=first_tenant,
                )
            assert (
                await repository.get_document(
                    result.document.document_id,
                    tenant_id=second_tenant,
                )
            ).document_id == result.document.document_id
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_postgres_preserves_string_and_integer_version_identity() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    integer_result = _make_result(suffix, version=3)
    padded_result = _make_result(suffix, version="03")
    tenant_id = f"tenant-{suffix}"

    async def scenario() -> None:
        engine = create_async_engine(url)
        repository = SqlAlchemyDocumentRepository(engine)
        try:
            await repository.save(integer_result, tenant_id=tenant_id)
            await repository.save(padded_result, tenant_id=tenant_id)
            integer_loaded = await repository.get_document(
                integer_result.document.document_id,
                tenant_id=tenant_id,
            )
            padded_loaded = await repository.get_document(
                padded_result.document.document_id,
                tenant_id=tenant_id,
            )
            assert integer_loaded.resource_version == 3
            assert type(integer_loaded.resource_version) is int
            assert padded_loaded.resource_version == "03"
            assert type(padded_loaded.resource_version) is str
            assert (
                integer_loaded.document_id
                != padded_loaded.document_id
            )
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_postgres_task_claim_is_atomic_and_recovers_after_restart() -> None:
    url = _test_database_url()
    _run_migrations(url)
    suffix = uuid4().hex
    task_id = f"task-{suffix}"

    async def scenario() -> None:
        first_engine = create_async_engine(url)
        second_engine = create_async_engine(url)
        first_store = SqlAlchemyDocumentTaskStore(first_engine)
        second_store = SqlAlchemyDocumentTaskStore(second_engine)
        task = AITask(
            task_id=task_id,
            task_type="DOCUMENT_INGESTION",
            status="QUEUED",
            owner_user_id=f"owner-{suffix}",
            tenant_id=f"tenant-{suffix}",
            resource_ref=_make_resource(suffix),
            idempotency_key=f"idempotency-{suffix}",
            attempt=0,
            max_attempts=3,
            progress=0,
            current_stage="queued",
            result_ref=None,
            error=None,
            created_at=CREATED_AT,
            updated_at=CREATED_AT,
            started_at=None,
            finished_at=None,
        )
        try:
            await first_store.create(task)
            claims = await asyncio.gather(
                first_store.claim_task(
                    task_id,
                    claim_token="worker-a",
                    claimed_at=CREATED_AT,
                    lease_duration=timedelta(seconds=30),
                ),
                second_store.claim_task(
                    task_id,
                    claim_token="worker-b",
                    claimed_at=CREATED_AT,
                    lease_duration=timedelta(seconds=30),
                ),
            )
            assert sum(claim is not None for claim in claims) == 1
        finally:
            await first_engine.dispose()
            await second_engine.dispose()

        third_engine = create_async_engine(url)
        third_store = SqlAlchemyDocumentTaskStore(third_engine)
        recovered = await third_store.claim_task(
            task_id,
            claim_token="worker-after-restart",
            claimed_at=CREATED_AT + timedelta(seconds=31),
            lease_duration=timedelta(seconds=30),
        )
        assert recovered is not None
        assert recovered.attempt == 2
        await third_engine.dispose()

    asyncio.run(scenario())


def _test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return url


def _run_migrations(url: str) -> None:
    service_root = Path(__file__).parents[2]
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=service_root,
        env={
            **os.environ,
            "DATABASE_URL": url,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONPATH": str(service_root),
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)


def _make_result(suffix: str, version: str | int = "01"):
    resource = _make_resource(suffix, version=version)
    return process_text_resource(
        resource,
        f"# PostgreSQL\n\nDurable repository round trip {version}.".encode(),
        created_at=CREATED_AT,
    )


def _make_resource(
    suffix: str,
    version: str | int = "01",
) -> ResourceRef:
    resource = ResourceRef(
        resource_id=f"resource-{suffix}",
        resource_version=version,
        course_id="course-postgres",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-postgres/{suffix}-{version}.md",
        ),
        file_name="postgres.md",
        mime_type="text/markdown",
    )
    return resource
