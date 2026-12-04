"""
Practice Module Router
"""

import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.database import get_db
from core.drafts import drafts_served_to
from core.levels import primary_class
from core.security import get_current_user, get_current_user_optional
from models.active_quiz import ActiveQuiz
from models.quiz_attempt import QuizAttempt
from models.skill_mastery import SkillMastery
from models.user import User
from modules.gamification.service import award_for_quiz_completed
from modules.practice.mastery import (
    allocate_adaptive_slots,
    effective_mastery,
    load_questions,
    question_is_for_class,
    record_sub_skill_attempt,
    record_topic_attempt,
    subject_is_for_level,
    topic_names_by_id,
)

router = APIRouter(tags=["practice"])


class QuizStartRequest(BaseModel):
    # None = a mixed "quick quiz" across every subject in the student's
    # country; each question still credits mastery to its own subject.
    subject_id: Optional[str] = None
    topic: Optional[str] = None
    difficulty: Optional[str] = None
    question_count: Optional[int] = 5


class QuizSubmitRequest(BaseModel):
    quiz_id: str
    answers: Dict[int, str]
    time_spent: Optional[int] = 30


# In-flight quizzes keep their correct answers server-side between start and
# submit. They live in the database (ActiveQuiz), not process memory, so any
# worker can accept the submit and a deploy doesn't lose a student's quiz.
# Completed results are persisted to QuizAttempt.
ACTIVE_QUIZ_TTL = timedelta(hours=6)
# Per-question maps keyed by question index - JSON storage turns int keys
# into strings, so they're converted back on load.
_INDEXED_KEYS = ("correct_answers", "topic_ids", "subject_ids", "sub_skills")


def _save_active_quiz(db: Session, quiz_id: str, user_id: int, data: dict) -> None:
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - ACTIVE_QUIZ_TTL
    db.query(ActiveQuiz).filter(ActiveQuiz.created_at < cutoff).delete(synchronize_session=False)
    db.add(ActiveQuiz(id=quiz_id, user_id=user_id, data=data))
    db.commit()


def _load_active_quiz(db: Session, quiz_id: str, user_id: int):
    row = db.get(ActiveQuiz, quiz_id)
    if row is None or row.user_id != user_id:
        return None, None
    data = dict(row.data)
    for key in _INDEXED_KEYS:
        data[key] = {int(k): v for k, v in (data.get(key) or {}).items()}
    return data, row


def get_all_questions(
    subject_id: Optional[str] = None,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    country: Optional[str] = None,
    level: Optional[str] = None,
    class_number: Optional[int] = None,
    db: Optional[Session] = None,
    include_drafts: Optional[bool] = None,
):
    data = load_questions(db, include_drafts)
    all_questions = []
    for subject in data.get("subjects", []):
        if subject_id and subject["id"] != subject_id:
            continue
        if country and subject.get("country") != country:
            continue
        if not subject_is_for_level(subject, level):
            continue
        for topic_data in subject.get("topics", []):
            if topic and topic_data["id"] != topic:
                continue
            for q in topic_data.get("questions", []):
                if difficulty and q.get("difficulty") != difficulty:
                    continue
                if not question_is_for_class(q, class_number):
                    continue
                q["subject_id"] = subject["id"]
                q["subject_name"] = subject["name"]
                q["topic_id"] = topic_data["id"]
                q["topic_name"] = topic_data["name"]
                q.setdefault("sub_skill", None)
                all_questions.append(q)
    return all_questions


@router.get("/")
def practice_root(db: Session = Depends(get_db)):
    data = load_questions(db)
    subjects = data.get("subjects", [])
    return {
        "module": "practice",
        "status": "active",
        "subjects_count": len(subjects),
        "total_questions": sum(len(t.get("questions", [])) for s in subjects for t in s.get("topics", [])),
    }


