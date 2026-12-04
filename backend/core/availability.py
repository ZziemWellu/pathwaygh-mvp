"""What pupils can actually use in each country: live courses and practice
questions. Read by the public status endpoint (the landing page's
"Available" / "Coming soon" tags) and by Learn, which lets a pupil whose
country has no courses yet use the Ghana courses meanwhile."""

from typing import Dict, Optional, Set

from sqlalchemy.orm import Session

from core.drafts import course_is_shown, visible_lessons
from models.course import Course

COUNTRIES = ("GH", "NG", "SL", "LR", "GM")
# Where a pupil goes for courses while their own country has none.
FALLBACK_COUNTRY = "GH"


def course_counts(db: Session) -> Dict[str, int]:
    """Courses a pupil can open, per country: live, with at least one live
    lesson. Drafts never count (core/drafts.py)."""
    counts = {code: 0 for code in COUNTRIES}
    for course in db.query(Course).all():
        if course_is_shown(course) and visible_lessons(course):
            counts[course.country] = counts.get(course.country, 0) + 1
    return counts


def practice_question_counts(db: Session) -> Dict[str, int]:
    """Practice questions a pupil can get, per country (drafts only while
    SERVE_DRAFT_QUESTIONS=1, as on Practice)."""
    from modules.practice.mastery import load_questions

    counts = {code: 0 for code in COUNTRIES}
    for subject in load_questions(db).get("subjects", []):
        country = subject.get("country")
        if country:
            counts[country] = counts.get(country, 0) + sum(len(t.get("questions", [])) for t in subject.get("topics", []))
    return counts


def has_courses(db: Session, country: Optional[str]) -> bool:
    return any(
        course_is_shown(course) and visible_lessons(course)
        for course in db.query(Course).filter(Course.country == country).all()
    )


def course_countries_for(db: Session, user) -> Set[str]:
    """The countries whose courses this pupil may open: their own, plus Ghana
    while their own country has no courses yet."""
    if user.country == FALLBACK_COUNTRY or has_courses(db, user.country):
        return {user.country}
    return {user.country, FALLBACK_COUNTRY}
