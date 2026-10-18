"""Exam level (B1/B2) for the training goal, practice rounds and reports.

Revision ID: 0054_mira_exam_level
Revises: 0053_mira_exam_sessions
"""

import sqlalchemy as sa

from alembic import op

revision = "0054_mira_exam_level"
down_revision = "0053_mira_exam_sessions"
branch_labels = None
depends_on = None

_TABLES = (
    ("mira_teacher_configs", "exam_level"),
    ("mira_exam_sessions", "level"),
    ("mira_exam_attempts", "level"),
)


def upgrade() -> None:
    for table, column in _TABLES:
        op.add_column(table, sa.Column(column, sa.String(length=2), nullable=True))


def downgrade() -> None:
    for table, column in reversed(_TABLES):
        op.drop_column(table, column)
