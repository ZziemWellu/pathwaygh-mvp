"""
Learn Module Router - Courses and video lessons, backed by Postgres.
"""

from datetime import datetime, timezone
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from core.availability import course_countries_for
from core.database import get_db
from core.demo import user_in_demo_school
from core.drafts import course_is_shown, is_draft, shown_to, visible_lessons
from core.levels import STUDENT_LEVELS
from core.security import get_current_user, get_current_user_optional
from models.course import Course, Exercise, Lesson
from models.enrollment import Enrollment
from models.exercise_result import ExerciseResult
from models.progress import LessonProgress
from models.user import User
from modules.assignments import service as gating
from modules.gamification.service import award_for_lesson_completed

router = APIRouter()


def _lesson_out(lesson: Lesson, watched_lesson_ids: set, state: Optional[gating.LessonState] = None) -> dict:
    out = {
        "id": lesson.slug,
        "title": lesson.title,
        "description": lesson.description,
        "lesson_type": lesson.lesson_type,
        "order_index": lesson.order_index,
        "is_free_preview": lesson.is_free_preview,
        "duration_minutes": lesson.duration_minutes,
        "video_url": lesson.video_url,
        "video_provider": lesson.video_provider,
        "content": lesson.content,
        "has_exercises": len(lesson.exercises) > 0,
        "watched": lesson.id in watched_lesson_ids,
        # A draft hasn't been checked by a teacher; the page says so.
        "review_status": lesson.review_status,
        "is_draft": is_draft(lesson.review_status),
        "attribution": lesson.attribution,
    }
    if state is not None:
        # Where the pupil stands with this lesson's assignment, and whether
        # they may open it (modules/assignments/service.py).
        out.update(state.out())
        out["locked_message"] = gating.locked_message(state) if not state.open else None
    return out


def _exercise_out(exercise: Exercise) -> dict:
    # correct_index is deliberately omitted so the client can't read answers
    return {"id": exercise.id, "question": exercise.question, "options": exercise.options}


def _course_out(
    course: Course,
    enrolled_ids: set,
    watched_ids: frozenset = frozenset(),
    user: Optional[User] = None,
    states: Optional[dict] = None,
) -> dict:
    lessons = visible_lessons(course, user)
    completed = sum(1 for lesson in lessons if lesson.id in watched_ids)
    # The next lesson to do: the first not yet done that the pupil may open.
    next_lesson = next(
        (
            lesson
            for lesson in lessons
            if lesson.id not in watched_ids and (states is None or states[lesson.id].open) and not (states and states[lesson.id].passed)
        ),
        None,
    )
    # Total running time only when every lesson has a duration - a partial
    # sum would understate the course and read as fact.
    durations = [lesson.duration_minutes for lesson in lessons]
    total_minutes = sum(durations) if lessons and all(d for d in durations) else None
    return {
        "id": course.slug,
        "title": course.title,
        "description": course.description,
        "level": course.level,
        "country": course.country,
        "lesson_count": len(lessons),
        "is_draft": is_draft(course.review_status),
        "enrolled": course.id in enrolled_ids,
        "duration_minutes": total_minutes,
        "lessons_completed": completed,
        # Passed by assignment; lessons done before assignments started are
        # counted separately (they stay open, but weren't tested).
        **(gating.pass_counts(lessons, states) if states else {"lessons_passed": 0, "lessons_opened_before_assignments": 0}),
        "progress": round(completed / len(lessons) * 100) if lessons else 0,
        "next_lesson": (
            {"id": next_lesson.slug, "title": next_lesson.title, "is_free_preview": next_lesson.is_free_preview}
            if next_lesson
            else None
        ),
    }


def _watched_lesson_ids(db: Session, user: Optional[User]) -> set:
    if not user:
        return set()
    rows = db.query(LessonProgress.lesson_id).filter(LessonProgress.user_id == user.id, LessonProgress.watched.is_(True)).all()
    return {r[0] for r in rows}


def _enrolled_course_ids(db: Session, user: Optional[User]) -> set:
    if not user:
        return set()
    rows = db.query(Enrollment.course_id).filter(Enrollment.user_id == user.id).all()
    return {r[0] for r in rows}


def _sees_every_course(user: Optional[User]) -> bool:
    # Anonymous visitors browse the public catalogue; staff manage all of it;
    # a demo school's users see every country's content.
    return user is None or user.is_admin or user.is_school_admin or user_in_demo_school(user)


