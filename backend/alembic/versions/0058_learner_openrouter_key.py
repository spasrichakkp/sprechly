"""Each account's own OpenRouter key, encrypted (users.openrouter_key_encrypted).

Revision ID: 0058_learner_openrouter_key
Revises: 0057_satz_analyses
"""

import sqlalchemy as sa

from alembic import op

revision = "0058_learner_openrouter_key"
down_revision = "0057_satz_analyses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("openrouter_key_encrypted", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "openrouter_key_encrypted")
