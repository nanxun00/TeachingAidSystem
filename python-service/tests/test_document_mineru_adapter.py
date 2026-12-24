"""Tests for converting MinerU Middle JSON into Document content."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.mineru import (
    MinerUAdapter,
    MinerUParsedArtifact,
)
from app.modules.knowledge_engine.document.parser import ParserRegistry
from app.modules.knowledge_engine.document.processor import process_resource
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 7, 9, 40, tzinfo=UTC)
FIXTURE = Path(__file__).parent / "fixtures" / "documents" / "mineru_text_two_pages.json"
FIXTURE_DIR = Path(__file__).parent / "fixtures" / "documents"


class StaticMinerUClient:
    def __init__(self, artifact: MinerUParsedArtifact) -> None:
        self.artifact = artifact

    def parse(
        self,
        resource: ResourceRef,
        content: bytes,
    ) -> MinerUParsedArtifact:
        return self.artifact


class AllowAllPolicy:
    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        return None

    async def ensure_can_read(
        self,
        principal: VerifiedUserContext,
        document: object,
    ) -> None:
        return None


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-1",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-1",
        session_id=None,
    )


def make_resource(
    file_name: str = "lecture.pdf",
    mime_type: str = "application/pdf",
) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-mineru",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{file_name}",
        ),
        file_name=file_name,
        mime_type=mime_type,
    )


def test_mineru_adapter_preserves_pages_blocks_and_bboxes() -> None:
    raw_json = FIXTURE.read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))

    parsed = adapter.parse(make_resource(), b"pdf bytes")

    assert parsed.page_count == 2
    assert parsed.title == "lecture"
    assert [paragraph.text for paragraph in parsed.paragraphs] == [
        "MinerU smoke test page 1",
        "Data structures: trees have nodes and edges.",
        "MinerU smoke test page 2",
        "Data structures: trees have nodes and edges.",
    ]
    assert [paragraph.paragraph_index for paragraph in parsed.paragraphs] == [
        0,
        1,
        2,
        3,
    ]
    assert [paragraph.page_index for paragraph in parsed.paragraphs] == [1, 1, 2, 2]
    assert parsed.paragraphs[0].source_metadata == (
        ("mineruBlockIndex", 0),
        ("mineruBlockType", "text"),
        ("mineruBoundingBox", [0.117, 0.085, 0.359, 0.102]),
    )
    assert parsed.raw_artifact_json == raw_json


def test_mineru_adapter_maps_headings_inline_spans_and_tables() -> None:
    middle_json = {
        "metadata": {
            "file_suffix": "pdf",
            "producer": {"name": "mineru", "version": "4.1.7"},
            "document": {"title": "ignored metadata title"},
        },
        "pages": [
            {
                "page_idx": 0,
                "blocks": [
                    {
                        "type": "doc_title",
                        "index": 0,
                        "level": 1,
                        "bbox": [0.1, 0.05, 0.5, 0.1],
                        "content": [{"type": "text", "content": "数据结构"}],
                    },
                    {
                        "type": "paragraph_title",
                        "index": 1,
                        "level": 2,
                        "bbox": [0.1, 0.12, 0.4, 0.16],
                        "content": [{"type": "text", "content": "树"}],
                    },
                    {
                        "type": "text",
                        "index": 2,
                        "bbox": [0.1, 0.18, 0.8, 0.24],
                        "content": [
                            {"type": "text", "content": "节点数量为 "},
                            {"type": "equation_inline", "content": "n"},
                            {"type": "text", "content": "，参见 "},
                            {
                                "type": "hyperlink",
                                "url": "https://example.invalid",
                                "content": [
                                    {"type": "text", "content": "定义"}
                                ],
                            },
                        ],
                    },
                    {
                        "type": "table",
                        "index": 3,
                        "bbox": [0.1, 0.3, 0.8, 0.5],
                        "content": [
                            {
                                "type": "table_body",
                                "index": 3,
                                "bbox": [0.1, 0.3, 0.8, 0.5],
                                "content": (
                                    "<table><tr><td>二叉树</td>"
                                    "<td>最多两个子节点</td></tr></table>"
                                ),
                            }
                        ],
                    },
                ],
            }
        ],
    }
    artifact = MinerUParsedArtifact(
        middle_json=middle_json,
        raw_json=__import__("json").dumps(middle_json, ensure_ascii=False),
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))

    parsed = adapter.parse(make_resource(), b"pdf bytes")

    assert parsed.title == "数据结构"
    assert [paragraph.text for paragraph in parsed.paragraphs] == [
        "节点数量为 $n$，参见 定义",
        "二叉树 最多两个子节点",
    ]
    assert parsed.paragraphs[0].section_path == ("数据结构", "树")
    assert parsed.paragraphs[1].section_path == ("数据结构", "树")
    assert parsed.paragraphs[0].source_metadata == (
        ("mineruBlockIndex", 2),
        ("mineruBlockType", "text"),
        ("mineruBoundingBox", [0.1, 0.18, 0.8, 0.24]),
    )
    assert parsed.paragraphs[1].block_kind == "table"


def test_mineru_raw_artifact_survives_document_processing() -> None:
    raw_json = FIXTURE.read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))

    result = process_resource(
        make_resource(),
        b"pdf bytes",
        created_at=CREATED_AT,
        registry=ParserRegistry(parsers=(adapter,)),
    )

    assert result.document.parser_name == "mineru"
    assert result.document.parser_version == "4.1.7"
    assert result.raw_artifact_json == raw_json
    assert result.cleaning_report.rule_version == "1.0.0"
    assert result.chunks[0].metadata["mineruTier"] == "standard"
    assert result.chunks[0].metadata["mineruParseMode"] == "txt"
    assert result.chunks[0].metadata["mineruProducerVersion"] == "4.1.7"


def test_mineru_bbox_is_exposed_in_public_source_locator() -> None:
    raw_json = FIXTURE.read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))

    result = process_resource(
        make_resource(),
        b"pdf bytes",
        created_at=CREATED_AT,
        registry=ParserRegistry(parsers=(adapter,)),
    )

    assert [
        chunk.source_locator.bounding_box for chunk in result.chunks
    ] == [
        [0.117, 0.085, 0.359, 0.102],
        [0.116, 0.12, 0.531, 0.138],
        [0.117, 0.085, 0.361, 0.102],
        [0.117, 0.12, 0.531, 0.138],
    ]
    assert result.chunks[0].metadata["mineruBoundingBox"] == [
        0.117,
        0.085,
        0.359,
        0.102,
    ]


def test_mineru_non_finite_bbox_is_not_exposed() -> None:
    middle_json = {
        "metadata": {"producer": {"version": "4.1.7"}},
        "pages": [
            {
                "page_idx": 0,
                "blocks": [
                    {
                        "type": "text",
                        "index": 0,
                        "bbox": [0.1, 0.2, float("nan"), 0.4],
                        "content": [{"type": "text", "content": "有效正文"}],
                    }
                ],
            }
        ],
    }
    artifact = MinerUParsedArtifact(
        middle_json=middle_json,
        raw_json="{}",
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))

    result = process_resource(
        make_resource(),
        b"pdf bytes",
        created_at=CREATED_AT,
        registry=ParserRegistry(parsers=(adapter,)),
    )

    assert result.chunks[0].source_locator.bounding_box is None
    assert "mineruBoundingBox" not in result.chunks[0].metadata


def test_mineru_garbled_output_is_retained_and_marked_for_review() -> None:
    raw_json = FIXTURE.read_text(encoding="utf-8")
    middle_json = {
        "metadata": {"producer": {"version": "4.1.7"}},
        "pages": [
            {
                "page_idx": 0,
                "blocks": [
                    {
                        "type": "text",
                        "index": 0,
                        "bbox": [0.1, 0.1, 0.8, 0.2],
                        "content": [
                            {"type": "text", "content": "无法识别\ufffd内容"}
                        ],
                    }
                ],
            }
        ],
    }
    artifact = MinerUParsedArtifact(
        middle_json=middle_json,
        raw_json=raw_json,
        ocr_retry_attempted=True,
        ocr_retry_succeeded=False,
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))

    result = process_resource(
        make_resource(),
        b"pdf bytes",
        created_at=CREATED_AT,
        registry=ParserRegistry(parsers=(adapter,)),
    )

    assert result.raw_artifact_json == raw_json
    assert result.chunks[0].content == "无法识别\ufffd内容"
    assert result.chunks[0].metadata["cleaningReviewRequired"] is True
    assert result.chunks[0].metadata["cleaningIssue"] == "garbled_text_after_ocr"
    assert len(result.cleaning_report.review_required) == 1


def test_document_service_accepts_injected_mineru_registry() -> None:
    raw_json = FIXTURE.read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        parser_registry=ParserRegistry(parsers=(adapter,)),
        clock=lambda: CREATED_AT,
    )

    result = asyncio.run(
        service.ingest(
            make_resource(),
            b"pdf bytes",
            principal=make_principal(),
        )
    )

    assert result.document.parser_name == "mineru"
    assert len(result.chunks) == 4
    assert result.raw_artifact_json == raw_json


@pytest.mark.parametrize(
    ("file_name", "mime_type"),
    [
        ("lecture.doc", "application/msword"),
        ("slides.ppt", "application/vnd.ms-powerpoint"),
    ],
)
def test_mineru_registry_handles_legacy_office_without_converter(
    file_name: str,
    mime_type: str,
) -> None:
    raw_json = FIXTURE.read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    adapter = MinerUAdapter(StaticMinerUClient(artifact))
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        parser_registry=ParserRegistry(parsers=(adapter,)),
        clock=lambda: CREATED_AT,
    )

    result = asyncio.run(
        service.ingest(
            make_resource(file_name=file_name, mime_type=mime_type),
            b"legacy office bytes",
            principal=make_principal(),
        )
    )

    assert result.document.parser_name == "mineru"


def test_mineru_docx_uses_first_heading_as_title_and_keeps_table() -> None:
    raw_json = (FIXTURE_DIR / "mineru_docx.json").read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    parsed = MinerUAdapter(StaticMinerUClient(artifact)).parse(
        make_resource(
            file_name="lesson.docx",
            mime_type=(
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            ),
        ),
        b"docx bytes",
    )

    assert parsed.title == "Data Structures"
    assert [paragraph.text for paragraph in parsed.paragraphs] == [
        "A binary tree has at most two children per node.",
        "Structure Rule Binary tree At most two children",
    ]
    assert parsed.paragraphs[0].section_path == (
        "Data Structures",
        "Binary Trees",
    )


def test_mineru_pptx_preserves_slide_and_speaker_note() -> None:
    raw_json = (FIXTURE_DIR / "mineru_pptx.json").read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    parsed = MinerUAdapter(StaticMinerUClient(artifact)).parse(
        make_resource(
            file_name="slides.pptx",
            mime_type=(
                "application/vnd.openxmlformats-officedocument."
                "presentationml.presentation"
            ),
        ).model_copy(update={"resource_type": "SLIDES"}),
        b"pptx bytes",
    )

    assert parsed.title == "Tree Traversal"
    assert parsed.page_count is None
    assert parsed.slide_count == 1
    assert [paragraph.slide_index for paragraph in parsed.paragraphs] == [1, 1, 1]
    assert parsed.paragraphs[-1].text == (
        "Speaker note: compare traversal orders."
    )
    assert parsed.paragraphs[-1].block_kind == "notes"


def test_mineru_image_preserves_ocr_text_page_and_bbox() -> None:
    raw_json = (FIXTURE_DIR / "mineru_image.json").read_text(encoding="utf-8")
    artifact = MinerUParsedArtifact(
        middle_json=__import__("json").loads(raw_json),
        raw_json=raw_json,
    )
    parsed = MinerUAdapter(StaticMinerUClient(artifact)).parse(
        make_resource(file_name="diagram.png", mime_type="image/png"),
        b"image bytes",
    )

    assert parsed.page_count == 1
    assert [paragraph.text for paragraph in parsed.paragraphs] == [
        "MinerU image OCRsmoke",
        "Queue follows first in first out.",
    ]
    assert parsed.paragraphs[0].page_index == 1
    assert parsed.paragraphs[0].source_metadata == (
        ("mineruBlockIndex", 0),
        ("mineruBlockType", "text"),
        ("mineruBoundingBox", [0.037, 0.163, 0.163, 0.205]),
    )
