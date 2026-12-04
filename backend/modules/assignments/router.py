"""Pupils' lesson assignments, mounted under /api/learn.

    GET  /lessons/{slug}/assignment              where the pupil stands
    POST /lessons/{slug}/assignment/attempts     start (or resume) an attempt
    POST /assignment-attempts/{id}/submit        hand in answers; the server marks
    POST /assignment-attempts/{id}/solutions-seen  opened the worked solutions
    POST /lessons/{slug}/opened                  went back to the lesson page

The rules are in modules/assignments/service.py. Typed-number questions are
made from templates with a seed stored on the attempt (issue #109): marking
and the results page rebuild them from it, so their answers never leave the
server before hand-in.
"""

import random
from typing import Dict, Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.database import get_db
from core.drafts import drafts_served_to, visible_lessons
from core.security import get_current_user
from models.assignment import AssignmentAttempt
from models.course import Lesson
from models.progress import LessonProgress
from models.user import User
from modules.assignments import service
from modules.assignments.marking import numeric_correct

router = APIRouter(tags=["assignments"])


def _lesson(db: Session, user: User, slug: str) -> Lesson:
    # Same visibility rules as the lesson page itself.
    from modules.learn.router import _require_course_access, _require_shown

    lesson = db.query(Lesson).filter(Lesson.slug == slug).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    _require_shown(user, lesson.course, lesson)
    _require_course_access(db, user, lesson.course)
    return lesson


def _state(db: Session, user: User, lesson: Lesson) -> service.LessonState:
    return service.lesson_state(db, user, lesson, visible_lessons(lesson.course, user))


def _require_open(state: service.LessonState) -> None:
    if not state.open:
        raise HTTPException(status_code=403, detail={"code": "lesson_locked", "message": service.locked_message(state)})


def _attempts(db: Session, user: User, lesson: Lesson) -> list:
    return (
        db.query(AssignmentAttempt)
        .filter(AssignmentAttempt.user_id == user.id, AssignmentAttempt.lesson_id == lesson.id)
        .order_by(AssignmentAttempt.id)
        .all()
    )


def _attempt_questions_out(db: Session, attempt: AssignmentAttempt) -> list:
    by_id = service.attempt_items(db, attempt)
    return [
        service.served_question_out(by_id[qid], (attempt.option_orders or {}).get(qid))
        for qid in attempt.question_ids
        if qid in by_id
    ]


def _attempt_out(db: Session, attempt: AssignmentAttempt) -> dict:
    return {
        "id": attempt.id,
        "started_at": service.as_utc(attempt.started_at).isoformat(),
        "total_questions": attempt.total_questions,
        "test_out": bool(attempt.test_out),
        "questions": _attempt_questions_out(db, attempt),
    }


def _correct_answer_text(question) -> str:
    if question.type == "mcq":
        return question.options[question.correct_index]
    return service.format_number(question.answer, question.unit)


def _given_text(question, given, order) -> Optional[str]:
    if given is None or given == "":
        return None
    if question.type == "mcq":
        try:
            return question.options[order[int(given)]]
        except (ValueError, TypeError, IndexError):
            return None
    return str(given)


def _results_out(db: Session, attempt: AssignmentAttempt) -> dict:
    """A marked attempt: the score, and for each question whether it was
    right, the right answer and the worked solution."""
    by_id = service.attempt_items(db, attempt)
    results = []
    for qid in attempt.question_ids:
        question = by_id.get(qid)
        if question is None:
            continue
        order = (attempt.option_orders or {}).get(qid) or list(range(len(question.options or [])))
        correct = bool((attempt.results or {}).get(qid))
        results.append(
            {
                **service.served_question_out(question, order if question.type == "mcq" else None),
                "your_answer": _given_text(question, (attempt.answers or {}).get(qid), order),
                "is_correct": correct,
                "correct_answer": _correct_answer_text(question),
                "explanation": question.explanation,
            }
        )
    return {
        "attempt_id": attempt.id,
        "score": attempt.score,
        "passed": bool(attempt.passed),
        "pass_mark": service.PASS_MARK,
        "correct_count": attempt.correct_count,
        "total_questions": attempt.total_questions,
        "submitted_at": service.as_utc(attempt.submitted_at).isoformat() if attempt.submitted_at else None,
        "solutions_seen": attempt.solutions_seen_at is not None,
        "wrong_count": sum(1 for r in results if not r["is_correct"]),
        "results": results,
    }


