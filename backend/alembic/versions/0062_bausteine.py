"""Bausteine: the review schedule of each chunk and the times it was said unprompted.

Revision ID: 0062_bausteine
Revises: 0061_oral_exams
"""

import sqlalchemy as sa

from alembic import op

revision = "0062_bausteine"
down_revision = "0061_oral_exams"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "brick_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("chunk_id", sa.String(length=60), nullable=False),
        sa.Column("reviews", sa.Integer(), nullable=False),
        sa.Column("lapses", sa.Integer(), nullable=False),
        sa.Column("repetitions", sa.Integer(), nullable=False),
        sa.Column("interval", sa.Integer(), nullable=False),
        sa.Column("ease_factor", sa.Float(), nullable=False),
        sa.Column("next_review", sa.Date(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "chunk_id", name="uq_brick_progress_user_chunk"),
    )
    op.create_index("ix_brick_progress_user_id", "brick_progress", ["user_id"])
    op.create_table(
        "brick_spoken_uses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("chunk_id", sa.String(length=60), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("turn_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "chunk_id", "conversation_id", "turn_id", name="uq_brick_spoken_uses_turn"),
    )
    op.create_index("ix_brick_spoken_uses_user_id", "brick_spoken_uses", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_brick_spoken_uses_user_id", table_name="brick_spoken_uses")
    op.drop_table("brick_spoken_uses")
    op.drop_index("ix_brick_progress_user_id", table_name="brick_progress")
    op.drop_table("brick_progress")
