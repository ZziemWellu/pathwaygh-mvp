"""Lesson assignments: question pools, attempts and staff unlocks (rebuild
step 2). A lesson now opens only when the one before it is passed at 70%.

Additive only: three new tables and four new columns with defaults.

Existing progress is grandfathered. Every lesson a pupil had already marked
watched before this release counts as passed (lesson_progress.grandfathered_pass
is set true for those rows here), so nobody is locked out of work they have
already done. Lessons watched after this migration have to be passed through
their assignment.

The question pools themselves (data/assignments/) are loaded by
scripts/import_assignments.py, which runs after `alembic upgrade head` on
deploy and can be re-run at any time: it matches questions by id and never
changes one a teacher has reviewed or edited.

Revision ID: b0c1d2e3f4a5
Revises: a9b0c1d2e3f4
"""

import sqlalchemy as sa
from alembic import op

revision = "b0c1d2e3f4a5"
down_revision = "a9b0c1d2e3f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("test_out_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("lesson_progress", sa.Column("grandfathered_pass", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("lesson_progress", sa.Column("last_opened_at", sa.DateTime(), nullable=True))

    # Grandfathering: see the docstring.
    op.execute(sa.text("UPDATE lesson_progress SET grandfathered_pass = :yes WHERE watched = :yes").bindparams(yes=True))

    op.create_table(
        "assignment_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("question_id", sa.String(length=80), nullable=False),
        sa.Column("lesson_id", sa.Integer(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=True),
        sa.Column("correct_index", sa.Integer(), nullable=True),
        sa.Column("answer", sa.Float(), nullable=True),
        sa.Column("tolerance", sa.Float(), nullable=False, server_default="0"),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.String(length=10), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("review_status", sa.String(length=20), nullable=False, server_default="pending_review"),
        sa.Column("source", sa.String(length=255), nullable=True),
        sa.Column("edited_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_assignment_questions_question_id", "assignment_questions", ["question_id"], unique=True)
    op.create_index("ix_assignment_questions_lesson_id", "assignment_questions", ["lesson_id"])

    op.create_table(
        "assignment_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lesson_id", sa.Integer(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_ids", sa.JSON(), nullable=False),
        sa.Column("option_orders", sa.JSON(), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=True),
        sa.Column("results", sa.JSON(), nullable=True),
        sa.Column("correct_count", sa.Integer(), nullable=True),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("passed", sa.Boolean(), nullable=True),
        sa.Column("test_out", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("solutions_seen_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_assignment_attempts_user_id", "assignment_attempts", ["user_id"])
    op.create_index("ix_assignment_attempts_lesson_id", "assignment_attempts", ["lesson_id"])
    op.create_index("ix_assignment_attempts_user_lesson", "assignment_attempts", ["user_id", "lesson_id"])

    op.create_table(
        "lesson_unlocks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lesson_id", sa.Integer(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("unlocked_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_lesson_unlocks_user_id", "lesson_unlocks", ["user_id"])
    op.create_index("ix_lesson_unlocks_lesson_id", "lesson_unlocks", ["lesson_id"])
    op.create_index("ix_lesson_unlocks_user_lesson", "lesson_unlocks", ["user_id", "lesson_id"])


def downgrade() -> None:
    op.drop_table("lesson_unlocks")
    op.drop_table("assignment_attempts")
    op.drop_table("assignment_questions")
    op.drop_column("lesson_progress", "last_opened_at")
    op.drop_column("lesson_progress", "grandfathered_pass")
    op.drop_column("courses", "test_out_enabled")
