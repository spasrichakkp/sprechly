"""Full oral exam simulations (warm-up and rating) and the link from their practice rounds.

Revision ID: 0061_oral_exams
Revises: 0060_practice_events
"""

import sqlalchemy as sa

from alembic import op

revision = "0061_oral_exams"
down_revision = "0060_practice_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mira_oral_exams",
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("warmup_json", sa.Text(), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mira_oral_exams_user_id", "mira_oral_exams", ["user_id"])
    op.add_column("mira_exam_sessions", sa.Column("exam_id", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("mira_exam_sessions", "exam_id")
    op.drop_index("ix_mira_oral_exams_user_id", table_name="mira_oral_exams")
    op.drop_table("mira_oral_exams")
