"""Creates (or refreshes) "Demo Academy", the demo school for showing how
Learning Hotspot works: one admin, two teachers and 25 sample pupils across
JHS 1-3, with attempts, passes, a few stuck pupils, one logged unlock and one
unit opened, so Class progress, Home and Progress look like a school in use.

It also creates "Demo Academy Abuja" (issue #116), a Nigerian demo school:
one admin, one teacher and 10 sample pupils across JSS 1-3, with the same
kind of activity on the JSS Mathematics draft course.

    python scripts/seed_demo_school.py

Safe to run again: it finds the school and its accounts and adds nothing
twice. Every name is made up and reads as sample data; no real person is
used. The school is marked is_demo, so its users see draft courses and every
country's content, and never appear in real schools' data, digests or
platform totals.

Each run sets one password for every demo account and prints the logins at
the end. Set DEMO_SCHOOL_PASSWORD to choose it (the end-to-end test does);
otherwise a new random one is made. Passwords are never stored in the repo.
"""

import os
import random
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from sqlalchemy.orm import Session  # noqa: E402

SCHOOL_NAME = "Demo Academy"
COUNTRY = "GH"
JOIN_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

ADMIN = ("demo.head", "Abena Sample (demo head teacher)")
TEACHERS = [
    ("demo.teacher1", "Kwesi Example (demo teacher)"),
    ("demo.teacher2", "Efua Example (demo teacher)"),
]
# Made-up names: common Ghanaian first names with "Sample", "Example" or
# "Demo" as the surname, so nobody mistakes them for real pupils.
FIRST_NAMES = [
    "Ama", "Kofi", "Akosua", "Kwame", "Esi", "Yaw", "Adwoa", "Kwabena", "Afua",
    "Kojo", "Abena", "Kwaku", "Akua", "Yaa", "Fiifi", "Araba", "Ekow", "Efia",
    "Nana", "Mawuli", "Selorm", "Dzifa", "Fuseini", "Amina", "Ewurabena",
]
SURNAMES = ["Sample", "Example", "Demo"]
GRADES = ["JHS 1"] * 8 + ["JHS 2"] * 8 + ["JHS 3"] * 9

# What each pupil has done, by position in FIRST_NAMES:
# ("passed", n): passed the first n lessons; ("stuck", n): passed n, then
# failed the next one STUCK_AFTER_FAILURES times or more; ("new",): nothing yet.
PLANS = [
    ("passed", 5), ("passed", 3), ("stuck", 2), ("passed", 4), ("passed", 2),
    ("passed", 6), ("new",), ("passed", 1), ("passed", 3), ("stuck", 1),
    ("passed", 4), ("passed", 2), ("passed", 5), ("passed", 3), ("new",),
    ("passed", 2), ("passed", 7), ("passed", 4), ("stuck", 3), ("passed", 3),
    ("passed", 6), ("passed", 2), ("passed", 5), ("stuck", 0), ("passed", 1),
]
# The stuck pupil whose next lesson a teacher unlocked (a logged unlock).
UNLOCKED_PUPIL = 9
# The class a unit is opened for.
UNIT_CLASS = "JHS 2"

# Demo Academy Abuja, the Nigerian demo school (issue #116). Made-up names
# again: common Nigerian first names with a sample surname.
ABUJA_NAME = "Demo Academy Abuja"
ABUJA_COUNTRY = "NG"
ABUJA_COURSE = "ng-jss-mathematics"
ABUJA_ADMIN = ("demo.abuja.head", "Funmi Sample (demo head teacher)")
ABUJA_TEACHERS = [("demo.abuja.teacher", "Emeka Example (demo teacher)")]
ABUJA_PUPILS = [
    # (first name, surname, class, plan) with plans as in PLANS.
    ("Chidi", "Sample", "JSS 1", ("passed", 4)),
    ("Aisha", "Example", "JSS 1", ("passed", 3)),
    ("Tunde", "Demo", "JSS 1", ("stuck", 2)),
    ("Ngozi", "Sample", "JSS 2", ("passed", 5)),
    ("Musa", "Example", "JSS 2", ("passed", 2)),
    ("Ifeoma", "Demo", "JSS 2", ("new",)),
    ("Bola", "Sample", "JSS 2", ("passed", 3)),
    ("Zainab", "Example", "JSS 3", ("stuck", 1)),
    ("Obinna", "Demo", "JSS 3", ("passed", 6)),
    ("Halima", "Sample", "JSS 3", ("passed", 1)),
]
ABUJA_UNLOCKED_PUPIL = 7
ABUJA_UNIT_CLASS = "JSS 2"


