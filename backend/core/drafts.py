"""Draft content: written by AI or imported, and not yet checked by a teacher.

A wrong answer or a wrong explanation teaches a child something wrong, so
real pupils and signed-out visitors only get content a teacher has checked.

Two kinds of draft, with different rules:

- A whole draft course or lesson is shown only to admins and contributors
  (who review it), and to the users of a demo school (core/demo.py), who
  show the app to investors. Never to a signed-out visitor or a real
  school's pupil, whatever SERVE_DRAFT_QUESTIONS says.
- Draft practice questions and assignment questions and templates inside a
  live course are served to pupils only while SERVE_DRAFT_QUESTIONS=1 (the
  pilot uses it for JHS Core Mathematics); pupils who get one are told no
  teacher has checked it. A demo school's users always get draft practice
  questions and assignment questions and templates, switch or not, so the
  demo never goes empty when drafts are switched off for real pupils.

The same review_status values are used for practice questions, lessons and
courses:

- "pending_review": a draft.
- "rejected": a reviewer turned it down. Never shown to students.
- anything else ("published" for content that predates review, "approved",
  and for questions "computed" or "teacher_reviewed"): live.
"""

import os
from typing import Optional

DRAFT = "pending_review"
REJECTED = "rejected"
APPROVED = "approved"
# Lessons and courses that existed before drafts did.
PUBLISHED = "published"


def serve_drafts() -> bool:
    """Whether pupils get draft questions and templates inside live courses.
    Never widens which courses or lessons they see."""
    return os.getenv("SERVE_DRAFT_QUESTIONS") == "1"


def drafts_served_to(user) -> bool:
    """Whether this viewer (None for a signed-out visitor, or for "what a
    real pupil gets") gets draft practice questions and assignment
    questions and templates."""
    from core.demo import user_in_demo_school

    return serve_drafts() or user_in_demo_school(user)


def is_draft(review_status: Optional[str]) -> bool:
    return review_status == DRAFT


def is_live(review_status: Optional[str]) -> bool:
    return review_status not in (DRAFT, REJECTED)


def user_reviews_content(user) -> bool:
    return bool(user is not None and (user.is_admin or getattr(user, "is_contributor", False)))


def user_sees_draft_courses(user) -> bool:
    """Whether this viewer (None for a signed-out visitor) may see a whole
    draft course or lesson."""
    from core.demo import user_in_demo_school

    return user_reviews_content(user) or user_in_demo_school(user)


def shown_to(review_status: Optional[str], user) -> bool:
    """Whether a course or lesson with this status is shown to this viewer."""
    if review_status == REJECTED:
        return user_reviews_content(user)
    if review_status == DRAFT:
        return user_sees_draft_courses(user)
    return True


def visible_lessons(course, user=None) -> list:
    """A course's lessons this viewer may see, in order. The default (no
    user) is what a student sees."""
    lessons = sorted(course.lessons, key=lambda lesson: lesson.order_index)
    return [lesson for lesson in lessons if shown_to(lesson.review_status, user)]


def course_is_shown(course, user=None) -> bool:
    return shown_to(course.review_status, user)
