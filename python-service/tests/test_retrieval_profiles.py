"""Tests for named Retrieval configuration profiles."""

import pytest

from app.core.exceptions import ValidationError
from app.modules.knowledge_engine.retrieval.config import RetrievalConfig
from app.modules.knowledge_engine.retrieval.profiles import (
    RetrievalProfileRegistry,
)


def test_profile_registry_resolves_configs_without_shared_hardcoded_values() -> None:
    course_qa = RetrievalConfig(
        default_top_k=6,
        max_top_k=12,
        rerank_enabled=False,
    )
    question_generation = RetrievalConfig(
        default_top_k=10,
        max_top_k=30,
        rerank_enabled=True,
    )
    registry = RetrievalProfileRegistry(
        {
            "course-qa": course_qa,
            "question-generation": question_generation,
        }
    )

    assert registry.names == (
        "course-qa",
        "question-generation",
    )
    assert registry.resolve("course-qa") is course_qa
    assert (
        registry.resolve("question-generation").default_top_k
        == 10
    )
    assert registry.resolve("course-qa").resolve_top_k(None) == 6
    assert (
        registry.resolve("question-generation").resolve_top_k(20)
        == 20
    )


def test_profile_registry_rejects_unknown_or_empty_profiles() -> None:
    registry = RetrievalProfileRegistry(
        {"course-qa": RetrievalConfig()}
    )

    with pytest.raises(ValidationError, match="unknown retrieval profile"):
        registry.resolve("missing")
    with pytest.raises(ValidationError, match="at least one"):
        RetrievalProfileRegistry({})
    with pytest.raises(ValidationError, match="non-empty"):
        RetrievalProfileRegistry({" ": RetrievalConfig()})
