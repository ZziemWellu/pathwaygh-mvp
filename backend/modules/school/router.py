"""
School Administration Module Router - schools are self-service: any
authenticated user can create one (becoming its admin) or join one with a
short code. The admin dashboard is scoped strictly to the caller's own
school_id via require_school_admin - there is no school_id path/query param
anywhere in this router, which is the point: a school admin can never
address another school's roster by guessing or editing an id.
"""

import csv
import io
import os
import secrets
from datetime import datetime, timezone
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from core.csv_safe import csv_safe
from core.accounts import correct_level, find_user, issue_username, temporary_password
from core.database import get_db
from core.demo import user_in_demo_school
from core.drafts import course_is_shown, drafts_served_to, visible_lessons
from core.levels import STUDENT_LEVELS, level_from_grade
from core.phone import normalize_phone
from core.secrets_compare import secrets_match
from core.rate_limit import limiter
from core.security import create_access_token, get_current_user, hash_password, require_school_admin
from core.whatsapp import send_whatsapp_message
from models.assignment import AssignmentAttempt, LessonUnlock, UnitOpening
from models.course import Course, Lesson
from models.enrollment import Enrollment
from models.school import School
from models.user import User
from modules.assignments import service as gating
from modules.dashboard.aggregation import overview_for_users, summarize_overviews
from modules.licence.service import grant_trial, join_block_reason, licence_status
from modules.tutor.safety import record_ai_consent
from modules.school.digest import build_school_digest_text, eligible_admins_for_digest

router = APIRouter(tags=["school"])

# Excludes visually ambiguous characters (0/O, 1/I/L) since this is typed by
# hand, not copy-pasted.
JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
JOIN_CODE_LENGTH = 6


class CreateSchoolRequest(BaseModel):
    name: str
    country: str | None = None


