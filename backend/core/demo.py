"""Demo schools (schools.is_demo): one school of sample pupils and content
for showing how Learning Hotspot works (scripts/seed_demo_school.py).

Its users see draft courses and every country's content (core/drafts.py,
modules/learn). Its pupils are never part of real data: nobody joins it with
its code, school pages are scoped to one school anyway, and anything that
counts or messages users across schools filters with real_users()."""

from sqlalchemy import or_, select
from sqlalchemy.orm import object_session

from models.school import School
from models.user import User


def user_in_demo_school(user) -> bool:
    """Whether this account (pupil, teacher or admin) belongs to a demo school."""
    school_id = getattr(user, "school_id", None)
    if not school_id:
        return False
    session = object_session(user)
    if session is None:
        return False
    school = session.get(School, school_id)
    return bool(school and school.is_demo)


def real_users():
    """A filter for User queries: everyone except demo schools' accounts."""
    return or_(User.school_id.is_(None), User.school_id.notin_(select(School.id).where(School.is_demo.is_(True))))
