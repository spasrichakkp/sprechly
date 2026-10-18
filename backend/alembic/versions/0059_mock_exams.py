"""Modelltest: generated written telc papers and their Teile.

Revision ID: 0059_mock_exams
Revises: 0058_learner_openrouter_key
"""

import sqlalchemy as sa

from alembic import op

revision = "0059_mock_exams"
down_revision = "0058_learner_openrouter_key"
branch_labels = None
depends_on = None

SECTIONS = (
    "lesen_1", "lesen_2", "lesen_3", "sprachbausteine_1", "sprachbausteine_2",
    "hoeren_1", "hoeren_2", "hoeren_3", "schreiben",
)


def upgrade() -> None:
    op.create_table(
        "mock_exam_papers",
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("level", sa.String(length=2), nullable=False),
        sa.Column(
            "mode",
            sa.Enum("full", "practice", name="mock_exam_mode", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum("open", "scored", name="mock_exam_status", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column("total_score", sa.Float(), nullable=True),
        sa.Column("passed", sa.Boolean(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mock_exam_papers_user_id", "mock_exam_papers", ["user_id"])
    op.create_index("ix_mock_exam_papers_started_at", "mock_exam_papers", ["started_at"])

    op.create_table(
        "mock_exam_sections",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("paper_id", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "section",
            sa.Enum(*SECTIONS, name="mock_exam_section", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("theme", sa.String(length=120), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending", "ready", "scored",
                name="mock_exam_section_status", native_enum=False, create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("content_json", sa.Text(), nullable=True),
        sa.Column("answers_json", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("plays_json", sa.Text(), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("report_json", sa.Text(), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("scored_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["paper_id"], ["mock_exam_papers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("paper_id", "section", name="uq_mock_exam_sections_paper_section"),
    )
    op.create_index("ix_mock_exam_sections_paper_id", "mock_exam_sections", ["paper_id"])
    op.create_index("ix_mock_exam_sections_user_id", "mock_exam_sections", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_mock_exam_sections_user_id", table_name="mock_exam_sections")
    op.drop_index("ix_mock_exam_sections_paper_id", table_name="mock_exam_sections")
    op.drop_table("mock_exam_sections")
    op.drop_index("ix_mock_exam_papers_started_at", table_name="mock_exam_papers")
    op.drop_index("ix_mock_exam_papers_user_id", table_name="mock_exam_papers")
    op.drop_table("mock_exam_papers")
