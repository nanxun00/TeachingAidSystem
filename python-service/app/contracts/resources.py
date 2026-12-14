"""资源、解析产物与检索证据共用的版本引用和来源定位。"""

from typing import Literal, Self

from pydantic import JsonValue, StrictInt, model_validator

from app.contracts.common import Contract, Identifier, NonNegativeInt, PositiveInt, UTCTimestamp


# 资源版本沿用 Java 的原值，例如字符串版本 "03" 必须保留前导零。
type ResourceVersion = str | StrictInt


class ObjectRef(Contract):
    bucket: Identifier
    object_key: Identifier
    # 对象存储的版本号；所属教学资源的业务版本记录在 resource_version。
    version_id: str | None = None
    checksum: str | None = None
    size_bytes: NonNegativeInt | None = None
    content_type: str | None = None


class VersionedResource(Contract):
    resource_id: Identifier
    resource_version: ResourceVersion


class ResourceRef(VersionedResource):
    course_id: Identifier
    chapter_id: Identifier | None = None
    resource_type: Literal["SYLLABUS", "SLIDES", "DOCUMENT", "VIDEO", "EXAM_REQUIREMENT"]
    object_ref: ObjectRef
    file_name: str
    mime_type: str
    checksum: str | None = None
    uploaded_at: UTCTimestamp | None = None


class SourceLocator(Contract):
    """空定位对象表示来源位置不可确定。

    ``bounding_box`` carries parser-provided ``[x1, y1, x2, y2]`` coordinates.
    MinerU currently supplies page-normalized values; formats without reliable
    geometry keep it null.
    """

    page_start: PositiveInt | None = None
    page_end: PositiveInt | None = None
    slide_start: PositiveInt | None = None
    slide_end: PositiveInt | None = None
    timestamp_start_ms: NonNegativeInt | None = None
    timestamp_end_ms: NonNegativeInt | None = None
    paragraph_index: NonNegativeInt | None = None
    bounding_box: list[float] | None = None

    @model_validator(mode="after")
    def ordered_ranges(self) -> Self:
        for start, end in (
            (self.page_start, self.page_end), (self.slide_start, self.slide_end),
            (self.timestamp_start_ms, self.timestamp_end_ms),
        ):
            if start is not None and end is not None and end < start:
                raise ValueError("source range ends before it starts")
        return self


class SourceReference(Contract):
    """A standard trace from a Chunk back to its resource and location."""

    resource_id: Identifier
    resource_version: ResourceVersion
    course_id: Identifier
    chapter_id: Identifier | None = None
    source_locator: SourceLocator


class ParsedDocument(VersionedResource):
    document_id: Identifier
    course_id: Identifier
    parser_name: str
    parser_version: str
    status: Literal["PROCESSING", "SUCCEEDED", "FAILED"]
    title: str | None = None
    sections: list[dict[str, JsonValue]]
    page_count: NonNegativeInt | None = None
    slide_count: NonNegativeInt | None = None
    transcript_ref: ObjectRef | None = None
    created_at: UTCTimestamp


# 切分与检索共用这组来源字段，使一个命中能追溯到指定版本的原文位置。
class LocatedChunk(VersionedResource):
    chunk_id: Identifier
    content: str
    source_locator: SourceLocator
    source_reference: SourceReference | None = None

    @model_validator(mode="after")
    def derive_source_reference(self) -> Self:
        course_id = getattr(self, "course_id", None)
        if course_id is None:
            return self
        expected = SourceReference(
            resource_id=self.resource_id,
            resource_version=self.resource_version,
            course_id=course_id,
            chapter_id=getattr(self, "chapter_id", None),
            source_locator=self.source_locator,
        )
        if self.source_reference is None:
            self.source_reference = expected
            return self
        if self.source_reference != expected:
            raise ValueError(
                "source reference does not match chunk identity"
            )
        return self


class DocumentChunkSet(VersionedResource):
    chunk_set_id: Identifier
    document_id: Identifier
    course_id: Identifier
    chunker_name: str
    chunker_version: str
    chunk_config_hash: Identifier
    status: Literal[
        "BUILDING",
        "INDEXING",
        "READY",
        "ACTIVE",
        "SUPERSEDED",
        "FAILED",
    ]
    created_at: UTCTimestamp
    activated_at: UTCTimestamp | None = None


class DocumentChunk(LocatedChunk):
    chunk_set_id: Identifier
    chunk_config_hash: Identifier
    document_id: Identifier
    course_id: Identifier
    chapter_id: Identifier | None = None
    parent_chunk_id: Identifier | None = None
    chunk_index: NonNegativeInt
    content_hash: str
    section_path: list[str] | None = None
    chunker_name: str
    chunker_version: str
    metadata: dict[str, JsonValue] | None = None
    created_at: UTCTimestamp


class RetrievalEvidence(LocatedChunk):
    evidence_id: Identifier
    course_id: Identifier
    chapter_id: Identifier | None = None
    retrieval_score: float | None = None
    rerank_score: float | None = None
    rank: PositiveInt
    # 同一块可被多次检索命中。此 ID 用于关联产生本次排名与分数的检索调用。
    retrieval_trace_id: Identifier


class RetrievalResult(Contract):
    query: str
    course_id: Identifier
    evidences: list[RetrievalEvidence]
    strategy: str
    index_version: str
    embedding_model_version: str | None
    duration_ms: NonNegativeInt
    warnings: list[str]