def abuja_pupils() -> List[tuple]:
    return [(f"demo.ng.{first.lower()}", f"{first} {surname}", grade, plan) for first, surname, grade, plan in ABUJA_PUPILS]


def pupils() -> List[tuple]:
    out = []
    for i, first in enumerate(FIRST_NAMES):
        surname = SURNAMES[i % len(SURNAMES)]
        out.append((f"demo.{first.lower()}", f"{first} {surname}", GRADES[i], PLANS[i]))
    return out


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _join_code(db: Session) -> str:
    from models.school import School

    while True:
        code = "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(6))
        if not db.query(School).filter(School.join_code == code).first():
            return code


def _account(db: Session, username: str, full_name: str, password_hash: str, country: str = COUNTRY, **fields):
    from models.user import User

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        user = User(username=username, full_name=full_name, password_hash=password_hash, country=country, **fields)
        db.add(user)
        db.flush()
    else:
        for key, value in fields.items():
            setattr(user, key, value)
        user.full_name = full_name
    user.password_hash = password_hash
    user.must_change_password = False
    return user


def demo_courses(db: Session) -> list:
    """Live JHS courses in Ghana that have assignments, best first."""
    from core.drafts import course_is_shown, visible_lessons
    from models.course import Course
    from modules.assignments import service as gating

    found = []
    for course in db.query(Course).filter(Course.country == COUNTRY, Course.level == "jhs").order_by(Course.id).all():
        lessons = visible_lessons(course)
        if not course_is_shown(course) or not lessons:
            continue
        counts = gating.available_counts(db, [lesson.id for lesson in lessons])
        with_assignment = sum(1 for lesson in lessons if counts.get(lesson.id))
        if with_assignment:
            found.append((with_assignment, course))
    found.sort(key=lambda pair: -pair[0])
    return [course for _, course in found]


def _attempt(db: Session, user_id: int, lesson_id: int, score: int, at: datetime):
    from models.assignment import AssignmentAttempt
    from modules.assignments import service as gating

    db.add(
        AssignmentAttempt(
            user_id=user_id,
            lesson_id=lesson_id,
            question_ids=[],
            option_orders={},
            answers={},
            results={},
            correct_count=round(score / 10),
            total_questions=gating.QUESTIONS_PER_ATTEMPT,
            score=score,
            passed=score >= gating.PASS_MARK,
            started_at=at - timedelta(minutes=12),
            submitted_at=at,
            solutions_seen_at=at + timedelta(minutes=1) if score < gating.PASS_MARK else None,
        )
    )


def _activity(db: Session, pupil, plan: tuple, lessons: list, rng: random.Random) -> int:
    """Adds one pupil's history in a course. Returns the passes made."""
    from models.progress import LessonProgress
    from modules.assignments import service as gating

    kind = plan[0]
    if kind == "new":
        return 0
    passes = min(plan[1], len(lessons))
    # About a lesson every day or two, ending in the last few days, so Home's
    # week card and Class progress's "last active" look current.
    gaps = [timedelta(days=rng.randint(1, 2), hours=rng.randint(0, 5)) for _ in range(passes)]
    gaps[:1] = [timedelta(0)] if gaps else []  # the first lesson starts the run
    day = _now() - timedelta(hours=rng.randint(20, 40)) - sum(gaps, timedelta(0))
    for lesson, gap in zip(lessons[:passes], gaps, strict=True):
        day += gap
        db.add(LessonProgress(user_id=pupil.id, lesson_id=lesson.id, watched=True, watched_at=day, last_opened_at=day))
        if rng.random() < 0.35:  # a miss first, then a pass with new numbers
            _attempt(db, pupil.id, lesson.id, rng.choice([40, 50, 60]), day + timedelta(minutes=20))
            day += timedelta(minutes=40)
        _attempt(db, pupil.id, lesson.id, rng.choice([70, 80, 80, 90, 100]), day + timedelta(minutes=20))
    if kind == "stuck" and passes < len(lessons):
        lesson = lessons[passes]
        day = min(day + timedelta(days=1), _now() - timedelta(hours=14))
        db.add(LessonProgress(user_id=pupil.id, lesson_id=lesson.id, watched=True, watched_at=day, last_opened_at=day))
        for n in range(gating.STUCK_AFTER_FAILURES + rng.randint(0, 1)):
            _attempt(db, pupil.id, lesson.id, rng.choice([30, 40, 50, 60]), day + timedelta(hours=n * 3 + 1))
    return passes


