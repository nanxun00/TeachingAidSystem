"""Authorization boundary for course retrieval."""

from typing import Protocol

from app.contracts.identity import VerifiedUserContext
from app.modules.knowledge_engine.schemas import DocumentChunk


class RetrievalAccessPolicy(Protocol):
    """Checks course-level search access and filters resource-level chunks."""

    async def ensure_can_search_course(
        self,
        principal: VerifiedUserContext,
        course_id: str,
    ) -> None: ...

    async def filter_chunks(
        self,
        principal: VerifiedUserContext,
        course_id: str,
        chunks: tuple[DocumentChunk, ...],
    ) -> tuple[DocumentChunk, ...]: ...
