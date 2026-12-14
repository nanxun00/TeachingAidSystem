"""Create durable Document ingestion tasks and outbox messages."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0002_document_tasks"
down_revision = "0001_document_tables"
branch_labels = None
depends_on = None

JSON_TYPE = sa.JSON().with_variant(
    postgresql.JSONB(astext_type=sa.Text()),
    "postgresql",
)


def upgrade() -> None:
    op.add_column(
        "document_records",
        sa.Column(
            "lifecycle_status",
            sa.String(16),
            nullable=False,
            server_default="ACTIVE",
        ),
    )
    op.create_table(
        "document_ingestion_tasks",
        sa.Column("task_id", sa.String(128), primary_key=True),
        sa.Column("task_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("owner_user_id", sa.String(128), nullable=False),
        sa.Column("tenant_id", sa.String(128), nullable=False),
        sa.Column("resource_ref_json", JSON_TYPE, nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=True),
        sa.Column("current_stage", sa.String(128), nullable=True),
        sa.Column("result_ref", sa.String(128), nullable=True),
        sa.Column("error_json", JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id",
            "owner_user_id",
            "idempotency_key",
            name="uq_document_task_idempotency",
        ),
    )
    op.create_index(
        "ix_document_tasks_status",
        "document_ingestion_tasks",
        ["status", "updated_at"],
    )
    op.create_table(
        "document_task_outbox",
        sa.Column("outbox_id", sa.String(128), primary_key=True),
        sa.Column("task_id", sa.String(128), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("payload_json", JSON_TYPE, nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "task_id",
            "event_type",
            name="uq_document_task_outbox_event",
        ),
    )
    op.create_index(
        "ix_document_task_outbox_pending",
        "document_task_outbox",
        ["published_at", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_task_outbox_pending",
        table_name="document_task_outbox",
    )
    op.drop_table("document_task_outbox")
    op.drop_index(
        "ix_document_tasks_status",
        table_name="document_ingestion_tasks",
    )
    op.drop_table("document_ingestion_tasks")
    op.drop_column("document_records", "lifecycle_status")
