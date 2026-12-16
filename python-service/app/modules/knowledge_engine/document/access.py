"""Resource-level authorization boundary for Document ingestion."""

from typing import Protocol

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ParsedDocument, ResourceRef


class DocumentAccessPolicy(Protocol):
    """Checks a verified principal's access to a specific teaching resource."""

    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None: ...

    async def ensure_can_read(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None: ...

    async def ensure_can_manage_chunk_sets(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None: ...
