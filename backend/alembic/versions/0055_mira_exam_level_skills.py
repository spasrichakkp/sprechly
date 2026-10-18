"""Level skill profile (B1/B2 grammar, vocabulary, discourse) on exam reports.

Revision ID: 0055_mira_exam_level_skills
Revises: 0054_mira_exam_level
"""

import sqlalchemy as sa

from alembic import op

revision = "0055_mira_exam_level_skills"
down_revision = "0054_mira_exam_level"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("mira_exam_attempts", sa.Column("level_skills_json", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("mira_exam_attempts", "level_skills_json")
