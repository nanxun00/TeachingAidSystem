"""Tests for explicit legacy Word and PowerPoint format detection."""

from datetime import UTC, datetime

import pytest

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.processor import (
    DocumentProcessingError,
    process_resource,
)


CREATED_AT = datetime(2026, 12, 6, 10, 30, tzinfo=UTC)


@pytest.mark.parametrize(
    ("file_name", "mime_type"),
    [
        ("lesson.doc", "application/msword"),
        (
            "lesson.ppt",
            "application/vnd.ms-powerpoint",
        ),
    ],
)
def test_legacy_office_formats_require_explicit_conversion(
    file_name: str,
    mime_type: str,
) -> None:
    resource = ResourceRef(
        resource_id="legacy-1",
        resource_version="01",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{file_name}",
        ),
        file_name=file_name,
        mime_type=mime_type,
    )

    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            resource,
            b"legacy office binary",
            created_at=CREATED_AT,
        )

    assert caught.value.code == "LEGACY_FORMAT_REQUIRES_CONVERSION"


def test_legacy_extension_is_not_silently_parsed_as_text() -> None:
    resource = ResourceRef(
        resource_id="legacy-2",
        resource_version="01",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/lesson.doc",
        ),
        file_name="lesson.doc",
        mime_type="text/plain",
    )

    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            resource,
            b"plain bytes",
            created_at=CREATED_AT,
        )

    assert caught.value.code == "LEGACY_FORMAT_REQUIRES_CONVERSION"
