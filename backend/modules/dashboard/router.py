"""
Dashboard Module Router - real aggregation over enrollments, lesson
progress, and quiz history. No fabricated numbers.
"""

from core.availability import course_countries_for
from core.drafts import course_is_shown, visible_lessons
from datetime import datetime, time, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import distinct, func
from sqlalchemy.orm import Session

from core.database import get_db
from core.levels import STUDENT_LEVELS, level_from_grade
from core.security import get_current_user
from models.assignment import AssignmentAttempt
from models.course import Course, Lesson
from models.enrollment import Enrollment
from models.gamification import GamificationProfile, today_utc
from models.progress import LessonProgress
from models.quiz_attempt import QuizAttempt
from models.skill_mastery import SkillMastery
from models.user import User
from modules.assignments import service as gating
from modules.dashboard.aggregation import overview_for_users
from modules.practice.mastery import effective_mastery, topic_names_by_id

router = APIRouter(tags=["dashboard"])


@router.get("/")
def dashboard_root():
    return {"module": "dashboard", "status": "active"}


@router.get("/summary")
def get_dashboard_summary(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    enrollments = db.query(Enrollment).filter(Enrollment.user_id == current_user.id).all()
    watched_lesson_ids = {
        r[0]
        for r in db.query(LessonProgress.lesson_id)
        .filter(LessonProgress.user_id == current_user.id, LessonProgress.watched.is_(True))
        .all()
    }

    current_courses = []
    continue_learning = None
    resume_candidates = []
    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        if not course or not course_is_shown(course, current_user):
            continue
        lessons = visible_lessons(course, current_user)
        watched_count = sum(1 for l in lessons if l.id in watched_lesson_ids)
        progress_pct = round((watched_count / len(lessons)) * 100) if lessons else 0
        states = gating.course_states(db, current_user, course, lessons)
        current_courses.append(
            {
                "id": course.slug,
                "title": course.title,
                "level": course.level,
                "progress": progress_pct,
                "lessons_completed": watched_count,
                **gating.pass_counts(lessons, states),
                "lessons_total": len(lessons),
            }
        )
        resume = _resume_step(course, lessons, states)
        if resume:
            resume_candidates.append((_last_active(db, current_user, lessons), resume))
        if continue_learning is None:
            next_lesson = next((l for l in lessons if l.id not in watched_lesson_ids), None)
            if next_lesson:
                continue_learning = _lesson_step(course, lessons, next_lesson)

    quiz_attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == current_user.id)
        .order_by(QuizAttempt.completed_at.desc())
        .all()
    )
    by_subject: dict = {}
    for a in quiz_attempts:
        if a.subject_id:
            by_subject.setdefault(a.subject_id, []).append(a.score)
    weak_subjects = sorted(
        (subject for subject, scores in by_subject.items() if sum(scores) / len(scores) < 70),
        key=lambda subject: sum(by_subject[subject]) / len(by_subject[subject]),
    )

    # Additive to weak_subjects above (kept unchanged) - real per-skill
    # mastery from the adaptive learning engine, once attempts exist.
    # Filtered/sorted on the decayed (effective) mastery, not the raw
    # stored value - a topic not practiced in months may have decayed
    # below the threshold even though it was last recorded above it, so
    # this must fetch every row and decide in Python rather than filter
    # in SQL on the stale stored column.
    topic_names = topic_names_by_id(db)
    all_masteries = db.query(SkillMastery).filter(SkillMastery.user_id == current_user.id).all()
    weak_masteries = sorted(
        (m for m in all_masteries if effective_mastery(m) < 0.5),
        key=effective_mastery,
    )
    weak_topics = [
        {"subject_id": m.subject_id, "topic_id": m.topic_id, "topic_name": topic_names.get(m.topic_id, m.topic_id)}
        for m in weak_masteries
    ]

    recent_activity = []
    for progress in (
        db.query(LessonProgress)
        .filter(LessonProgress.user_id == current_user.id, LessonProgress.watched.is_(True))
        .order_by(LessonProgress.watched_at.desc())
        .limit(5)
        .all()
    ):
        lesson = db.query(Lesson).filter(Lesson.id == progress.lesson_id).first()
        if lesson:
            recent_activity.append(
                {"type": "lesson", "title": f"Completed: {lesson.title}", "time": progress.watched_at.isoformat() if progress.watched_at else None}
            )
    for attempt in quiz_attempts[:5]:
        recent_activity.append(
            {
                "type": "quiz",
                "title": f"Scored {attempt.score}% on a quiz" + (f" ({attempt.subject_id})" if attempt.subject_id else ""),
                "time": attempt.completed_at.isoformat() if attempt.completed_at else None,
            }
        )
    recent_activity.sort(key=lambda a: a["time"] or "", reverse=True)

    overview = overview_for_users(db, [current_user.id])[current_user.id]
    profile = db.query(GamificationProfile).filter(GamificationProfile.user_id == current_user.id).first()

    return {
        "success": True,
        "overview": overview,
        "current_courses": current_courses,
        "continue_learning": continue_learning,
        "weak_subjects": weak_subjects,
        "weak_topics": weak_topics,
        "recent_activity": recent_activity[:6],
        "next_step": _next_step(db, current_user, continue_learning, watched_lesson_ids),
        "week": _week_activity(profile),
        # Home's "this is where you stopped": the first open lesson not yet
        # passed, in the course the pupil worked in most recently.
        "resume": max(resume_candidates, key=lambda c: c[0])[1] if resume_candidates else None,
        "this_week": _this_week(db, current_user),
        # A school admin's Home says how many of their pupils are stuck.
        "stuck_pupils": _stuck_pupils(db, current_user),
    }


