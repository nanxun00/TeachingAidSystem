"""Named Retrieval configuration profiles with caller-supplied values."""

from __future__ import annotations

from collections.abc import Mapping

from app.core.exceptions import ValidationError
from app.modules.knowledge_engine.retrieval.config import RetrievalConfig


class RetrievalProfileRegistry:
    """Resolves business scenario names to injected configuration."""

    def __init__(
        self,
        profiles: Mapping[str, RetrievalConfig],
    ) -> None:
        if not profiles:
            raise ValidationError(
                "at least one retrieval profile is required"
            )
        for name, config in profiles.items():
            if not name.strip():
                raise ValidationError(
                    "retrieval profile names must be non-empty"
                )
            if not isinstance(config, RetrievalConfig):
                raise ValidationError(
                    "retrieval profile config must be RetrievalConfig"
                )
        self._profiles = dict(profiles)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._profiles)

    def resolve(self, name: str) -> RetrievalConfig:
        config = self._profiles.get(name)
        if config is None:
            raise ValidationError(
                f"unknown retrieval profile: {name}"
            )
        return config
