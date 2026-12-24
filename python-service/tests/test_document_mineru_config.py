"""Tests for validated MinerU settings and secret handling."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.knowledge_engine.document.mineru import build_mineru_registry


def test_mineru_settings_hide_api_key_in_serialization() -> None:
    settings = Settings(
        _env_file=None,
        mineru_api_key="test-secret",
        mineru_tier="standard",
    )

    assert settings.mineru_api_url.host == "mineru.net"
    assert settings.mineru_api_key is not None
    assert settings.mineru_api_key.get_secret_value() == "test-secret"
    assert "test-secret" not in settings.model_dump_json()


def test_mineru_settings_reject_invalid_tier() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, mineru_tier="invalid")


class FakeOfficialParser:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs


def test_build_mineru_registry_supports_document_and_image_formats() -> None:
    settings = Settings(
        _env_file=None,
        mineru_api_key="test-secret",
        mineru_tier="standard",
    )

    registry = build_mineru_registry(
        settings,
        parser_factory=FakeOfficialParser,
    )

    assert registry.resolve("application/pdf").parser_name == "mineru"
    assert (
        registry.resolve(
            "application/vnd.openxmlformats-officedocument."
            "presentationml.presentation"
        ).parser_name
        == "mineru"
    )
    assert registry.resolve("image/png").parser_name == "mineru"


def test_build_mineru_registry_requires_api_key() -> None:
    settings = Settings(_env_file=None, mineru_api_key=None)

    with pytest.raises(ValueError, match="MINERU_API_KEY"):
        build_mineru_registry(settings, parser_factory=FakeOfficialParser)