def _stuck_pupils(db: Session, user: User) -> Optional[int]:
    if not (user.is_school_admin and user.school_id):
        return None
    from modules.school.router import _drafts_viewer, stuck_pupil_count

    return stuck_pupil_count(db, user.school_id, _drafts_viewer(user))


def _resume_step(course: Course, lessons: list, states: dict) -> Optional[dict]:
    lesson = next((l for l in lessons if states[l.id].open and not states[l.id].passed), None)
    if lesson is None:
        return None
    state = states[lesson.id]
    return {
        **_lesson_step(course, lessons, lesson),
        "lesson_type": lesson.lesson_type,
        "status": state.status,
        "best_score": state.best_score,
        "attempts": state.attempts,
        "has_assignment": state.has_assignment,
    }


def _last_active(db: Session, user: User, lessons: list) -> str:
    """When the pupil last did anything in these lessons, as an ISO string
    ("" if never), so courses can be compared. Filtered and reduced in SQL:
    only the latest times come back, not every row."""
    ids = [l.id for l in lessons]
    if not ids:
        return ""
    opened, watched = (
        db.query(func.max(LessonProgress.last_opened_at), func.max(LessonProgress.watched_at))
        .filter(LessonProgress.user_id == user.id, LessonProgress.lesson_id.in_(ids))
        .one()
    )
    started = (
        db.query(func.max(AssignmentAttempt.started_at))
        .filter(AssignmentAttempt.user_id == user.id, AssignmentAttempt.lesson_id.in_(ids))
        .scalar()
    )
    times = [gating.as_utc(t) for t in (opened, watched, started) if t]
    return max(times).isoformat() if times else ""


def _this_week(db: Session, user: User) -> dict:
    """Real counts since Monday (UTC): assignments passed and practice
    questions answered. Home turns these into one plain sentence. Counted in
    SQL, from this week's rows only."""
    today = today_utc()
    monday = today - timedelta(days=today.weekday())
    # Times are stored as UTC without a zone, so compare with a naive start.
    start = datetime.combine(monday, time.min)
    passed = (
        db.query(func.count(distinct(AssignmentAttempt.lesson_id)))
        .filter(
            AssignmentAttempt.user_id == user.id,
            AssignmentAttempt.passed.is_(True),
            AssignmentAttempt.submitted_at >= start,
        )
        .scalar()
    )
    answered = (
        db.query(func.coalesce(func.sum(QuizAttempt.total_questions), 0))
        .filter(QuizAttempt.user_id == user.id, QuizAttempt.completed_at >= start)
        .scalar()
    )
    return {"since": monday.isoformat(), "assignments_passed": passed or 0, "practice_questions": int(answered or 0)}


def _lesson_step(course: Course, lessons: list, lesson: Lesson) -> dict:
    return {
        "course_id": course.slug,
        "course_title": course.title,
        "lesson_id": lesson.slug,
        "lesson_title": lesson.title,
        "lesson_number": lessons.index(lesson) + 1,
        "lessons_total": len(lessons),
        "duration_minutes": lesson.duration_minutes,
        "is_free_preview": lesson.is_free_preview,
    }


def _next_step(db: Session, user: User, continue_learning: Optional[dict], watched_ids: set) -> dict:
    """The single most useful thing for this student to do next, so Home can
    lead with one clear action instead of a page of zero counters:
    continue an enrolled course > start the first course at their level >
    ask their level > (nothing course-shaped left) practise."""
    if continue_learning:
        return {"kind": "continue", **continue_learning}
    # Staff who run a school have no class to choose; their next step is the school.
    if user.is_school_admin and not user.level:
        return {"kind": "school_admin"}
    from_grade = level_from_grade(user.grade)
    level = "university" if from_grade == "university" else (user.level or from_grade)
    if level is None:
        return {"kind": "choose_level"}
    if level in STUDENT_LEVELS:
        countries = course_countries_for(db, user)
        courses = db.query(Course).filter(Course.level == level, Course.country.in_(countries)).all()
        # The student's own country first, then alphabetical for stability.
        courses.sort(key=lambda c: (c.country != user.country, c.title))
        for course in courses:
            if not course_is_shown(course, user):
                continue
            lessons = visible_lessons(course, user)
            lesson = next((l for l in lessons if l.id not in watched_ids), None)
            if lesson:
                return {"kind": "start", "level": level, **_lesson_step(course, lessons, lesson)}
    return {"kind": "practice", "level": level}


def _week_activity(profile: Optional[GamificationProfile]) -> list:
    """Monday-Sunday of the current week, each marked active or not.
    current_streak_days counts consecutive active days ending on
    last_activity_date, so those days are known-active without storing a
    per-day history."""
    today = today_utc()
    monday = today - timedelta(days=today.weekday())
    active = set()
    if profile and profile.last_activity_date and profile.current_streak_days:
        for i in range(min(profile.current_streak_days, 7)):
            active.add(profile.last_activity_date - timedelta(days=i))
    days = (monday + timedelta(days=i) for i in range(7))
    return [{"date": d.isoformat(), "active": d in active, "is_today": d == today} for d in days]