@router.get("/subjects")
def get_subjects(
    country: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    # Default a signed-in student to their own country's question banks.
    # Every country's bank reuses the same names ("Mathematics", "English
    # Language"), so without this a Ghanaian student saw five identical
    # "Mathematics" cards (GH/NG/SL/LR/GM) on Practice and in the tutor's
    # subject picker, with no way to tell which syllabus each one was.
    # An explicit ?country= still wins; anonymous callers still get all.
    if country is None and current_user is not None:
        country = current_user.country
    level = current_user.level if current_user is not None else None
    class_number = primary_class(current_user.grade) if current_user is not None else None
    data = load_questions(db, drafts_served_to(current_user))
    # Per-subject mastery (mean decayed mastery of the topics practised), so
    # Practice can show progress per subject. None until the student has
    # answered something in that subject.
    mastery_by_subject: dict = {}
    if current_user is not None:
        for m in db.query(SkillMastery).filter(SkillMastery.user_id == current_user.id).all():
            mastery_by_subject.setdefault(m.subject_id, []).append(effective_mastery(m))
    subjects = []
    for s in data.get("subjects", []):
        if country and s.get("country") != country:
            continue
        if not subject_is_for_level(s, level):
            continue
        topics = []
        question_count = 0
        for t in s.get("topics", []):
            q_count = sum(1 for q in t.get("questions", []) if question_is_for_class(q, class_number))
            if not q_count:
                continue
            question_count += q_count
            topics.append({"id": t["id"], "name": t["name"], "question_count": q_count})
        if not question_count:
            continue
        practised = mastery_by_subject.get(s["id"], [])
        subjects.append(
            {
                "id": s["id"],
                "name": s["name"],
                "icon": s.get("icon", "\U0001F4DA"),
                "topics": topics,
                "question_count": question_count,
                "mastery": round(sum(practised) / len(practised) * 100) if practised else None,
                "topics_practised": len(practised),
            }
        )
    return {"success": True, "subjects": subjects}


@router.get("/subject/{subject_id}")
def get_subject(subject_id: str, db: Session = Depends(get_db)):
    data = load_questions(db)
    for s in data.get("subjects", []):
        if s["id"] == subject_id:
            # This route is public, so it never includes answers or explanations.
            topics = [
                {
                    "id": t["id"],
                    "name": t["name"],
                    "questions": [
                        {"id": q["id"], "question": q["question"], "options": q.get("options", []), "difficulty": q.get("difficulty")}
                        for q in t.get("questions", [])
                    ],
                }
                for t in s.get("topics", [])
            ]
            return {"success": True, "subject": {**{k: v for k, v in s.items() if k != "topics"}, "topics": topics}}
    raise HTTPException(status_code=404, detail=f"Subject '{subject_id}' not found")


@router.post("/quiz/start")
def start_quiz(
    request: QuizStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    questions = get_all_questions(
        request.subject_id, request.topic, request.difficulty, current_user.country, current_user.level,
        primary_class(current_user.grade), db, drafts_served_to(current_user),
    )
    if not questions:
        raise HTTPException(status_code=404, detail="No questions found for the selected criteria")

    count = min(request.question_count or 5, len(questions))

    if request.topic:
        # An explicit topic filter is a manual override - keep plain
        # random selection within that one topic, unchanged.
        selected = random.sample(questions, count)
    else:
        # Adaptive path (what every real quiz-start actually goes through
        # today, since the frontend never sends a topic filter): bias
        # selection toward whichever topics this student has mastered
        # least. See modules/practice/mastery.py.
        questions_by_topic: Dict[str, list] = {}
        for q in questions:
            questions_by_topic.setdefault(q.get("topic_id"), []).append(q)

        mastery_rows = (
            db.query(SkillMastery)
            .filter(SkillMastery.user_id == current_user.id, SkillMastery.subject_id.in_({q["subject_id"] for q in questions}))
            .all()
        )
        masteries = {m.topic_id: effective_mastery(m) for m in mastery_rows}
        topic_question_counts = {topic_id: len(qs) for topic_id, qs in questions_by_topic.items()}
        slots = allocate_adaptive_slots(topic_question_counts, masteries, count)

        selected = []
        for topic_id, slot_count in slots.items():
            if slot_count > 0:
                selected.extend(random.sample(questions_by_topic[topic_id], slot_count))
        random.shuffle(selected)

    quiz_id = f"quiz_{uuid.uuid4().hex[:8]}"
    quiz_data = {
        "id": quiz_id,
        "user_id": current_user.id,
        "subject_id": request.subject_id,
        "topic": request.topic,
        "correct_answers": {i: q["correct"] for i, q in enumerate(selected)},
        "topic_ids": {i: q.get("topic_id") for i, q in enumerate(selected)},
        "subject_ids": {i: q.get("subject_id") for i, q in enumerate(selected)},
        "sub_skills": {i: q.get("sub_skill") for i, q in enumerate(selected)},
        "questions": [
            {"id": q["id"], "subject_id": q.get("subject_id"), "question": q["question"], "options": q.get("options", []), "difficulty": q.get("difficulty", "medium"), "review_status": q.get("review_status")}
            for q in selected
        ],
    }
    _save_active_quiz(db, quiz_id, current_user.id, quiz_data)

    return {"success": True, "id": quiz_id, "questions": quiz_data["questions"], "total": len(quiz_data["questions"])}


@router.post("/quiz/submit")
def submit_quiz(
    request: QuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz, quiz_row = _load_active_quiz(db, request.quiz_id, current_user.id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    correct_answers = quiz.get("correct_answers", {})
    topic_ids = quiz.get("topic_ids", {})
    sub_skills = quiz.get("sub_skills", {})
    quiz_questions = quiz.get("questions", [])
    subject_ids = quiz.get("subject_ids", {})
    correct_count = 0
    results = []
    # Fresh per request: a single quiz commonly has multiple questions from
    # the same topic, and record_topic_attempt/record_sub_skill_attempt need
    # this to avoid trying to insert the same mastery row twice.
    mastery_cache: dict = {}
    sub_skill_cache: dict = {}
    for i, answer in request.answers.items():
        idx = int(i)
        is_correct = answer == correct_answers.get(idx, "")
        if is_correct:
            correct_count += 1
        results.append({"question_index": idx, "user_answer": answer, "correct_answer": correct_answers.get(idx, ""), "is_correct": is_correct})

        topic_id = topic_ids.get(idx)
        subject_id = subject_ids.get(idx) or quiz.get("subject_id")
        if topic_id and subject_id and idx < len(quiz_questions):
            num_options = len(quiz_questions[idx].get("options", []))
            record_topic_attempt(db, mastery_cache, current_user.id, subject_id, topic_id, is_correct, num_options)
            record_sub_skill_attempt(
                db, sub_skill_cache, current_user.id, subject_id, topic_id, sub_skills.get(idx), is_correct, num_options
            )

    total = len(correct_answers)
    score = round((correct_count / total) * 100) if total > 0 else 0

    db.add(
        QuizAttempt(
            user_id=current_user.id,
            quiz_id=request.quiz_id,
            subject_id=quiz.get("subject_id"),
            score=score,
            total_questions=total,
            answers={str(k): v for k, v in request.answers.items()},
            time_spent=request.time_spent,
        )
    )
    gamification = award_for_quiz_completed(db, current_user, correct_count) if total > 0 else None
    db.delete(quiz_row)  # same transaction as the attempt: a quiz can't be submitted twice
    db.commit()

    return {
        "success": True,
        "score": score,
        "correct": correct_count,
        "incorrect": total - correct_count,
        "total": total,
        "results": results,
        "time_spent": request.time_spent or 30,
        "gamification": gamification,
    }


@router.get("/history")
def get_quiz_history(
    limit: Optional[int] = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == current_user.id)
        .order_by(QuizAttempt.completed_at.desc())
        .limit(limit or 20)
        .all()
    )
    history = [
        {
            "quiz_id": a.quiz_id,
            "score": a.score,
            "correct": round(a.score / 100 * a.total_questions) if a.total_questions else 0,
            "total": a.total_questions,
            "date": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in attempts
    ]
    return {"success": True, "history": history, "total": len(history)}


def _topic_mastery_for(db: Session, user_id: int) -> list:
    # Sorted/rounded on the decayed (effective) value, not the raw stored
    # one, so a topic left untouched for weeks shows its actual current
    # mastery rather than a stale high-water mark - see mastery.py's
    # decay_mastery/effective_mastery.
    rows = db.query(SkillMastery).filter(SkillMastery.user_id == user_id).all()
    topic_names = topic_names_by_id(db)
    entries = [
        {
            "subject_id": m.subject_id,
            "topic_id": m.topic_id,
            "topic_name": topic_names.get(m.topic_id, m.topic_id),
            "mastery_probability": round(effective_mastery(m), 3),
            "attempts_count": m.attempts_count,
        }
        for m in rows
    ]
    return sorted(entries, key=lambda e: e["mastery_probability"])


@router.get("/statistics")
def get_quiz_statistics(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    attempts = db.query(QuizAttempt).filter(QuizAttempt.user_id == current_user.id).all()
    if not attempts:
        return {
            "success": True,
            "total_quizzes": 0,
            "average_score": 0,
            "best_score": 0,
            "total_questions": 0,
            "accuracy": 0,
            "topic_mastery": _topic_mastery_for(db, current_user.id),
        }

    total_questions = sum(a.total_questions for a in attempts)
    correct_answers = sum(round(a.score / 100 * a.total_questions) for a in attempts)

    by_subject: Dict[str, list] = {}
    for a in attempts:
        if a.subject_id:
            by_subject.setdefault(a.subject_id, []).append(a.score)
    subject_averages = {subject: round(sum(scores) / len(scores)) for subject, scores in by_subject.items()}

    return {
        "success": True,
        "total_quizzes": len(attempts),
        "average_score": round(sum(a.score for a in attempts) / len(attempts)),
        "best_score": max(a.score for a in attempts),
        "topic_mastery": _topic_mastery_for(db, current_user.id),
        "total_questions": total_questions,
        "accuracy": round((correct_answers / total_questions) * 100) if total_questions else 0,
        "subject_averages": subject_averages,
    }