class RegisterSchoolRequest(BaseModel):
    school_name: str = Field(min_length=2, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    role: Literal["headteacher", "assistant_headteacher", "teacher", "ict_coordinator", "administrator", "other"]
    email: EmailStr
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    country: Literal["GH", "NG", "SL", "LR", "GM"]
    authorised: bool


class JoinSchoolRequest(BaseModel):
    join_code: str


class SchoolConsentRequest(BaseModel):
    attested: bool


def _generate_join_code(db: Session) -> str:
    for _ in range(10):
        code = "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(JOIN_CODE_LENGTH))
        if not db.query(School).filter(School.join_code == code).first():
            return code
    raise HTTPException(status_code=500, detail="Could not generate a unique join code, please retry")


def _school_out(school: School) -> dict:
    return {
        "id": school.id,
        "name": school.name,
        "country": school.country,
        "join_code": school.join_code,
        "parent_consent_attested": school.parent_consent_attested,
        "parent_consent_attested_at": school.parent_consent_attested_at.isoformat() if school.parent_consent_attested_at else None,
        "is_demo": bool(school.is_demo),
    }


@router.get("/")
def school_root():
    return {"module": "school", "status": "active"}


@router.get("/me")
def get_my_school(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user.school_id:
        return {"success": True, "school": None, "is_school_admin": False}
    school = db.query(School).filter(School.id == current_user.school_id).first()
    return {"success": True, "school": _school_out(school) if school else None, "is_school_admin": current_user.is_school_admin}


@router.post("/register")
@limiter.limit("20/hour")
def register_school(request: Request, body: RegisterSchoolRequest, db: Session = Depends(get_db)):
    """Sign-up for the adult who runs a school's account: creates the school,
    makes this person its admin and starts the free first term, in one step.
    An adult needs no parent consent and has no school level, so neither is
    asked for."""
    from modules.auth.router import _user_out

    if not body.authorised:
        raise HTTPException(status_code=400, detail="Please confirm you're authorised to register this school")
    if not body.school_name.strip() or not body.full_name.strip():
        raise HTTPException(status_code=400, detail="Please give the school's name and your name")
    email = body.email.strip().lower()
    if find_user(db, email):
        raise HTTPException(
            status_code=400,
            detail="This email already has an account. Sign in and create your school from Profile, or use another email.",
        )
    try:
        phone = normalize_phone(body.phone, body.country)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    admin = User(
        email=email,
        full_name=body.full_name.strip(),
        password_hash=hash_password(body.password),
        country=body.country,
        phone=phone,
        school=body.school_name.strip(),
        bio=f"School role: {body.role.replace('_', ' ')}",
        is_school_admin=True,
    )
    db.add(admin)
    db.flush()
    school = School(
        name=body.school_name.strip(),
        country=body.country,
        join_code=_generate_join_code(db),
        created_by_id=admin.id,
    )
    db.add(school)
    db.flush()
    grant_trial(db, school)
    admin.school_id = school.id
    db.commit()
    db.refresh(admin)
    return {"success": True, "token": create_access_token(admin.id, admin.token_version or 0), "user": _user_out(admin)}


@router.post("/create")
def create_school(
    request: CreateSchoolRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if current_user.school_id is not None:
        raise HTTPException(status_code=400, detail="You're already linked to a school")

    school = School(
        name=request.name,
        country=request.country or current_user.country,
        join_code=_generate_join_code(db),
        created_by_id=current_user.id,
    )
    db.add(school)
    db.flush()
    # Every new school's first term is free, with the full licence.
    grant_trial(db, school)

    current_user.school_id = school.id
    current_user.is_school_admin = True
    db.commit()
    db.refresh(school)

    return {"success": True, "school": _school_out(school)}


@router.post("/join")
def join_school(
    request: JoinSchoolRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if current_user.school_id is not None:
        raise HTTPException(status_code=400, detail="You're already linked to a school")

    code = request.join_code.strip().upper()
    school = db.query(School).filter(School.join_code == code).first()
    # A demo school's code never adds a real pupil to it: it reads as unknown.
    if not school or school.is_demo:
        raise HTTPException(status_code=404, detail="Invalid join code")

    blocked = join_block_reason(db, school)
    if blocked:
        raise HTTPException(status_code=403, detail=blocked)

    current_user.school_id = school.id
    db.commit()

    return {"success": True, "school": _school_out(school)}


@router.patch("/consent")
def set_school_consent(
    request: SchoolConsentRequest,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    school = db.query(School).filter(School.id == current_user.school_id).first()
    school.parent_consent_attested = request.attested
    school.parent_consent_attested_at = datetime.now(timezone.utc) if request.attested else None
    school.parent_consent_attested_by_id = current_user.id if request.attested else None
    db.commit()
    db.refresh(school)
    return {"success": True, "school": _school_out(school)}


class IssuedStudent(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    grade: str = Field(max_length=50)
    guardian_phone: Optional[str] = Field(default=None, max_length=30)


class IssueLoginsRequest(BaseModel):
    # Hashing each password takes real time, and this runs inside one request.
    students: List[IssuedStudent] = Field(min_length=1, max_length=50)


class CorrectLevelRequest(BaseModel):
    level: Literal["primary", "jhs", "shs"]
    reason: str = Field(min_length=3, max_length=255)


def _own_student(db: Session, admin: User, student_id: int) -> User:
    student = db.query(User).filter(User.id == student_id, User.school_id == admin.school_id).first()
    if not student or student.is_school_admin:
        raise HTTPException(status_code=404, detail="Student not found at your school")
    return student


@router.post("/students")
def issue_student_logins(
    request: IssueLoginsRequest,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    """School-issued logins for pupils with no email: a username and a one-time
    password for the admin to print. It relies on the school's own consent
    process, so the school must have confirmed that first. The passwords are
    only ever returned here."""
    school = db.query(School).filter(School.id == current_user.school_id).first()
    if not school.parent_consent_attested:
        raise HTTPException(
            status_code=400,
            detail="Please first confirm on this page that your school has collected parents' consent.",
        )

    # Checked before creating any, so a class is never half issued.
    parsed = []
    for index, entry in enumerate(request.students, start=1):
        level = level_from_grade(entry.grade)
        if level not in STUDENT_LEVELS:
            raise HTTPException(status_code=400, detail=f"Line {index}: '{entry.grade}' isn't a class such as Primary 4, JHS 2 or JSS 2")
        phone = None
        if entry.guardian_phone and entry.guardian_phone.strip():
            try:
                phone = normalize_phone(entry.guardian_phone, school.country)
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"Line {index}: {e}") from e
        parsed.append((entry, level, phone))

    status = licence_status(db, school)
    if status["seat_limit"] is not None and status["students"] + len(parsed) > status["seat_limit"]:
        raise HTTPException(
            status_code=403,
            detail=f"That would take {school.name} past its limit of {status['seat_limit']} students. "
            f"You have {status['students']} now.",
        )

    issued = []
    for entry, level, phone in parsed:
        username = issue_username(db, entry.full_name)
        password = temporary_password()
        db.add(
            User(
                username=username,
                full_name=entry.full_name.strip(),
                password_hash=hash_password(password),
                must_change_password=True,
                country=school.country,
                level=level,
                grade=entry.grade.strip(),
                school_id=school.id,
                guardian_phone=phone,
            )
        )
        # So the next name in this batch sees this username as taken.
        db.flush()
        issued.append({"full_name": entry.full_name.strip(), "grade": entry.grade.strip(), "username": username, "temporary_password": password})
    db.commit()
    return {"success": True, "students": issued}


@router.post("/students/{student_id}/reset-password")
def reset_student_password(
    student_id: int,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    """Only for school-issued logins. An account with its own email resets its
    own password, so an admin can't take over a personal account."""
    student = _own_student(db, current_user, student_id)
    if student.email:
        raise HTTPException(status_code=400, detail="This student has an email, so they can use 'Forgot password' themselves")
    password = temporary_password()
    student.password_hash = hash_password(password)
    student.must_change_password = True
    student.token_version = (student.token_version or 0) + 1
    db.commit()
    return {"success": True, "username": student.username, "temporary_password": password}


@router.patch("/students/{student_id}/level")
def correct_student_level(
    student_id: int,
    request: CorrectLevelRequest,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    student = _own_student(db, current_user, student_id)
    correct_level(db, student, request.level, current_user, request.reason)
    db.commit()
    return {"success": True, "level": student.level, "grade": student.grade}


# Per-student stats in the roster are part of the paid licence; the free
# plan still shows who's enrolled and the school-wide summary.
_PER_STUDENT_FIELDS = (
    "courses_enrolled",
    "lessons_completed",
    "lessons_total",
    "quizzes_taken",
    "average_quiz_score",
    "average_quiz_time_seconds",
)


class AiConsentRequest(BaseModel):
    consent: bool


class BulkAiConsentRequest(BaseModel):
    consent: bool
    # Either specific pupils, or every pupil at the school.
    student_ids: Optional[List[int]] = None
    all_students: bool = False


@router.patch("/students/{student_id}/ai-consent")
def set_student_ai_consent(
    student_id: int,
    request: AiConsentRequest,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    """Records that this pupil's parent or guardian agrees (or no longer
    agrees) to them using the AI tutor."""
    student = _own_student(db, current_user, student_id)
    record_ai_consent(student, request.consent, current_user)
    db.commit()
    return {"success": True, "student_id": student.id, "ai_consent": student.ai_consent}


@router.post("/students/ai-consent")
def set_bulk_ai_consent(
    request: BulkAiConsentRequest,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    query = db.query(User).filter(User.school_id == current_user.school_id, User.is_school_admin.is_(False))
    if not request.all_students:
        if not request.student_ids:
            raise HTTPException(status_code=400, detail="Choose the pupils, or all pupils")
        query = query.filter(User.id.in_(request.student_ids))
    students = query.all()
    if not request.all_students and len(students) != len(set(request.student_ids)):
        raise HTTPException(status_code=404, detail="Some of those pupils aren't at your school")
    for student in students:
        record_ai_consent(student, request.consent, current_user)
    db.commit()
    return {"success": True, "updated": len(students), "ai_consent": request.consent}


def _roster(db: Session, school_id: int) -> tuple:
    students = db.query(User).filter(User.school_id == school_id).all()
    overview_by_user = overview_for_users(db, [s.id for s in students])
    roster = [
        {
            "id": s.id,
            "full_name": s.full_name,
            "email": s.email,
            "username": s.username,
            "level": s.level,
            "grade": s.grade,
            "is_school_admin": s.is_school_admin,
            "ai_consent": bool(s.ai_consent),
            "ai_consent_recorded_at": s.ai_consent_recorded_at.isoformat() if s.ai_consent_recorded_at else None,
            **overview_by_user[s.id],
        }
        for s in students
    ]
    return roster, summarize_overviews(list(overview_by_user.values()))


@router.get("/dashboard")
def get_school_dashboard(current_user: User = Depends(require_school_admin), db: Session = Depends(get_db)):
    school = db.query(School).filter(School.id == current_user.school_id).first()
    roster, summary = _roster(db, current_user.school_id)
    licence = licence_status(db, school) if school else None

    if not (licence and licence["premium"]):
        for row in roster:
            for field in _PER_STUDENT_FIELDS:
                row.pop(field, None)

    return {
        "success": True,
        "school": _school_out(school) if school else None,
        "licence": licence,
        "roster": roster,
        "summary": summary,
    }


@router.get("/dashboard/export.csv")
def export_school_roster(current_user: User = Depends(require_school_admin), db: Session = Depends(get_db)):
    school = db.query(School).filter(School.id == current_user.school_id).first()
    if not school or not licence_status(db, school)["premium"]:
        raise HTTPException(status_code=402, detail="Downloading reports is part of the school licence")

    roster, _ = _roster(db, school.id)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Name", "Login", "Level", "Grade", "Role", "Courses", "Lessons completed", "Lessons total",
                     "Quizzes taken", "Average quiz score (%)"])
    for row in roster:
        writer.writerow([
            csv_safe(row["full_name"]),
            csv_safe(row["email"] or row["username"] or ""),
            csv_safe(row["level"] or ""),
            csv_safe(row["grade"] or ""),
            "Admin" if row["is_school_admin"] else "Student",
            row["courses_enrolled"], row["lessons_completed"], row["lessons_total"], row["quizzes_taken"],
            row["average_quiz_score"] if row["quizzes_taken"] else "",
        ])

    filename = f"{school.join_code}-progress-{datetime.now(timezone.utc):%Y-%m-%d}.csv"
    return Response(
        content=out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/send-digests")
def send_school_digests(x_digest_secret: str = Header(...), db: Session = Depends(get_db)):
    """Cron-callable (see .github/workflows/parent-digest.yml), not
    user-facing - gated by the same shared secret as the parent digest
    endpoint, not get_current_user."""
    expected = os.getenv("DIGEST_TRIGGER_SECRET")
    if not expected:
        raise HTTPException(status_code=503, detail="Digest sending is not configured")
    if not secrets_match(x_digest_secret, expected):
        raise HTTPException(status_code=401, detail="Invalid digest secret")

    sent = skipped = failed = 0
    for admin in eligible_admins_for_digest(db):
        text = build_school_digest_text(db, admin)
        if not text:
            skipped += 1
            continue
        if send_whatsapp_message(to=admin.phone, body=text):
            admin.last_school_digest_sent_at = datetime.utcnow()
            db.commit()
            sent += 1
        else:
            failed += 1

    return {"success": True, "sent": sent, "skipped": skipped, "failed": failed}


# ============================================================
# Lesson assignments: class progress, stuck pupils and unlocks
# ============================================================
# Unlocking is part of teaching, not of the paid licence, so it isn't gated
# by plan. A school admin sees and unlocks only their own school's pupils;
# a platform admin may unlock any pupil.


class UnlockRequest(BaseModel):
    lesson_id: str = Field(min_length=1, max_length=255)  # the lesson's slug
    reason: str = Field(min_length=3, max_length=255)


def require_unlock_staff(user: User = Depends(get_current_user)) -> User:
    if user.is_admin or (user.is_school_admin and user.school_id):
        return user
    raise HTTPException(status_code=403, detail="Only school staff can unlock lessons")


def _pupil_for_staff(db: Session, staff: User, student_id: int) -> User:
    student = db.get(User, student_id)
    if not student or student.is_school_admin:
        raise HTTPException(status_code=404, detail="Pupil not found")
    if not staff.is_admin and student.school_id != staff.school_id:
        raise HTTPException(status_code=403, detail="This pupil isn't at your school")
    return student


def _stuck_out(lesson, lessons, states) -> dict:
    """A lesson the pupil is stuck on, with the lesson after it. Once a teacher
    has opened that next lesson the pupil has been helped: Class progress shows
    who opened it instead of another Unlock button, and the stuck counts leave
    them out."""
    index = lessons.index(lesson)
    following = lessons[index + 1] if index + 1 < len(lessons) else None
    helped = bool(following and states[following.id].open)
    return {
        "id": lesson.slug,
        "title": lesson.title,
        "failed_attempts": states[lesson.id].failed_attempts,
        "next": {"id": following.slug, "title": following.title, "open": states[following.id].open, "unlock": states[following.id].unlock}
        if following
        else None,
        "helped": helped,
    }


def _course_progress(course, lessons, states) -> dict:
    open_lessons = [lesson for lesson in lessons if states[lesson.id].open]
    furthest = open_lessons[-1] if open_lessons else None
    first_locked = next((lesson for lesson in lessons if states[lesson.id].status == gating.LOCKED), None)
    return {
        "id": course.slug,
        "title": course.title,
        "lessons_total": len(lessons),
        **gating.pass_counts(lessons, states),
        "furthest_lesson": {"id": furthest.slug, "title": furthest.title, "number": lessons.index(furthest) + 1} if furthest else None,
        "next_locked": {"id": first_locked.slug, "title": first_locked.title} if first_locked else None,
        "stuck": [_stuck_out(lesson, lessons, states) for lesson in lessons if states[lesson.id].stuck],
        "lessons": [{"id": lesson.slug, "title": lesson.title, **states[lesson.id].out()} for lesson in lessons],
    }


def _drafts_viewer(user: User) -> Optional[User]:
    """Whose eyes a school's pages use for draft courses and lessons: a demo
    school's staff see them, as its pupils do; a real school sees what its
    pupils see, never a draft."""
    return user if user_in_demo_school(user) else None


def _class_rows(db: Session, school_id: int, viewer: Optional[User] = None):
    """Every pupil at the school with their progress in each course they're
    enrolled in. Returns (pupil rows, courses by id, lessons by course id)."""
    pupils = (
        db.query(User)
        .filter(User.school_id == school_id, User.is_school_admin.is_(False))
        .order_by(User.full_name)
        .all()
    )
    pupil_ids = [p.id for p in pupils]
    enrolments = db.query(Enrollment).filter(Enrollment.user_id.in_(pupil_ids)).all() if pupil_ids else []
    course_ids = sorted({e.course_id for e in enrolments})
    courses = {c.id: c for c in db.query(Course).filter(Course.id.in_(course_ids)).all()} if course_ids else {}
    lessons_by_course = {cid: visible_lessons(course, viewer) for cid, course in courses.items()}
    all_lesson_ids = [lesson.id for lessons in lessons_by_course.values() for lesson in lessons]
    counts = gating.available_counts(db, all_lesson_ids, drafts_served_to(viewer))
    data = gating.load_pupil_data(db, pupil_ids, all_lesson_ids)
    enrolled = {}
    for e in enrolments:
        enrolled.setdefault(e.user_id, []).append(e.course_id)

    out = []
    for pupil in pupils:
        courses_out = []
        for cid in sorted(enrolled.get(pupil.id, []), key=lambda i: courses[i].title if i in courses else ""):
            course = courses.get(cid)
            if course is None or not course_is_shown(course, viewer):
                continue
            lessons = lessons_by_course[cid]
            states = gating.compute_states(lessons, counts, data[pupil.id])
            courses_out.append(_course_progress(course, lessons, states))
        out.append(
            {
                "id": pupil.id,
                "full_name": pupil.full_name,
                "grade": pupil.grade,
                # Pupils a teacher has already helped (next lesson unlocked) aren't counted.
                "stuck_count": sum(1 for c in courses_out for item in c["stuck"] if not item["helped"]),
                "last_active": _last_active(data[pupil.id]),
                "courses": courses_out,
            }
        )
    return out, courses, lessons_by_course


def stuck_pupil_count(db: Session, school_id: Optional[int], viewer: Optional[User] = None) -> int:
    """How many pupils at the school are stuck on at least one lesson."""
    if not school_id:
        return 0
    rows, _, _ = _class_rows(db, school_id, viewer)
    return sum(1 for row in rows if row["stuck_count"])


@router.get("/class-progress")
def class_progress(current_user: User = Depends(require_school_admin), db: Session = Depends(get_db)):
    """Each pupil's place in each course they're enrolled in: the furthest
    lesson they can open, best scores, who is stuck, and what can be unlocked."""
    out, courses, lessons_by_course = _class_rows(db, current_user.school_id, _drafts_viewer(current_user))
    return {
        "success": True,
        "stuck_after": gating.STUCK_AFTER_FAILURES,
        "pupils": out,
        "units": {courses[cid].slug: gating.course_units(lessons) for cid, lessons in lessons_by_course.items()},
        "unit_openings": _unit_openings(db, current_user.school_id),
    }


@router.get("/stuck-count")
def stuck_count(current_user: User = Depends(require_school_admin), db: Session = Depends(get_db)):
    """The number on the School tab: pupils stuck on at least one lesson."""
    return {"success": True, "stuck_pupils": stuck_pupil_count(db, current_user.school_id, _drafts_viewer(current_user))}


def _unit_openings(db: Session, school_id: int) -> list:
    rows = (
        db.query(UnitOpening, Course, User.full_name)
        .join(Course, Course.id == UnitOpening.course_id)
        .outerjoin(User, User.id == UnitOpening.opened_by_id)
        .filter(UnitOpening.school_id == school_id, UnitOpening.closed_at.is_(None))
        .order_by(UnitOpening.id)
        .all()
    )
    return [gating.opening_out(opening, by_name, course=course) for opening, course, by_name in rows]


def _last_active(pupil: gating.PupilData) -> Optional[str]:
    """The last time a pupil opened, finished or tried a lesson."""
    times = [t for p in pupil.progress.values() for t in (p.last_opened_at, p.watched_at) if t]
    times += [t for attempts in pupil.attempts.values() for a in attempts for t in (a.started_at, a.submitted_at) if t]
    return max(gating.as_utc(t) for t in times).isoformat() if times else None


@router.get("/class-progress/export.csv")
def export_class_progress(
    course: str,
    grade: Optional[str] = None,
    current_user: User = Depends(require_school_admin),
    db: Session = Depends(get_db),
):
    """The best-score-per-lesson table as a spreadsheet: one row per pupil,
    one column per lesson. Part of the school licence, like the roster export."""
    school = db.query(School).filter(School.id == current_user.school_id).first()
    if not school or not licence_status(db, school)["premium"]:
        raise HTTPException(status_code=402, detail="Downloading reports is part of the school licence")
    pupils, courses, _ = _class_rows(db, current_user.school_id, _drafts_viewer(current_user))
    # Only a course this school's pupils are on, and the filename uses the
    # slug as stored, never the raw query value.
    stored = next((c for c in courses.values() if c.slug == course), None)
    rows = [
        (pupil, next((c for c in pupil["courses"] if c["id"] == course), None))
        for pupil in pupils
    ]
    rows = [(pupil, c) for pupil, c in rows if c is not None]
    if stored is None or not rows:
        raise HTTPException(status_code=404, detail="No pupils at your school are on this course")
    lessons = rows[0][1]["lessons"]
    rows = [(pupil, c) for pupil, c in rows if grade is None or pupil["grade"] == grade]
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "Pupil", "Class", *[f"L{i + 1} {csv_safe(lesson['title'])}" for i, lesson in enumerate(lessons)],
        "Lessons passed", "Opened before assignments", "Last active",
    ])
    for pupil, c in rows:
        cells = []
        for lesson in c["lessons"]:
            # "done": finished before assignments started. Not a pass.
            if lesson["opened_before_assignments"]:
                cells.append("done")
            elif lesson["best_score"] is not None:
                cells.append(lesson["best_score"])
            else:
                cells.append("")
        writer.writerow([
            csv_safe(pupil["full_name"]),
            csv_safe(pupil["grade"] or ""),
            *cells,
            f"{c['lessons_passed']} of {c['lessons_total']}",
            c["lessons_opened_before_assignments"],
            (pupil["last_active"] or "")[:10],
        ])
    filename = f"{school.join_code}-{stored.slug}-{datetime.now(timezone.utc):%Y-%m-%d}.csv"
    return Response(
        content=out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


class UnitOpeningRequest(BaseModel):
    grade: str = Field(min_length=1, max_length=50)  # the class, e.g. "JHS 2"
    course_id: str = Field(min_length=1, max_length=255)  # the course's slug
    unit_id: str = Field(min_length=1, max_length=120)


@router.post("/unit-openings")
def open_unit(request: UnitOpeningRequest, current_user: User = Depends(require_school_admin), db: Session = Depends(get_db)):
    """Opens a unit of a course for a whole class: its first lesson opens for
    every pupil in that class here, whatever comes before it. Inside the unit
    each lesson still needs the one before it passed. Who, when and which
    class are kept."""
    grade = request.grade.strip()
    course = db.query(Course).filter(Course.slug == request.course_id).first()
    viewer = _drafts_viewer(current_user)
    if not course or not course_is_shown(course, viewer):
        raise HTTPException(status_code=404, detail="Course not found")
    units = {unit["id"]: unit for unit in gating.course_units(visible_lessons(course, viewer))}
    if request.unit_id not in units:
        raise HTTPException(status_code=404, detail="That unit isn't in this course")
    in_class = (
        db.query(User.id)
        .filter(User.school_id == current_user.school_id, User.grade == grade, User.is_school_admin.is_(False))
        .first()
    )
    if not in_class:
        raise HTTPException(status_code=400, detail=f"No pupil at your school is in {grade}")
    already = (
        db.query(UnitOpening)
        .filter(
            UnitOpening.school_id == current_user.school_id,
            UnitOpening.grade == grade,
            UnitOpening.course_id == course.id,
            UnitOpening.unit_id == request.unit_id,
            UnitOpening.closed_at.is_(None),
        )
        .first()
    )
    if already:
        raise HTTPException(status_code=400, detail=f"{units[request.unit_id]['name']} is already open for {grade}")
    opening = UnitOpening(
        school_id=current_user.school_id, grade=grade, course_id=course.id, unit_id=request.unit_id, opened_by_id=current_user.id
    )
    db.add(opening)
    db.commit()
    db.refresh(opening)
    return {"success": True, "opening": gating.opening_out(opening, current_user.full_name, units[request.unit_id]["name"], course)}


@router.delete("/unit-openings/{opening_id}")
def close_unit(opening_id: int, current_user: User = Depends(require_school_admin), db: Session = Depends(get_db)):
    """Stops opening the unit for the class. Lessons pupils have already
    passed stay open; the record of who opened it is kept."""
    opening = db.get(UnitOpening, opening_id)
    if not opening or opening.school_id != current_user.school_id or opening.closed_at is not None:
        raise HTTPException(status_code=404, detail="Not found")
    opening.closed_at = gating.utcnow()
    opening.closed_by_id = current_user.id
    db.commit()
    return {"success": True}


@router.post("/students/{student_id}/unlock")
def unlock_lesson(
    student_id: int,
    request: UnlockRequest,
    current_user: User = Depends(require_unlock_staff),
    db: Session = Depends(get_db),
):
    """Opens the next locked lesson for a pupil who is stuck. It counts as
    open, not passed: the pupil still has to pass it to go further. Who, when,
    which lesson and why are kept."""
    student = _pupil_for_staff(db, current_user, student_id)
    lesson = db.query(Lesson).filter(Lesson.slug == request.lesson_id).first()
    viewer = _drafts_viewer(student)
    if not lesson or not course_is_shown(lesson.course, viewer) or lesson not in visible_lessons(lesson.course, viewer):
        raise HTTPException(status_code=404, detail="Lesson not found")
    lessons = visible_lessons(lesson.course, viewer)
    states = gating.course_states(db, student, lesson.course, lessons)
    if states[lesson.id].open:
        raise HTTPException(status_code=400, detail="This lesson is already open for this pupil")
    first_locked = next(item for item in lessons if states[item.id].status == gating.LOCKED)
    if first_locked.id != lesson.id:
        raise HTTPException(status_code=400, detail=f"Unlock the next lesson first: {first_locked.title}")
    # One unlock at a time: a lesson opened by an unlock has to be passed
    # before the one after it can be unlocked, so a pupil is never moved on
    # two lessons without passing either.
    index = lessons.index(lesson)
    before = lessons[index - 1] if index > 0 else None
    if before is not None and states[before.id].status == gating.UNLOCKED:
        raise HTTPException(
            status_code=400,
            detail=f"{before.title} was unlocked for this pupil and isn't passed yet. They need to pass it before another lesson is unlocked.",
        )
    unlock = LessonUnlock(user_id=student.id, lesson_id=lesson.id, unlocked_by_id=current_user.id, reason=request.reason.strip())
    db.add(unlock)
    db.commit()
    db.refresh(unlock)
    return {"success": True, "unlock": gating.unlock_out(unlock, current_user.full_name, lesson)}


@router.get("/students/{student_id}/assignment-history")
def assignment_history(student_id: int, current_user: User = Depends(require_unlock_staff), db: Session = Depends(get_db)):
    """Every assignment attempt and every unlock for one pupil, newest first."""
    student = _pupil_for_staff(db, current_user, student_id)
    attempts = (
        db.query(AssignmentAttempt, Lesson)
        .join(Lesson, Lesson.id == AssignmentAttempt.lesson_id)
        .filter(AssignmentAttempt.user_id == student.id, AssignmentAttempt.submitted_at.isnot(None))
        .order_by(AssignmentAttempt.id.desc())
        .all()
    )
    unlocks = (
        db.query(LessonUnlock, Lesson, User.full_name)
        .join(Lesson, Lesson.id == LessonUnlock.lesson_id)
        .outerjoin(User, User.id == LessonUnlock.unlocked_by_id)
        .filter(LessonUnlock.user_id == student.id)
        .order_by(LessonUnlock.id.desc())
        .all()
    )
    return {
        "success": True,
        "pupil": {"id": student.id, "full_name": student.full_name},
        "attempts": [
            {
                "lesson": {"id": lesson.slug, "title": lesson.title},
                "score": attempt.score,
                "passed": bool(attempt.passed),
                "test_out": bool(attempt.test_out),
                "submitted_at": gating.as_utc(attempt.submitted_at).isoformat(),
            }
            for attempt, lesson in attempts
        ],
        "unlocks": [gating.unlock_out(unlock, by_name, lesson) for unlock, lesson, by_name in unlocks],
    }
