"""Practice events: review-card ratings and own fixes, for the "Heute" plan and progress.

Revision ID: 0060_practice_events
Revises: 0059_mock_exams
"""

import sqlalchemy as sa

from alembic import op

revision = "0060_practice_events"
down_revision = "0059_mock_exams"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "practice_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum("card_review", "own_fix", name="practice_kind", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column(
            "outcome",
            sa.Enum(
                "correct", "accepted", "revealed", "wrong",
                name="practice_outcome", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("ref", sa.String(length=80), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("quality", sa.Integer(), nullable=True),
        sa.Column("hints_used", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "ref", name="uq_practice_events_user_ref"),
    )
    op.create_index("ix_practice_events_user_id", "practice_events", ["user_id"])
    op.create_index("ix_practice_events_created_at", "practice_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_practice_events_created_at", table_name="practice_events")
    op.drop_index("ix_practice_events_user_id", table_name="practice_events")
    op.drop_table("practice_events")