def _profile(db: Session, pupil, passes: int, rng: random.Random) -> None:
    from models.gamification import GamificationProfile

    if db.query(GamificationProfile).filter(GamificationProfile.user_id == pupil.id).first():
        return
    streak = rng.randint(1, 6) if passes else 0
    db.add(
        GamificationProfile(
            user_id=pupil.id,
            xp_points=passes * 50 + rng.randint(0, 40),
            current_streak_days=streak,
            longest_streak_days=streak + rng.randint(0, 4),
            last_activity_date=_now().date() if streak else None,
        )
    )


def seed(db: Session, password: str) -> dict:
    """Creates or refreshes the demo school. Commits. Returns what it made."""
    from core.drafts import visible_lessons

    def pick_course(db):
        courses = demo_courses(db)
        course = courses[0] if courses else None
        return course, (visible_lessons(course) if course else [])

    def pick_unit(units):
        return units[1] if len(units) > 1 else units[0]

    return _seed_school(
        db, password, name=SCHOOL_NAME, country=COUNTRY, admin=ADMIN, teachers=TEACHERS, pupil_rows=pupils(),
        pick_course=pick_course, unlocked_pupil=UNLOCKED_PUPIL, unit_class=UNIT_CLASS, pick_unit=pick_unit,
    )


def seed_abuja(db: Session, password: str) -> dict:
    """Creates or refreshes Demo Academy Abuja, with its activity on the
    Nigeria JSS Mathematics draft course (when the course is loaded).
    Commits. Returns what it made."""
    from core.drafts import visible_lessons
    from models.course import Course
    from models.user import User

    def pick_course(db):
        course = db.query(Course).filter(Course.slug == ABUJA_COURSE, Course.country == ABUJA_COUNTRY).first()
        if course is None:
            return None, []
        # A draft course: the lessons a demo school's user sees.
        admin = db.query(User).filter(User.username == ABUJA_ADMIN[0]).one()
        lessons = visible_lessons(course, admin)
        return (course, lessons) if lessons else (None, [])

    def pick_unit(units):
        # The unit whose strand belongs to the class it is opened for.
        prefix = "ng." + ABUJA_UNIT_CLASS.lower().replace(" ", "") + "."
        return next((unit for unit in units if unit["id"].startswith(prefix)), units[0])

    return _seed_school(
        db, password, name=ABUJA_NAME, country=ABUJA_COUNTRY, admin=ABUJA_ADMIN, teachers=ABUJA_TEACHERS,
        pupil_rows=abuja_pupils(), pick_course=pick_course, unlocked_pupil=ABUJA_UNLOCKED_PUPIL,
        unit_class=ABUJA_UNIT_CLASS, pick_unit=pick_unit,
    )


