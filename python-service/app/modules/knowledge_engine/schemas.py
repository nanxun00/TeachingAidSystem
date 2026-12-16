"""Knowledge Engine module contracts that extend the stable public DTOs.

The models in this module are owned by the Document and Retrieval modules.
They are returned by the detailed Knowledge Engine Service methods and do not
change the shared DTOs in ``app.contracts.resources``.
"""

from typing import Literal, Self

from pydantic import Field, model_validator

from app.contracts.common import Contract, Identifier, PositiveInt, UTCTimestamp
from app.contracts.resources import (
    DocumentChunk as PublicDocumentChunk,
    RetrievalEvidence as PublicRetrievalEvidence,
    RetrievalResult as PublicRetrievalResult,
    ResourceVersion,
    SourceLocator,
    VersionedResource,
)


class SourceReference(Contract):
    """A trace from an A-owned Chunk/Evidence to its resource and location."""

    resource_id: Identifier
    resource_version: ResourceVersion
    course_id: Identifier
    chapter_id: Identifier | None = None
    source_locator: SourceLocator


def _derive_source_reference(
    *,
    resource_id: str,
    resource_version: ResourceVersion,
    course_id: str,
    chapter_id: str | None,
    source_locator: SourceLocator,
    supplied: SourceReference | None,
) -> SourceReference:
    expected = SourceReference(
        resource_id=resource_id,
        resource_version=resource_version,
        course_id=course_id,
        chapter_id=chapter_id,
        source_locator=source_locator,
    )
    if supplied is not None and supplied != expected:
        raise ValueError("source reference does not match chunk identity")
    return expected


def _fill_source_reference(data: object) -> object:
    if not isinstance(data, dict):
        return data
    if "source_reference" in data or "sourceReference" in data:
        return data

    def pick(name: str, alias: str) -> object:
        return data[name] if name in data else data[alias]

    values = dict(data)
    values["source_reference"] = SourceReference(
        resource_id=pick("resource_id", "resourceId"),
        resource_version=pick("resource_version", "resourceVersion"),
        course_id=pick("course_id", "courseId"),
        chapter_id=data.get("chapter_id", data.get("chapterId")),
        source_locator=pick("source_locator", "sourceLocator"),
    )
    return values


class DocumentChunkSet(VersionedResource):
    """A versioned set of chunks produced from one document."""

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


class DocumentChunk(PublicDocumentChunk):
    """A public DocumentChunk plus A-owned version and source extensions."""

    chunk_set_id: Identifier
    chunk_config_hash: Identifier
    source_reference: SourceReference

    @model_validator(mode="before")
    @classmethod
    def fill_source_reference(cls, data: object) -> object:
        return _fill_source_reference(data)

    @model_validator(mode="after")
    def validate_source_reference(self) -> Self:
        self.source_reference = _derive_source_reference(
            resource_id=self.resource_id,
            resource_version=self.resource_version,
            course_id=self.course_id,
            chapter_id=self.chapter_id,
            source_locator=self.source_locator,
            supplied=self.source_reference,
        )
        return self

    def to_public(self) -> PublicDocumentChunk:
        """Return the unchanged cross-module DocumentChunk DTO."""

        return PublicDocumentChunk(
            **self.model_dump(
                mode="python",
                by_alias=False,
                exclude={
                    "chunk_set_id",
                    "chunk_config_hash",
                    "source_reference",
                },
            )
        )


class RetrievalChannelHit(Contract):
    """The original rank and score produced by one retrieval channel."""

    channel: Literal["bm25", "dense"]
    score: float | None = None
    rank: PositiveInt


class RetrievalFilters(Contract):
    """Optional retrieval filters evaluated after authorization."""

    resource_ids: list[Identifier] | None = None
    chapter_ids: list[Identifier] | None = None
    document_ids: list[Identifier] | None = None
    chunk_set_ids: list[Identifier] | None = None

    def allows(self, chunk: DocumentChunk) -> bool:
        dimensions = (
            (self.resource_ids, chunk.resource_id),
            (self.chapter_ids, chunk.chapter_id),
            (self.document_ids, chunk.document_id),
            (self.chunk_set_ids, chunk.chunk_set_id),
        )
        for allowed, actual in dimensions:
            if allowed is None:
                continue
            if not allowed or actual not in allowed:
                return False
        return True


class RetrievalEvidence(PublicRetrievalEvidence):
    """A public RetrievalEvidence plus A-owned retrieval provenance."""

    course_id: Identifier
    chapter_id: Identifier | None = None
    source_reference: SourceReference
    chunk_set_id: Identifier
    section_path: list[str] | None = None
    channel_hits: list[RetrievalChannelHit] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def fill_source_reference(cls, data: object) -> object:
        return _fill_source_reference(data)

    @model_validator(mode="after")
    def validate_source_reference(self) -> Self:
        self.source_reference = _derive_source_reference(
            resource_id=self.resource_id,
            resource_version=self.resource_version,
            course_id=self.course_id,
            chapter_id=self.chapter_id,
            source_locator=self.source_locator,
            supplied=self.source_reference,
        )
        channels = [hit.channel for hit in self.channel_hits]
        if len(channels) != len(set(channels)):
            raise ValueError("channel hits must contain each channel once")
        return self

    def to_public(self) -> PublicRetrievalEvidence:
        """Return the unchanged cross-module RetrievalEvidence DTO."""

        return PublicRetrievalEvidence(
            **self.model_dump(
                mode="python",
                by_alias=False,
                exclude={
                    "course_id",
                    "chapter_id",
                    "source_reference",
                    "chunk_set_id",
                    "section_path",
                    "channel_hits",
                },
            )
        )


class DetailedRetrievalResult(PublicRetrievalResult):
    """A RetrievalResult whose evidence includes A-owned provenance."""

    evidences: list[RetrievalEvidence]

    def to_public_result(self) -> PublicRetrievalResult:
        """Return the unchanged cross-module RetrievalResult DTO."""

        return PublicRetrievalResult(
            query=self.query,
            course_id=self.course_id,
            evidences=[evidence.to_public() for evidence in self.evidences],
            strategy=self.strategy,
            index_version=self.index_version,
            embedding_model_version=self.embedding_model_version,
            duration_ms=self.duration_ms,
            warnings=list(self.warnings),
        )