def _needs_solutions(attempt: Optional[AssignmentAttempt]) -> bool:
    """A retry waits until the pupil has opened the worked solutions for the
    questions they got wrong."""
    return bool(
        attempt is not None
        and attempt.submitted_at is not None
        and not attempt.passed
        and attempt.solutions_seen_at is None
        and (attempt.correct_count or 0) < attempt.total_questions
    )


def _next_lesson(db: Session, user: User, lesson: Lesson) -> Optional[dict]:
    lessons = visible_lessons(lesson.course, user)
    states = service.course_states(db, user, lesson.course, lessons)
    after = [item for item in lessons if item.order_index > lesson.order_index or (item.order_index == lesson.order_index and item.id > lesson.id)]
    if not after:
        return None
    following = after[0]
    return {
        "id": following.slug,
        "title": following.title,
        "open": states[following.id].open,
        "number": lessons.index(following) + 1,
    }


def _overview(db: Session, user: User, lesson: Lesson) -> dict:
    state = _state(db, user, lesson)
    attempts = _attempts(db, user, lesson)
    submitted = [a for a in attempts if a.submitted_at is not None]
    in_progress = next((a for a in reversed(attempts) if a.submitted_at is None), None)
    last = submitted[-1] if submitted else None
    test_out = bool(lesson.course.test_out_enabled)

    blocked = None
    if not state.open:
        blocked = {"code": "lesson_locked", "message": service.locked_message(state)}
    elif not state.has_assignment:
        blocked = {"code": "no_assignment", "message": "No assignment yet."}
    elif not state.watched and not test_out and not in_progress:
        blocked = {"code": "not_watched", "message": _not_watched_message(lesson)}
    elif not in_progress and _needs_solutions(last):
        blocked = {"code": "read_solutions", "message": "Open the worked solutions first."}
    else:
        wait = None if in_progress else service.wait_state(db, user, lesson, submitted)
        if wait:
            blocked = {"code": "wait", "message": "Wait 2 minutes, or go back to the lesson first.", **wait}

    return {
        "success": True,
        "lesson": {"id": lesson.slug, "title": lesson.title, "lesson_type": lesson.lesson_type, "course_id": lesson.course.slug},
        **state.out(),
        "watched": state.watched,
        "question_count": state.question_count,
        "questions_per_attempt": service.attempt_size(
            len(service.available_questions(db, lesson.id, drafts_served_to(user))),
            len(service.available_templates(db, lesson.id, drafts_served_to(user))),
        ),
        "pass_mark": service.PASS_MARK,
        "test_out": test_out and not state.watched,
        "can_start": blocked is None,
        "blocked": blocked,
        "in_progress": _attempt_out(db, in_progress) if in_progress else None,
        "last_result": _results_out(db, last) if last else None,
        "next_lesson": _next_lesson(db, user, lesson),
    }


def _not_watched_message(lesson: Lesson) -> str:
    return "Read the lesson and mark it as read first." if lesson.lesson_type == "text" else "Watch the lesson and mark it as watched first."


