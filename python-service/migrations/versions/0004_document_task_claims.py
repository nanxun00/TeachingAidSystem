"""Add atomic claim and lease fields to Document ingestion tasks."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0004_document_task_claims"
down_revision = "0003_document_outbox_leases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "document_ingestion_tasks",
        sa.Column("claim_token", sa.String(128), nullable=True),
    )
    op.add_column(
        "document_ingestion_tasks",
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "document_ingestion_tasks",
        sa.Column(
            "lease_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("document_ingestion_tasks", "lease_expires_at")
    op.drop_column("document_ingestion_tasks", "claimed_at")
    op.drop_column("document_ingestion_tasks", "claim_token")
