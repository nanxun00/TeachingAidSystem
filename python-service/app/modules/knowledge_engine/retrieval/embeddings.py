"""Embedding gateway adapters and a deterministic local test embedding."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
import hashlib
from math import isfinite, log, sqrt
from typing import Protocol

from app.core.exceptions import ModelUnavailableError, ValidationError
from app.modules.knowledge_engine.retrieval.index import tokenize


FAKE_EMBEDDING_MODEL_VERSION = "fake-embedding-v1"


@dataclass(frozen=True, slots=True)
class EmbeddingBatch:
    vectors: tuple[tuple[float, ...], ...]
    model_version: str
    dimension: int


class EmbeddingGateway(Protocol):
    async def embed(self, texts: Sequence[str]) -> EmbeddingBatch: ...


class ModelGatewayResult(Protocol):
    vectors: list[list[float]]
    model: str


class ModelGatewayLike(Protocol):
    async def embed(
        self,
        texts: Sequence[str],
    ) -> ModelGatewayResult: ...


class ModelGatewayEmbeddingGateway:
    """Adapts the platform ModelGateway without introducing a second client."""

    def __init__(self, model_gateway: ModelGatewayLike) -> None:
        self._model_gateway = model_gateway

    async def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        batch = _validate_texts(texts)
        try:
            result = await self._model_gateway.embed(batch)
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError() from exc
        vectors = tuple(tuple(vector) for vector in result.vectors)
        dimension = _validate_vectors(vectors, expected_count=len(batch))
        return EmbeddingBatch(
            vectors=vectors,
            model_version=result.model,
            dimension=dimension,
        )


class FakeEmbeddingGateway:
    """A stable feature-hashing embedding for deterministic local tests."""

    def __init__(self, *, dimension: int = 64) -> None:
        if dimension < 1:
            raise ValueError("dimension must be positive")
        self._dimension = dimension

    async def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        batch = _validate_texts(texts)
        return EmbeddingBatch(
            vectors=tuple(
                _feature_hash_vector(text, self._dimension)
                for text in batch
            ),
            model_version=FAKE_EMBEDDING_MODEL_VERSION,
            dimension=self._dimension,
        )


def _validate_texts(texts: Sequence[str]) -> tuple[str, ...]:
    if isinstance(texts, str):
        raise ValidationError("embedding texts must be a sequence")
    batch = tuple(texts)
    if not batch or not all(
        isinstance(text, str) and text.strip()
        for text in batch
    ):
        raise ValidationError("embedding texts must be non-empty")
    return batch


def _validate_vectors(
    vectors: tuple[tuple[float, ...], ...],
    *,
    expected_count: int,
) -> int:
    if len(vectors) != expected_count or not vectors:
        raise ModelUnavailableError()
    dimensions = {len(vector) for vector in vectors}
    if len(dimensions) != 1:
        raise ModelUnavailableError()
    dimension = next(iter(dimensions))
    if dimension < 1 or any(
        not isfinite(value)
        for vector in vectors
        for value in vector
    ):
        raise ModelUnavailableError()
    return dimension


def _feature_hash_vector(text: str, dimension: int) -> tuple[float, ...]:
    tokens = tokenize(text)
    features = Counter(tokens or (text.casefold().strip(),))
    vector = [0.0] * dimension
    for token, frequency in features.items():
        digest = hashlib.sha256(token.casefold().encode("utf-8")).digest()
        index = int.from_bytes(digest[:8], "big") % dimension
        sign = 1.0 if digest[8] & 1 else -1.0
        vector[index] += sign * (1.0 + log(frequency))
    norm = sqrt(sum(value * value for value in vector))
    if norm == 0:
        vector[0] = 1.0
        norm = 1.0
    return tuple(value / norm for value in vector)
