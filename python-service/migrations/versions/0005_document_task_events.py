"""Add durable ordered Document task events for replay and SSE."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0005_document_task_events"
down_revision = "0004_document_task_claims"
branch_labels = None
depends_on = None

JSON_TYPE = sa.JSON().with_variant(
    postgresql.JSONB(astext_type=sa.Text()),
    "postgresql",
)


def upgrade() -> None:
    op.create_table(
        "document_task_events",
        sa.Column("event_id", sa.String(128), primary_key=True),
        sa.Column("task_id", sa.String(128), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("stage", sa.String(128), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("payload_json", JSON_TYPE, nullable=False),
        sa.UniqueConstraint(
            "task_id",
            "sequence",
            name="uq_document_task_event_sequence",
        ),
    )
    op.create_index(
        "ix_document_task_events_task_sequence",
        "document_task_events",
        ["task_id", "sequence"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_task_events_task_sequence",
        table_name="document_task_events",
    )
    op.drop_table("document_task_events")
