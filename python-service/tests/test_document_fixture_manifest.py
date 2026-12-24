"""Acceptance tests for fixed synthetic Document binary fixtures."""

import base64
import hashlib
import io
import json
from pathlib import Path
import struct

import pytest
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.mineru import MinerUCloudClient


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "documents"
MANIFEST = FIXTURE_ROOT / "fixture_manifest.json"


def load_fixture(name: str) -> bytes:
    return base64.b64decode(
        (FIXTURE_ROOT / name).read_bytes().strip(),
        validate=True,
    )


class RecordingParser:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.paths: list[Path] = []
        self.contents: list[bytes] = []

    def parse(self, path: str):
        parsed_path = Path(path)
        self.paths.append(parsed_path)
        self.contents.append(parsed_path.read_bytes())

        class Result:
            def to_dict(self):
                return {"pages": []}

            def to_json(self):
                return '{"pages":[]}'

        return Result()


def test_fixture_manifest_matches_fixed_payloads() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert set(manifest) == {
        "synthetic_single_page.pdf.b64",
        "synthetic_two_pixel.png.b64",
        "corrupt_synthetic.pdf.b64",
    }

    for name, metadata in manifest.items():
        payload = load_fixture(name)
        assert len(payload) == metadata["size"]
        assert hashlib.sha256(payload).hexdigest() == metadata["sha256"]

    pdf = load_fixture("synthetic_single_page.pdf.b64")
    assert pdf.startswith(b"%PDF-")
    assert len(PdfReader(io.BytesIO(pdf)).pages) == 1

    png = load_fixture("synthetic_two_pixel.png.b64")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", png[16:24])
    assert (width, height) == (2, 2)

    corrupt = load_fixture("corrupt_synthetic.pdf.b64")
    assert corrupt.startswith(b"%PDF-")
    with pytest.raises(PdfReadError):
        PdfReader(io.BytesIO(corrupt))


@pytest.mark.parametrize(
    ("fixture_name", "mime_type", "suffix"),
    [
        (
            "synthetic_single_page.pdf.b64",
            "application/pdf",
            ".pdf",
        ),
        (
            "synthetic_two_pixel.png.b64",
            "image/png",
            ".png",
        ),
    ],
)
def test_fixed_binary_reaches_mineru_boundary_with_expected_extension(
    fixture_name: str,
    mime_type: str,
    suffix: str,
) -> None:
    payload = load_fixture(fixture_name)
    parser = RecordingParser()
    client = MinerUCloudClient(
        api_key="test-key",
        parser_factory=lambda **kwargs: parser,
    )
    resource = ResourceRef(
        resource_id="fixture-resource",
        resource_version="01",
        course_id="course-fixture",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="fixture-bucket",
            object_key=f"fixture{suffix}",
        ),
        file_name=f"fixture{suffix}",
        mime_type=mime_type,
    )

    client.parse(resource, payload)

    assert parser.contents == [payload]
    assert parser.paths[0].suffix == suffix
    assert not parser.paths[0].exists()