def _require_shown(user: Optional[User], course: Course, lesson: Optional[Lesson] = None) -> None:
    """Draft courses and lessons are hidden from visitors and pupils, whatever
    SERVE_DRAFT_QUESTIONS says (see core/drafts.py). Hidden content reads as
    missing, not forbidden."""
    if not course_is_shown(course, user) or (lesson is not None and not shown_to(lesson.review_status, user)):
        raise HTTPException(status_code=404, detail="Lesson not found" if lesson is not None else "Course not found")


def _require_course_access(db: Session, user: Optional[User], course: Course) -> None:
    """A student only opens courses for their own level and country (or
    Ghana's, while their country has no courses yet). Courses
    they already enrolled in stay open, so moving up from JHS to SHS doesn't
    lock away finished work. Skills courses have no school
    level and are open to any level; an older account with no level yet isn't
    narrowed by level until it chooses one."""
    if _sees_every_course(user):
        return
    wrong_country = course.country not in course_countries_for(db, user)
    wrong_level = bool(user.level) and course.level in STUDENT_LEVELS and course.level != user.level
    if not (wrong_country or wrong_level):
        return
    if course.id in _enrolled_course_ids(db, user):
        return
    raise HTTPException(status_code=403, detail="This course isn't for your level or country")


@router.get("/")
def learn_root(db: Session = Depends(get_db)):
    courses = db.query(Course).all()
    return {
        "message": "Learn module is active",
        "status": "active",
        "courses_count": len(courses),
        "total_lessons": sum(len(c.lessons) for c in courses),
        "available_levels": sorted({c.level for c in courses}),
    }


