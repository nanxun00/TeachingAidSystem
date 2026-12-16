"""Injected boundary for legacy Office format conversion."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.contracts.resources import ResourceRef
from app.modules.knowledge_engine.document.parser import normalize_mime_type

LEGACY_MIME_TYPES = frozenset(
    {
        "application/msword",
        "application/vnd.ms-powerpoint",
    }
)
LEGACY_EXTENSIONS = frozenset({".doc", ".ppt"})


@dataclass(frozen=True, slots=True)
class ConversionResult:
    """Converted resource metadata and bytes ready for a normal parser."""

    resource: ResourceRef
    content: bytes


class DocumentConverter(Protocol):
    """Converts authorized legacy bytes into DOCX or PPTX bytes."""

    async def convert(
        self,
        resource: ResourceRef,
        content: bytes,
    ) -> ConversionResult: ...


def is_legacy_office_resource(resource: ResourceRef) -> bool:
    extension = Path(resource.file_name).suffix.lower()
    return (
        extension in LEGACY_EXTENSIONS
        or normalize_mime_type(resource.mime_type) in LEGACY_MIME_TYPES
    )
