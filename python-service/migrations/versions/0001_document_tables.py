"""Create durable Document, Chunk Set, Chunk, and artifact tables."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_document_tables"
down_revision = None
branch_labels = None
depends_on = None

JSON_TYPE = sa.JSON().with_variant(
    postgresql.JSONB(astext_type=sa.Text()),
    "postgresql",
)


def upgrade() -> None:
    op.create_table(
        "document_records",
        sa.Column("tenant_id", sa.String(128), primary_key=True),
        sa.Column("document_id", sa.String(128), primary_key=True),
        sa.Column("resource_id", sa.String(128), nullable=False),
        sa.Column("resource_version_kind", sa.String(8), nullable=False),
        sa.Column("resource_version_value", sa.Text(), nullable=False),
        sa.Column("course_id", sa.String(128), nullable=False),
        sa.Column("parser_name", sa.String(128), nullable=False),
        sa.Column("parser_version", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("sections_json", JSON_TYPE, nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("slide_count", sa.Integer(), nullable=True),
        sa.Column("transcript_ref_json", JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "tenant_id",
            "resource_id",
            "resource_version_kind",
            "resource_version_value",
            name="uq_document_resource_version",
        ),
    )
    op.create_table(
        "document_artifacts",
        sa.Column("tenant_id", sa.String(128), primary_key=True),
        sa.Column("document_id", sa.String(128), primary_key=True),
        sa.Column("raw_artifact_json", sa.Text(), nullable=True),
        sa.Column("cleaning_report_json", JSON_TYPE, nullable=True),
        sa.ForeignKeyConstraint(
            ("tenant_id", "document_id"),
            ("document_records.tenant_id", "document_records.document_id"),
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "document_chunk_sets",
        sa.Column("tenant_id", sa.String(128), primary_key=True),
        sa.Column("chunk_set_id", sa.String(128), primary_key=True),
        sa.Column("document_id", sa.String(128), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=False),
        sa.Column("resource_version_kind", sa.String(8), nullable=False),
        sa.Column("resource_version_value", sa.Text(), nullable=False),
        sa.Column("course_id", sa.String(128), nullable=False),
        sa.Column("chunker_name", sa.String(128), nullable=False),
        sa.Column("chunker_version", sa.String(128), nullable=False),
        sa.Column("chunk_config_hash", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ("tenant_id", "document_id"),
            ("document_records.tenant_id", "document_records.document_id"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "document_id",
            "chunk_config_hash",
            name="uq_document_chunk_config",
        ),
    )
    op.create_index(
        "uq_document_active_chunk_set",
        "document_chunk_sets",
        ["tenant_id", "document_id"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
        sqlite_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_table(
        "document_chunks",
        sa.Column("tenant_id", sa.String(128), primary_key=True),
        sa.Column("chunk_id", sa.String(128), primary_key=True),
        sa.Column("chunk_set_id", sa.String(128), nullable=False),
        sa.Column("chunk_config_hash", sa.String(128), nullable=False),
        sa.Column("document_id", sa.String(128), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=False),
        sa.Column("resource_version_kind", sa.String(8), nullable=False),
        sa.Column("resource_version_value", sa.Text(), nullable=False),
        sa.Column("course_id", sa.String(128), nullable=False),
        sa.Column("chapter_id", sa.String(128), nullable=True),
        sa.Column("parent_chunk_id", sa.String(128), nullable=True),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(128), nullable=False),
        sa.Column("section_path_json", JSON_TYPE, nullable=True),
        sa.Column("source_locator_json", JSON_TYPE, nullable=False),
        sa.Column("chunker_name", sa.String(128), nullable=False),
        sa.Column("chunker_version", sa.String(128), nullable=False),
        sa.Column("metadata_json", JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ("tenant_id", "chunk_set_id"),
            (
                "document_chunk_sets.tenant_id",
                "document_chunk_sets.chunk_set_id",
            ),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "chunk_set_id",
            "chunk_index",
            name="uq_chunk_set_index",
        ),
    )


def downgrade() -> None:
    op.drop_table("document_chunks")
    op.drop_index(
        "uq_document_active_chunk_set",
        table_name="document_chunk_sets",
    )
    op.drop_table("document_chunk_sets")
    op.drop_table("document_artifacts")
    op.drop_table("document_records")
