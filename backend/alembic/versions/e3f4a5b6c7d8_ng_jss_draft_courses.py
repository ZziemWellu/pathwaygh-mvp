"""Nigeria JSS draft courses (issue #116): JSS Mathematics, JSS English
Studies and JSS Basic Science, as Nigerian (country "NG") courses.

They were written by AI, so every course and lesson goes in as a draft
(review_status "pending_review"): only reviewers and demo schools see them,
never a real pupil, until a reviewer approves them in Content tools. A
Nigerian pupil keeps getting the Ghana courses meanwhile
(core/availability.py), because no Nigerian course is live.

The lessons live in data/courses/drafts/ng_*.md, in the same format as the
lesson import. Additive only: a course that already exists (matched by slug)
is skipped whole, and a lesson slug used elsewhere is left alone, so this
never overwrites anything someone has since edited.

Revision ID: e3f4a5b6c7d8
Revises: d2e3f4a5b6c7
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "e3f4a5b6c7d8"
down_revision = "d2e3f4a5b6c7"
branch_labels = None
depends_on = None

DRAFTS_DIR = Path(__file__).resolve().parents[2] / "data" / "courses" / "drafts"
COUNTRY = "NG"


def _lessons(text):
    """Parsed here rather than by the app's importer, so this migration keeps
    working as that code changes. Each lesson is `key: value` lines between
    two `---` lines, then its markdown body. These files use no bare `---`
    line inside a body."""
    lessons, meta, body, state = [], None, [], "start"
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.strip() == "---":
            if state == "meta":
                state = "body"
                continue
            if meta is not None:
                lessons.append((meta, "\n".join(body).strip()))
            meta, body, state = {}, [], "meta"
            continue
        if state == "meta":
            key, _, value = line.partition(":")
            if key.strip():
                meta[key.strip().lower()] = value.strip()
        elif state == "body":
            body.append(line)
    if meta is not None:
        lessons.append((meta, "\n".join(body).strip()))
    return lessons


def load(bind, drafts_dir=DRAFTS_DIR):
    """Adds every course in drafts_dir/ng_*.md that isn't there yet."""
    courses = sa.table(
        "courses",
        sa.column("id", sa.Integer),
        sa.column("slug", sa.String),
        sa.column("title", sa.String),
        sa.column("description", sa.Text),
        sa.column("level", sa.String),
        sa.column("country", sa.String),
        sa.column("review_status", sa.String),
    )
    lessons = sa.table(
        "lessons",
        sa.column("course_id", sa.Integer),
        sa.column("slug", sa.String),
        sa.column("title", sa.String),
        sa.column("description", sa.Text),
        sa.column("lesson_type", sa.String),
        sa.column("order_index", sa.Integer),
        sa.column("is_free_preview", sa.Boolean),
        sa.column("duration_minutes", sa.Integer),
        sa.column("content", sa.Text),
        sa.column("review_status", sa.String),
        sa.column("syllabus_topic", sa.String),
    )
    for path in sorted(Path(drafts_dir).glob("ng_*.md")):
        items = _lessons(path.read_text(encoding="utf-8"))
        if not items:
            continue
        first = items[0][0]
        slug = first["course"]
        if bind.execute(sa.select(courses.c.id).where(courses.c.slug == slug)).first():
            continue
        bind.execute(
            courses.insert().values(
                slug=slug,
                title=first["course_title"],
                description=first.get("course_description") or None,
                level=first["level"],
                country=COUNTRY,
                review_status="pending_review",
            )
        )
        course_id = bind.execute(sa.select(courses.c.id).where(courses.c.slug == slug)).scalar_one()
        for index, (meta, body) in enumerate(items):
            if bind.execute(sa.select(lessons.c.slug).where(lessons.c.slug == meta["slug"])).first():
                continue
            bind.execute(
                lessons.insert().values(
                    course_id=course_id,
                    slug=meta["slug"],
                    title=meta["title"],
                    description=meta.get("description") or None,
                    lesson_type="text",
                    order_index=int(meta["order"]) if meta.get("order") else index,
                    is_free_preview=index == 0,
                    duration_minutes=int(meta["duration_minutes"]) if meta.get("duration_minutes") else None,
                    content=body,
                    review_status="pending_review",
                    syllabus_topic=meta.get("syllabus_topic") or None,
                )
            )


def upgrade():
    load(op.get_bind())


def downgrade():
    # Left in place: by now a reviewer may have approved or edited them, or
    # pupils may have progress on them.
    pass
