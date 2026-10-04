"""Store B1 practice rounds server-side instead of only in browser storage.

Revision ID: 0053_mira_exam_sessions
Revises: 0052_mira_learning_evidence
"""

import sqlalchemy as sa

from alembic import op

revision = "0053_mira_exam_sessions"
down_revision = "0052_mira_learning_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mira_exam_sessions",
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=True),
        sa.Column("teil", sa.Integer(), nullable=False),
        sa.Column(
            "mode",
            sa.Enum(
                "partner",
                "teacher",
                name="mira_exam_session_mode",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("guided", sa.Boolean(), nullable=False),
        sa.Column("legacy", sa.Boolean(), nullable=False),
        sa.Column("topic_id", sa.String(length=100), nullable=True),
        sa.Column("topic_title", sa.String(length=255), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "running",
                "ended",
                "interrupted",
                "evaluated",
                "archived",
                name="mira_exam_session_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("report_id", sa.String(length=64), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("turns_json", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mira_exam_sessions_user_id", "mira_exam_sessions", ["user_id"])
    op.create_index("ix_mira_exam_sessions_teil", "mira_exam_sessions", ["teil"])
    op.create_index("ix_mira_exam_sessions_started_at", "mira_exam_sessions", ["started_at"])


def downgrade() -> None:
    op.drop_index("ix_mira_exam_sessions_started_at", table_name="mira_exam_sessions")
    op.drop_index("ix_mira_exam_sessions_teil", table_name="mira_exam_sessions")
    op.drop_index("ix_mira_exam_sessions_user_id", table_name="mira_exam_sessions")
    op.drop_table("mira_exam_sessions")