@router.get("/courses")
def get_courses(
    level: Optional[str] = None,
    search: Optional[str] = None,
    country: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    query = db.query(Course)
    if _sees_every_course(current_user):
        if level:
            query = query.filter(Course.level == level)
        if country:
            query = query.filter(Course.country == country)
    else:
        # Server-side, so query parameters can't widen what a student sees.
        query = query.filter(Course.country.in_(course_countries_for(db, current_user)))
        if current_user.level:
            query = query.filter(or_(Course.level == current_user.level, Course.level.notin_(STUDENT_LEVELS)))
    if search:
        like = f"%{search.lower()}%"
        query = query.filter(Course.title.ilike(like))

    enrolled_ids = _enrolled_course_ids(db, current_user)
    watched_ids = frozenset(_watched_lesson_ids(db, current_user))
    return [
        _course_out(c, enrolled_ids, watched_ids, current_user, _states(db, current_user, c))
        for c in query.all()
        if course_is_shown(c, current_user)
    ]


def _states(db: Session, user: Optional[User], course: Course) -> dict:
    return gating.course_states(db, user, course, visible_lessons(course, user))


@router.get("/enrolled")
def get_enrolled_courses(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    enrolled_ids = _enrolled_course_ids(db, current_user)
    courses = db.query(Course).filter(Course.id.in_(enrolled_ids)).all() if enrolled_ids else []
    watched_ids = frozenset(_watched_lesson_ids(db, current_user))
    return [
        _course_out(c, enrolled_ids, watched_ids, current_user, _states(db, current_user, c))
        for c in courses
        if course_is_shown(c, current_user)
    ]


@router.get("/courses/{course_slug}")
def get_course(
    course_slug: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    course = db.query(Course).filter(Course.slug == course_slug).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    _require_shown(current_user, course)
    _require_course_access(db, current_user, course)

    watched_ids = _watched_lesson_ids(db, current_user)
    enrolled_ids = _enrolled_course_ids(db, current_user)
    states = _states(db, current_user, course)
    return {
        **_course_out(course, enrolled_ids, frozenset(watched_ids), current_user, states),
        "test_out_enabled": bool(course.test_out_enabled),
        "pass_mark": gating.PASS_MARK,
        "lessons": [_lesson_out(lesson, watched_ids, states[lesson.id]) for lesson in visible_lessons(course, current_user)],
    }


def _require_lesson_open(db: Session, user: Optional[User], lesson: Lesson) -> gating.LessonState:
    """A pupil opens a lesson only once the lesson before it is passed (or a
    teacher unlocked it). Signed-out visitors may also open free previews."""
    state = gating.lesson_state(db, user, lesson, visible_lessons(lesson.course, user))
    if not state.open and not (user is None and lesson.is_free_preview):
        raise HTTPException(status_code=403, detail={"code": "lesson_locked", "message": gating.locked_message(state)})
    return state


@router.post("/courses/{course_slug}/enroll")
def enroll_in_course(course_slug: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    course = db.query(Course).filter(Course.slug == course_slug).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    _require_shown(current_user, course)
    _require_course_access(db, current_user, course)

    existing = db.query(Enrollment).filter(Enrollment.user_id == current_user.id, Enrollment.course_id == course.id).first()
    if not existing:
        db.add(Enrollment(user_id=current_user.id, course_id=course.id))
        db.commit()

    return {"success": True, "message": "Enrolled successfully"}


@router.get("/lessons/{lesson_slug}")
def get_lesson(
    lesson_slug: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    lesson = db.query(Lesson).filter(Lesson.slug == lesson_slug).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    _require_shown(current_user, lesson.course, lesson)
    _require_course_access(db, current_user, lesson.course)
    state = _require_lesson_open(db, current_user, lesson)
    watched_ids = _watched_lesson_ids(db, current_user)
    out = _lesson_out(lesson, watched_ids, state)
    out["course_id"] = lesson.course.slug
    out["course_title"] = lesson.course.title
    out["test_out_enabled"] = bool(lesson.course.test_out_enabled)
    # Where the lesson sits in its course ("Lesson 6 of 9"), for the page heading.
    lessons = visible_lessons(lesson.course, current_user)
    out["lesson_number"] = lessons.index(lesson) + 1 if lesson in lessons else None
    out["lessons_total"] = len(lessons)

    if lesson.exercises:
        out["exercises"] = [_exercise_out(e) for e in lesson.exercises]
        best_result = None
        if current_user:
            best_result = (
                db.query(ExerciseResult)
                .filter(ExerciseResult.user_id == current_user.id, ExerciseResult.lesson_id == lesson.id)
                .order_by(ExerciseResult.score.desc())
                .first()
            )
        out["best_score"] = best_result.score if best_result else None

    return out


class ExerciseSubmitRequest(BaseModel):
    answers: Dict[int, int]  # exercise_id -> selected option index


@router.post("/lessons/{lesson_slug}/exercises/submit")
def submit_exercises(
    lesson_slug: str,
    request: ExerciseSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lesson = db.query(Lesson).filter(Lesson.slug == lesson_slug).first()
    if not lesson or not lesson.exercises:
        raise HTTPException(status_code=404, detail="Lesson or exercises not found")
    _require_shown(current_user, lesson.course, lesson)
    _require_lesson_open(db, current_user, lesson)

    correct_count = 0
    results = []
    for exercise in lesson.exercises:
        selected = request.answers.get(exercise.id)
        is_correct = selected == exercise.correct_index
        if is_correct:
            correct_count += 1
        results.append(
            {
                "exercise_id": exercise.id,
                "selected": selected,
                "correct_index": exercise.correct_index,
                "is_correct": is_correct,
                "explanation": exercise.explanation,
            }
        )

    total = len(lesson.exercises)
    score = round((correct_count / total) * 100) if total else 0

    db.add(
        ExerciseResult(
            user_id=current_user.id,
            lesson_id=lesson.id,
            score=score,
            correct_count=correct_count,
            total_questions=total,
        )
    )
    db.commit()

    return {"success": True, "score": score, "correct_count": correct_count, "total_questions": total, "results": results}


class ProgressUpdate(BaseModel):
    watched: bool = True


@router.post("/lessons/{lesson_slug}/progress")
def update_lesson_progress(
    lesson_slug: str,
    payload: ProgressUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lesson = db.query(Lesson).filter(Lesson.slug == lesson_slug).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    _require_shown(current_user, lesson.course, lesson)
    _require_lesson_open(db, current_user, lesson)

    progress = (
        db.query(LessonProgress)
        .filter(LessonProgress.user_id == current_user.id, LessonProgress.lesson_id == lesson.id)
        .first()
    )
    if not progress:
        progress = LessonProgress(user_id=current_user.id, lesson_id=lesson.id)
        db.add(progress)

    is_new_watch = payload.watched and not progress.watched
    progress.watched = payload.watched
    progress.watched_at = datetime.now(timezone.utc) if payload.watched else None

    gamification = None
    if is_new_watch:
        # Only on the transition to watched, not every time the endpoint
        # is called with watched=True - otherwise re-marking an already-
        # watched lesson would award XP again.
        gamification = award_for_lesson_completed(db, current_user)
    db.commit()

    # Only as this lesson finishes the course, so the congratulations show once.
    course_completed = False
    if is_new_watch:
        lesson_ids = {course_lesson.id for course_lesson in visible_lessons(lesson.course, current_user)}
        course_completed = lesson_ids <= _watched_lesson_ids(db, current_user)

    return {
        "success": True,
        "watched": progress.watched,
        "course_completed": course_completed,
        "gamification": gamification,
    }
