"""AI tutor safeguards: per-pupil AI consent, and stored tutor conversations
with moderation flags.

Additive only. The learning-only rebuild stopped serving Explore, Plan,
Community, School Selection, Q&A, live sessions and Impact, but their tables
(plans, peer_questions, peer_answers, peer_content_reports, and the users
columns school_choice_draft and saved_*) are deliberately left in place for
one term; a later migration drops them once backups are confirmed.

Revision ID: a9b0c1d2e3f4
Revises: f8a9b0c1d2e3
"""

import sqlalchemy as sa
from alembic import op

revision = "a9b0c1d2e3f4"
down_revision = "f8a9b0c1d2e3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("ai_consent", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("ai_consent_recorded_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("ai_consent_recorded_by_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("ai_tutor_exempt", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.create_foreign_key(
            "fk_users_ai_consent_recorded_by_id", "users", ["ai_consent_recorded_by_id"], ["id"]
        )

    op.create_table(
        "tutor_conversations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("school_id", sa.Integer(), nullable=True),
        sa.Column("subject_id", sa.String(length=64), nullable=True),
        sa.Column("lesson_id", sa.String(length=64), nullable=True),
        sa.Column("question_id", sa.String(length=128), nullable=True),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="learn"),
        sa.Column("flag_level", sa.String(length=8), nullable=False, server_default="none"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["school_id"], ["schools.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tutor_conversations_user_id", "tutor_conversations", ["user_id"])
    op.create_index("ix_tutor_conversations_school_id", "tutor_conversations", ["school_id"])

    op.create_table(
        "tutor_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("flag_level", sa.String(length=8), nullable=False, server_default="none"),
        sa.Column("flag_categories", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("sent_to_provider", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("flag_reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("flag_reviewed_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["conversation_id"], ["tutor_conversations.id"]),
        sa.ForeignKeyConstraint(["flag_reviewed_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tutor_messages_conversation_id", "tutor_messages", ["conversation_id"])
    op.create_index("ix_tutor_messages_flag_level", "tutor_messages", ["flag_level"])


def downgrade() -> None:
    op.drop_index("ix_tutor_messages_flag_level", table_name="tutor_messages")
    op.drop_index("ix_tutor_messages_conversation_id", table_name="tutor_messages")
    op.drop_table("tutor_messages")
    op.drop_index("ix_tutor_conversations_school_id", table_name="tutor_conversations")
    op.drop_index("ix_tutor_conversations_user_id", table_name="tutor_conversations")
    op.drop_table("tutor_conversations")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("fk_users_ai_consent_recorded_by_id", type_="foreignkey")
        batch.drop_column("ai_tutor_exempt")
        batch.drop_column("ai_consent_recorded_by_id")
        batch.drop_column("ai_consent_recorded_at")
        batch.drop_column("ai_consent")
