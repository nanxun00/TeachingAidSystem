"""Reusable in-memory resource provider for Document development and tests."""

from __future__ import annotations

from collections.abc import Iterable

from app.contracts.resources import ResourceRef
from app.core.exceptions import ResourceNotFoundError

type MockResourceKey = tuple[str, str, str, str]


class MockResourceContentReader:
    """Serves registered bytes without filesystem or MinIO access.

    This adapter is intended for tests, examples, and upstream integration
    before Java/MinIO access is available. Production composition must provide
    a real `ResourceContentReader`.
    """

    def __init__(self) -> None:
        self._payloads: dict[MockResourceKey, bytes] = {}
        self.read_calls = 0

    @classmethod
    def from_resources(
        cls,
        resources: Iterable[tuple[ResourceRef, bytes]],
    ) -> MockResourceContentReader:
        reader = cls()
        for resource, content in resources:
            if not isinstance(content, bytes):
                raise TypeError("mock resource content must be bytes")
            key = _resource_key(resource)
            if key in reader._payloads:
                raise ValueError("duplicate mock resource version")
            reader._payloads[key] = content
        return reader

    async def read(self, resource: ResourceRef) -> bytes:
        self.read_calls += 1
        payload = self._payloads.get(_resource_key(resource))
        if payload is None:
            raise ResourceNotFoundError(
                "mock resource content not found"
            )
        return payload


def _resource_key(resource: ResourceRef) -> MockResourceKey:
    return (
        resource.resource_id,
        type(resource.resource_version).__name__,
        str(resource.resource_version),
        resource.course_id,
    )
