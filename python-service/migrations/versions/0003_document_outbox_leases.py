"""Add claim and lease fields to Document task outbox messages."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0003_document_outbox_leases"
down_revision = "0002_document_tasks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "document_task_outbox",
        sa.Column("claim_token", sa.String(128), nullable=True),
    )
    op.add_column(
        "document_task_outbox",
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "document_task_outbox",
        sa.Column(
            "lease_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "document_task_outbox",
        sa.Column("last_error", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("document_task_outbox", "last_error")
    op.drop_column("document_task_outbox", "lease_expires_at")
    op.drop_column("document_task_outbox", "claimed_at")
    op.drop_column("document_task_outbox", "claim_token")