@router.get("/lessons/{lesson_slug}/assignment")
def get_assignment(lesson_slug: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    lesson = _lesson(db, current_user, lesson_slug)
    return _overview(db, current_user, lesson)


@router.post("/lessons/{lesson_slug}/assignment/attempts")
def start_attempt(lesson_slug: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    lesson = _lesson(db, current_user, lesson_slug)
    overview = _overview(db, current_user, lesson)
    if overview["in_progress"]:
        # The same questions again: a pupil can't re-roll an attempt.
        return {"success": True, "attempt": overview["in_progress"]}
    blocked = overview["blocked"]
    if blocked:
        status = {"lesson_locked": 403, "wait": 429}.get(blocked["code"], 409)
        raise HTTPException(status_code=status, detail=blocked)

    pool = service.available_questions(db, lesson.id, drafts_served_to(current_user))
    template_rows = service.available_templates(db, lesson.id, drafts_served_to(current_user))
    attempts = _attempts(db, current_user, lesson)
    # Everything this pupil has seen on this lesson, so nothing repeats
    # while there is something unseen.
    seen_ids = {qid for a in attempts for qid in (a.question_ids or [])}
    seen_texts = {q.question for a in attempts if a.seed is not None for q in service.attempt_items(db, a).values()}
    seed = random.SystemRandom().getrandbits(62)
    questions = service.draw_items(pool, template_rows, seen_ids, seen_texts, seed)
    orders = {q.question_id: service.option_order(q) for q in questions if q.type == "mcq"}
    attempt = AssignmentAttempt(
        user_id=current_user.id,
        lesson_id=lesson.id,
        question_ids=[q.question_id for q in questions],
        option_orders=orders,
        total_questions=len(questions),
        test_out=not overview["watched"],
        started_at=service.utcnow(),
        seed=seed if template_rows else None,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return {"success": True, "attempt": _attempt_out(db, attempt)}


class SubmitRequest(BaseModel):
    # question id -> the option's position as shown (multiple choice), or
    # the typed answer (number questions). Nothing else is accepted: the
    # score is worked out here.
    answers: Dict[str, Union[int, str, None]] = Field(default_factory=dict)


def _own_attempt(db: Session, user: User, attempt_id: int) -> AssignmentAttempt:
    attempt = db.get(AssignmentAttempt, attempt_id)
    if not attempt or attempt.user_id != user.id:
        raise HTTPException(status_code=404, detail="Attempt not found")
    return attempt


@router.post("/assignment-attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: int, request: SubmitRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    attempt = _own_attempt(db, current_user, attempt_id)
    if attempt.submitted_at is not None:
        raise HTTPException(status_code=409, detail="This attempt has already been handed in")
    served = set(attempt.question_ids)
    unknown = sorted(set(request.answers) - served)
    if unknown:
        raise HTTPException(status_code=400, detail="Some answers are for questions that weren't in this attempt")

    by_id = service.attempt_items(db, attempt)
    results = {}
    for qid in attempt.question_ids:
        question = by_id.get(qid)
        given = request.answers.get(qid)
        if question is None:
            results[qid] = False
        elif question.type == "mcq":
            order = (attempt.option_orders or {}).get(qid) or list(range(len(question.options or [])))
            try:
                position = int(given)
                results[qid] = 0 <= position < len(order) and order[position] == question.correct_index
            except (TypeError, ValueError):
                results[qid] = False
        else:
            results[qid] = numeric_correct(given, question.answer, question.tolerance)

    correct = sum(1 for ok in results.values() if ok)
    total = attempt.total_questions or 1
    attempt.answers = {qid: request.answers.get(qid) for qid in attempt.question_ids}
    attempt.results = results
    attempt.correct_count = correct
    attempt.score = round(correct / total * 100)
    attempt.passed = attempt.score >= service.PASS_MARK
    attempt.submitted_at = service.utcnow()

    lesson = db.get(Lesson, attempt.lesson_id)
    if attempt.passed and attempt.test_out:
        # Tested out: the lesson counts as done, as if watched.
        progress = (
            db.query(LessonProgress)
            .filter(LessonProgress.user_id == current_user.id, LessonProgress.lesson_id == lesson.id)
            .first()
        )
        if not progress:
            progress = LessonProgress(user_id=current_user.id, lesson_id=lesson.id)
            db.add(progress)
        if not progress.watched:
            progress.watched = True
            progress.watched_at = service.utcnow()
    db.commit()

    state = _state(db, current_user, lesson)
    submitted = [a for a in _attempts(db, current_user, lesson) if a.submitted_at is not None]
    return {
        "success": True,
        **_results_out(db, attempt),
        "stuck": state.stuck,
        "failed_attempts": state.failed_attempts,
        "next_lesson": _next_lesson(db, current_user, lesson),
        "wait": None if attempt.passed else service.wait_state(db, current_user, lesson, submitted),
    }


@router.post("/assignment-attempts/{attempt_id}/solutions-seen")
def solutions_seen(attempt_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    attempt = _own_attempt(db, current_user, attempt_id)
    if attempt.submitted_at is None:
        raise HTTPException(status_code=409, detail="Hand in the attempt first")
    if attempt.solutions_seen_at is None:
        attempt.solutions_seen_at = service.utcnow()
        db.commit()
    return {"success": True, "solutions_seen": True}


@router.post("/lessons/{lesson_slug}/opened")
def lesson_opened(lesson_slug: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """The pupil opened the lesson page. Going back to the lesson lets them
    retry an assignment without the 2-minute wait."""
    lesson = _lesson(db, current_user, lesson_slug)
    _require_open(_state(db, current_user, lesson))
    progress = (
        db.query(LessonProgress)
        .filter(LessonProgress.user_id == current_user.id, LessonProgress.lesson_id == lesson.id)
        .first()
    )
    if not progress:
        progress = LessonProgress(user_id=current_user.id, lesson_id=lesson.id, watched=False)
        db.add(progress)
    progress.last_opened_at = service.utcnow()
    db.commit()
    return {"success": True}
