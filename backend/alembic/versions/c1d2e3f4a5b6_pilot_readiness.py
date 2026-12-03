"""Pilot readiness (issue #109): question templates with a per-attempt seed.

Additive only, and safe on the live database:

- assignment_templates: one row per question template written in code
  (modules/assignments/templates), holding its review status. The importer
  (scripts/import_assignments.py) fills it after `alembic upgrade head`.
- assignment_attempts.seed: nullable. Questions made from a template are
  rebuilt from it for marking and for the results page. Existing attempts
  keep a null seed; they only ever served stored pool questions, which stay
  in assignment_questions, so their results read exactly as before.

Revision ID: c1d2e3f4a5b6
Revises: b0c1d2e3f4a5
"""

import sqlalchemy as sa
from alembic import op

revision = "c1d2e3f4a5b6"
down_revision = "b0c1d2e3f4a5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assignment_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("template_id", sa.String(length=120), nullable=False),
        sa.Column("lesson_id", sa.Integer(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("difficulty", sa.String(length=10), nullable=False),
        sa.Column("review_status", sa.String(length=20), nullable=False, server_default="pending_review"),
        sa.Column("reviewed_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_assignment_templates_template_id", "assignment_templates", ["template_id"], unique=True)
    op.create_index("ix_assignment_templates_lesson_id", "assignment_templates", ["lesson_id"])

    op.add_column("assignment_attempts", sa.Column("seed", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("assignment_attempts", "seed")
    op.drop_table("assignment_templates")
