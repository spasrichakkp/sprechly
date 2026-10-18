"""Satzmaschine: cached sentence analyses (satz_analyses).

Revision ID: 0057_satz_analyses
Revises: 0056_invite_only_accounts
"""

import sqlalchemy as sa

from alembic import op

revision = "0057_satz_analyses"
down_revision = "0056_invite_only_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "satz_analyses",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text_hash", sa.String(64), nullable=False),
        sa.Column("sentence_text", sa.Text(), nullable=False),
        sa.Column("analysis_json", sa.Text(), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("user_id", "text_hash", name="uq_satz_analyses_user_hash"),
    )
    op.create_index("ix_satz_analyses_user_id", "satz_analyses", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_satz_analyses_user_id", table_name="satz_analyses")
    op.drop_table("satz_analyses")
