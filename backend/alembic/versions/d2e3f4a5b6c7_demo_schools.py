"""Demo schools (issue #113): schools.is_demo.

Additive only: every existing school is a real one (false). A demo school's
users see draft courses and every country's content, and are left out of
real schools' data, digests and platform totals. scripts/seed_demo_school.py
creates the one demo school used for showing the app.

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
"""

import sqlalchemy as sa
from alembic import op

revision = "d2e3f4a5b6c7"
down_revision = "c1d2e3f4a5b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("schools", sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("schools", "is_demo")
