"""Controlled access to authorized teaching-resource content."""

from typing import Protocol

from app.contracts.resources import ResourceRef


class ResourceContentReader(Protocol):
    """Reads bytes for a resource reference issued by Java authorization.

    Implementations must not accept client filesystem paths. The ResourceRef
    passed to this boundary must come from a verified Java delegation.
    """

    async def read(self, resource: ResourceRef) -> bytes: ...
