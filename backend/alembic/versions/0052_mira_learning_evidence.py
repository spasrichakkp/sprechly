"""Track evidence behind B1 learning-target mastery.

Revision ID: 0052_mira_learning_evidence
Revises: 0051_conversation_speech_pause
"""

import sqlalchemy as sa

from alembic import op

revision = "0052_mira_learning_evidence"
down_revision = "0051_conversation_speech_pause"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mira_mistake_evidence",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("attempt_id", sa.String(length=100), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "target_opened",
                "coached_repeat",
                "correct_use",
                "error_returned",
                name="mira_learning_evidence_kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("teil", sa.Integer(), nullable=False),
        sa.Column("topic_title", sa.String(length=255), nullable=False),
        sa.Column("turn_index", sa.Integer(), nullable=True),
        sa.Column("evidence_quote", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["target_id"], ["mira_mistakes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "target_id", "attempt_id", name="uq_mira_mistake_evidence_attempt"
        ),
    )
    op.create_index(
        "ix_mira_mistake_evidence_target_id", "mira_mistake_evidence", ["target_id"]
    )
    op.create_index(
        "ix_mira_mistake_evidence_attempt_id", "mira_mistake_evidence", ["attempt_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_mira_mistake_evidence_attempt_id", table_name="mira_mistake_evidence")
    op.drop_index("ix_mira_mistake_evidence_target_id", table_name="mira_mistake_evidence")
    op.drop_table("mira_mistake_evidence")
