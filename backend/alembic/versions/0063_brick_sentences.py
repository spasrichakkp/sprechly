"""Bausteine: the sentences collected as bricks.

Revision ID: 0063_brick_sentences
Revises: 0062_bausteine
"""

import sqlalchemy as sa

from alembic import op

revision = "0063_brick_sentences"
down_revision = "0062_bausteine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "brick_sentences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=10), nullable=False),
        sa.Column("text_key", sa.String(length=64), nullable=False),
        sa.Column("sentence", sa.String(length=400), nullable=False),
        sa.Column("original", sa.String(length=400), nullable=True),
        sa.Column("plates_json", sa.Text(), nullable=True),
        sa.Column("hidden", sa.Boolean(), nullable=False),
        sa.Column("said_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "text_key", name="uq_brick_sentences_user_text"),
    )
    op.create_index("ix_brick_sentences_user_id", "brick_sentences", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_brick_sentences_user_id", table_name="brick_sentences")
    op.drop_table("brick_sentences")
