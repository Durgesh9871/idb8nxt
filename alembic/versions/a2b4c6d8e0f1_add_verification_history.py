"""add verification history

Revision ID: a2b4c6d8e0f1
Revises: f5390ddd4428
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a2b4c6d8e0f1"
down_revision: Union[str, Sequence[str], None] = "f5390ddd4428"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "verification_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("guest_session_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("document_title", sa.String(length=255), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("overall_verdict", sa.String(length=30), nullable=False),
        sa.Column("support_score", sa.Float(), nullable=False),
        sa.Column("total_claims", sa.Integer(), nullable=False),
        sa.Column(
            "verdict_counts",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "result_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "overall_verdict IN ('SUPPORTED', 'PARTIALLY_SUPPORTED', 'NEEDS_REVIEW', 'NO_CLAIMS')",
            name="ck_verification_runs_overall_verdict",
        ),
        sa.CheckConstraint(
            "support_score >= 0 AND support_score <= 1",
            name="ck_verification_runs_support_score",
        ),
        sa.CheckConstraint(
            "total_claims >= 0",
            name="ck_verification_runs_total_claims",
        ),
        sa.ForeignKeyConstraint(
            ["guest_session_id"],
            ["guest_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_verification_runs_guest_created_at",
        "verification_runs",
        ["guest_session_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_verification_runs_document_id"),
        "verification_runs",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_verification_runs_overall_verdict"),
        "verification_runs",
        ["overall_verdict"],
        unique=False,
    )
    op.create_index(
        op.f("ix_verification_runs_created_at"),
        "verification_runs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_verification_runs_created_at"), table_name="verification_runs")
    op.drop_index(op.f("ix_verification_runs_overall_verdict"), table_name="verification_runs")
    op.drop_index(op.f("ix_verification_runs_document_id"), table_name="verification_runs")
    op.drop_index("ix_verification_runs_guest_created_at", table_name="verification_runs")
    op.drop_table("verification_runs")
