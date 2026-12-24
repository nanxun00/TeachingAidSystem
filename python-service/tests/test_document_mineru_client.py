"""Tests for wrapping the official MinerU API parser."""

from pathlib import Path

import pytest

from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import DependencyUnavailableError
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
)
from app.modules.knowledge_engine.document.mineru import MinerUCloudClient


class FakeParseResult:
    def __init__(self, middle_json: dict[str, object] | None = None) -> None:
        self._middle_json = middle_json or {"pages": []}

    def to_dict(self) -> dict[str, object]:
        return self._middle_json

    def to_json(self) -> str:
        import json

        return json.dumps(self._middle_json, separators=(",", ":"))


class RecordingOfficialParser:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.paths: list[Path] = []
        self.contents: list[bytes] = []

    def parse(self, path: str) -> FakeParseResult:
        parsed_path = Path(path)
        self.paths.append(parsed_path)
        self.contents.append(parsed_path.read_bytes())
        return FakeParseResult()


class GarbledThenOcrParser(RecordingOfficialParser):
    def parse(self, path: str) -> FakeParseResult:
        parsed_path = Path(path)
        self.paths.append(parsed_path)
        self.contents.append(parsed_path.read_bytes())
        if self.kwargs.get("ocr_mode") == "ocr":
            return FakeParseResult(
                {"pages": [{"blocks": [{"content": "recovered text"}]}]}
            )
        return FakeParseResult(
            {"pages": [{"blocks": [{"content": "garbled \ufffd text"}]}]}
        )


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-mineru",
        resource_version=1,
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/lesson.pdf",
        ),
        file_name="lesson.pdf",
        mime_type="application/pdf",
    )


def test_cloud_client_uses_temporary_file_and_official_parser_options() -> None:
    parser = RecordingOfficialParser()

    def factory(**kwargs: object) -> RecordingOfficialParser:
        parser.kwargs = kwargs
        return parser

    client = MinerUCloudClient(
        api_url="https://mineru.net/api",
        api_key="test-key",
        tier="standard",
        parser_factory=factory,
    )

    artifact = client.parse(make_resource(), b"%PDF-test")

    assert parser.kwargs == {
        "api_url": "https://mineru.net/api",
        "api_key": "test-key",
        "tier": "standard",
        "ocr_mode": "auto",
        "include_images": False,
        "poll_timeout_seconds": 600.0,
    }
    assert parser.contents == [b"%PDF-test"]
    assert parser.paths[0].suffix == ".pdf"
    assert not parser.paths[0].exists()
    assert artifact.middle_json == {"pages": []}
    assert artifact.raw_json == '{"pages":[]}'


def test_cloud_client_rejects_empty_content_before_api_call() -> None:
    client = MinerUCloudClient(
        api_key="test-key",
        parser_factory=lambda **kwargs: RecordingOfficialParser(),
    )

    with pytest.raises(DocumentProcessingError) as caught:
        client.parse(make_resource(), b"")

    assert caught.value.code == "EMPTY_DOCUMENT"


def test_cloud_client_retries_pdf_with_ocr_when_text_is_garbled() -> None:
    parsers: list[RecordingOfficialParser] = []

    def factory(**kwargs: object) -> RecordingOfficialParser:
        parser = GarbledThenOcrParser()
        parser.kwargs = kwargs
        parsers.append(parser)
        return parser

    client = MinerUCloudClient(
        api_key="test-key",
        parser_factory=factory,
    )

    artifact = client.parse(make_resource(), b"%PDF-garbled")

    assert [parser.kwargs["ocr_mode"] for parser in parsers] == ["auto", "ocr"]
    assert artifact.ocr_retry_attempted is True
    assert artifact.ocr_retry_succeeded is True
    assert "recovered text" in artifact.raw_json


class CodedParser(RecordingOfficialParser):
    def __init__(self, code: str) -> None:
        super().__init__()
        self.code = code

    def parse(self, path: str) -> FakeParseResult:
        error = RuntimeError(self.code)
        error.code = self.code  # type: ignore[attr-defined]
        raise error


def test_cloud_client_maps_api_authentication_failure_to_dependency_error() -> None:
    client = MinerUCloudClient(
        api_key="invalid-key",
        parser_factory=lambda **kwargs: CodedParser("invalid_api_key"),
    )

    with pytest.raises(DependencyUnavailableError, match="MinerU"):
        client.parse(make_resource(), b"%PDF-test")


@pytest.mark.parametrize(
    ("remote_code", "expected_code"),
    [
        ("file_corrupted", "PARSE_FAILED"),
        ("file_encrypted", "ENCRYPTED_DOCUMENT"),
        ("file_type_unsupported", "UNSUPPORTED_MEDIA_TYPE"),
    ],
)
def test_cloud_client_maps_document_failures(
    remote_code: str,
    expected_code: str,
) -> None:
    client = MinerUCloudClient(
        api_key="test-key",
        parser_factory=lambda **kwargs: CodedParser(remote_code),
    )

    with pytest.raises(DocumentProcessingError) as caught:
        client.parse(make_resource(), b"%PDF-test")

    assert caught.value.code == expected_code