def _seed_school(db: Session, password: str, *, name, country, admin, teachers, pupil_rows, pick_course,
                 unlocked_pupil, unit_class, pick_unit) -> dict:
    from core.security import hash_password
    from models.assignment import AssignmentAttempt, LessonUnlock, UnitOpening
    from models.enrollment import Enrollment
    from models.school import School
    from modules.assignments import service as gating
    from modules.licence.service import grant_trial, licence_status

    password_hash = hash_password(password)
    admin_row, teacher_rows = admin, teachers

    admin = _account(db, admin_row[0], admin_row[1], password_hash, country=country, is_school_admin=True, level=None)
    school = db.query(School).filter(School.name == name, School.is_demo.is_(True)).first()
    if school is None:
        school = School(
            name=name, country=country, join_code=_join_code(db), created_by_id=admin.id, is_demo=True,
            parent_consent_attested=True, parent_consent_attested_at=_now(), parent_consent_attested_by_id=admin.id,
        )
        db.add(school)
        db.flush()
    admin.school_id = school.id
    db.flush()
    teachers = [_account(db, u, n, password_hash, country=country, is_school_admin=True, level=None, school_id=school.id)
                for u, n in teacher_rows]
    if not licence_status(db, school)["premium"]:
        grant_trial(db, school)

    course, lessons = pick_course(db)
    made = {"school": school, "accounts": [admin, *teachers], "pupils": [], "course": course, "unlock": None, "unit": None}
    for username, full_name, grade, plan in pupil_rows:
        pupil = _account(db, username, full_name, password_hash, country=country, level="jhs", grade=grade,
                         school_id=school.id, is_school_admin=False)
        made["pupils"].append(pupil)
        if course is None:
            continue
        if not db.query(Enrollment).filter(Enrollment.user_id == pupil.id, Enrollment.course_id == course.id).first():
            db.add(Enrollment(user_id=pupil.id, course_id=course.id))
        pupil_rng = random.Random(username)
        passes = plan[1] if plan[0] != "new" else 0
        if not db.query(AssignmentAttempt).filter(AssignmentAttempt.user_id == pupil.id).first():
            passes = _activity(db, pupil, plan, lessons, pupil_rng)
        _profile(db, pupil, passes, pupil_rng)
    db.flush()

    if course is not None:
        # One logged unlock: a teacher opened the next lesson for a stuck pupil.
        pupil = made["pupils"][unlocked_pupil]
        existing = db.query(LessonUnlock).filter(LessonUnlock.user_id == pupil.id).first()
        if existing is None:
            states = gating.course_states(db, pupil, course, lessons)
            stuck = next((lesson for lesson in lessons if states[lesson.id].stuck), None)
            locked = next((lesson for lesson in lessons if states[lesson.id].status == gating.LOCKED), None)
            if stuck is not None and locked is not None:
                existing = LessonUnlock(
                    user_id=pupil.id, lesson_id=locked.id, unlocked_by_id=teachers[0].id,
                    reason=f"Stuck on {stuck.title}; we went over it together in class",
                )
                db.add(existing)
        made["unlock"] = existing

        # One unit opened for a whole class, where the course has units.
        opening = db.query(UnitOpening).filter(UnitOpening.school_id == school.id, UnitOpening.closed_at.is_(None)).first()
        units = gating.course_units(lessons)
        if opening is None and units:
            unit = pick_unit(units)
            opening = UnitOpening(school_id=school.id, grade=unit_class, course_id=course.id, unit_id=unit["id"], opened_by_id=admin.id)
            db.add(opening)
        made["unit"] = opening
    db.commit()
    return made


def main(argv: Optional[list] = None) -> None:
    from main import app  # noqa: F401  (registers every model)
    from core.database import SessionLocal

    password = os.environ.get("DEMO_SCHOOL_PASSWORD") or secrets.token_urlsafe(9)
    db = SessionLocal()
    try:
        schools = [
            (seed(db, password), UNIT_CLASS, "No live JHS course with assignments in Ghana yet"),
            (seed_abuja(db, password), ABUJA_UNIT_CLASS, "The JSS Mathematics draft course is not loaded yet"),
        ]
        print(f"\nPassword for every demo account: {password}")
        for made, unit_class, no_course in schools:
            school = made["school"]
            print(f"\n{school.name} (demo school, {school.country}, join code {school.join_code})")
            if made["course"] is None:
                print(f"{no_course}: accounts made, no activity added.")
            else:
                print(f"Course: {made['course'].title}")
                print(f"Logged unlock: {'yes' if made['unlock'] else 'no stuck pupil with a locked lesson'}")
                print(f"Unit opened for {unit_class}: {'yes' if made['unit'] else 'no (the course has no units)'}")
            print(f"\n{'Login':<20} {'Role':<10} Name")
            for n, user in enumerate(made["accounts"]):
                role = "admin" if n == 0 else "teacher"
                print(f"{user.username:<20} {role:<10} {user.full_name}")
            for user in made["pupils"]:
                print(f"{user.username:<20} {'pupil':<10} {user.full_name} ({user.grade})")
    finally:
        db.close()


if __name__ == "__main__":
    os.chdir(BACKEND)
    main()
