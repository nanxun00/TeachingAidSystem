"""Consumer-contract tests for DocumentChunk output."""

from datetime import UTC, datetime
from io import BytesIO

from docx import Document
from pptx import Presentation

from app.contracts.resources import (
    DocumentChunk as PublicDocumentChunk,
    ObjectRef,
    ResourceRef,
)
from app.modules.knowledge_engine.document.processor import process_resource
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)


CREATED_AT = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
PPTX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "presentationml.presentation"
)
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)


def make_pptx_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="SLIDES",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.pptx",
        ),
        file_name="trees.pptx",
        mime_type=PPTX_MIME,
    )


def make_pptx() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "树"
    slide.placeholders[1].text = "树是一种非线性数据结构。"
    buffer = BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def consume_document_chunk(payload: dict[str, object]) -> PublicDocumentChunk:
    """Stands in for another module consuming the public contract."""

    return PublicDocumentChunk.model_validate(payload)


def assert_round_trip(chunk: DocumentChunk) -> DocumentChunk:
    detailed = DocumentChunk.model_validate_json(chunk.model_dump_json())
    assert detailed == chunk

    public = chunk.to_public()
    public_payload = public.model_dump(mode="json", by_alias=True)
    assert "chunkSetId" not in public_payload
    assert "chunkConfigHash" not in public_payload
    assert "sourceReference" not in public_payload
    assert consume_document_chunk(public_payload) == public
    return detailed


def test_document_chunk_round_trip_keeps_required_source_fields() -> None:
    result = process_resource(
        make_pptx_resource(),
        make_pptx(),
        created_at=CREATED_AT,
    )
    chunk = result.chunks[0]

    consumed = assert_round_trip(chunk)

    assert consumed.model_dump(mode="json", by_alias=True)["resourceVersion"] == "03"
    assert consumed.content == "树是一种非线性数据结构。"
    assert consumed.content_hash.startswith("sha256:")
    assert consumed.source_locator.slide_start == 1
    assert consumed.source_locator.slide_end == 1
    assert consumed.source_locator.page_start is None
    assert consumed.chunk_set_id == result.chunk_set.chunk_set_id
    assert consumed.chunk_config_hash == result.chunk_set.chunk_config_hash
    assert consumed.source_reference.resource_id == "resource-dsa"

    chunk_set = DocumentChunkSet.model_validate_json(
        result.chunk_set.model_dump_json()
    )
    assert chunk_set == result.chunk_set
    assert chunk_set.status == "READY"


def test_text_chunk_round_trip_keeps_section_and_paragraph_source() -> None:
    resource = ResourceRef(
        resource_id="resource-text",
        resource_version=3,
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
        ),
        file_name="trees.md",
        mime_type="text/markdown",
    )
    result = process_resource(
        resource,
        "# 数据结构\n## 树\n树是一种非线性结构。".encode(),
        created_at=CREATED_AT,
    )

    consumed = assert_round_trip(result.chunks[0])

    assert consumed.section_path == ["数据结构", "树"]
    assert consumed.source_locator.paragraph_index == 2
    assert consumed.source_locator.bounding_box is None
    assert consumed.metadata == {"sourceBlockKind": "paragraph"}


def test_docx_table_chunk_round_trip_keeps_table_source() -> None:
    document = Document()
    document.add_heading("数据结构", level=1)
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "二叉树"
    table.cell(0, 1).text = "最多两个子节点"
    buffer = BytesIO()
    document.save(buffer)
    resource = ResourceRef(
        resource_id="resource-docx",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.docx",
        ),
        file_name="trees.docx",
        mime_type=DOCX_MIME,
    )
    result = process_resource(
        resource,
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    consumed = assert_round_trip(result.chunks[0])

    assert consumed.section_path == ["数据结构"]
    assert consumed.source_locator.paragraph_index == 1
    assert consumed.metadata == {
        "sourceBlockKind": "table",
        "tableIndex": 0,
        "tableRowIndex": 0,
    }
    assert consumed.source_locator.bounding_box is None
