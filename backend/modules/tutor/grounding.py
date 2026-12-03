"""
Retrieval grounding for the AI tutor. Two paths, tried in order:

1. Lesson content (`Lesson.content`, a markdown body) - real code, but
   every seeded lesson has `content=NULL` today, so this path is
   currently dormant. It activates automatically the moment real lesson
   content gets authored, with no further code changes.
2. Practice question bank content (`practice/questions.json`, via
   modules.practice.mastery.load_questions) - genuinely populated today.
   Each question's `explanation` field is the only substantive, real
   text anywhere in the platform right now.
"""

import re
from typing import Optional

from sqlalchemy.orm import Session

from models.course import Lesson
from core.drafts import shown_to
from modules.practice.mastery import load_questions

MAX_LESSON_CONTENT_CHARS = 2000
MAX_GROUNDING_ITEMS = 8

_WORD_RE = re.compile(r"[a-z0-9]+")


def _lesson_grounding(db: Session, lesson_id: str) -> Optional[str]:
    lesson = db.query(Lesson).filter(Lesson.slug == lesson_id).first()
    # A draft lesson only grounds the tutor where students may read it.
    if not lesson or not lesson.content or not shown_to(lesson.review_status, None):
        return None
    return f'Lesson content for "{lesson.title}":\n{lesson.content[:MAX_LESSON_CONTENT_CHARS]}'


def _keywords(text: str) -> set:
    return {w for w in _WORD_RE.findall(text.lower()) if len(w) >= 3}


def _subject_grounding(db: Session, subject_id: str, message: str) -> Optional[str]:
    data = load_questions(db)
    subject = next((s for s in data.get("subjects", []) if s["id"] == subject_id), None)
    if not subject:
        return None

    candidates = []
    for topic in subject.get("topics", []):
        for q in topic.get("questions", []):
            explanation = q.get("explanation", "")
            candidates.append((topic["name"], q.get("question", ""), explanation))
    if not candidates:
        return None

    message_keywords = _keywords(message)
    scored = []
    for topic_name, question, explanation in candidates:
        overlap = len(message_keywords & _keywords(f"{question} {explanation}"))
        scored.append((overlap, topic_name, question, explanation))
    scored.sort(key=lambda item: item[0], reverse=True)

    top = [item for item in scored if item[0] > 0][:MAX_GROUNDING_ITEMS]
    if not top:
        # Nothing matched the message's keywords - fall back to a
        # representative sample so the tutor still has some grounding
        # rather than none, rather than giving up on this subject entirely.
        top = scored[:MAX_GROUNDING_ITEMS]

    lines = [f'Curriculum material for subject "{subject["name"]}":']
    for _, topic_name, question, explanation in top:
        lines.append(f"- [{topic_name}] Q: {question} A: {explanation}")
    return "\n".join(lines)


def question_grounding(db: Session, question_id: str, include_answer: bool = True) -> Optional[str]:
    """The practice question the pupil pressed "Ask for a hint" on. In
    assignment mode the answer is left out entirely, so the tutor can't give
    it away even if asked."""
    data = load_questions(db)
    for subject in data.get("subjects", []):
        for topic in subject.get("topics", []):
            for q in topic.get("questions", []):
                if str(q.get("id")) != str(question_id):
                    continue
                lines = [f'The student is stuck on this practice question ({subject["name"]}, {topic["name"]}):', q.get("question", "")]
                if q.get("options"):
                    lines.append("Options: " + " | ".join(str(o) for o in q["options"]))
                if include_answer:
                    lines.append(
                        f"Correct answer (for your reference only - do not reveal it unless the student is still "
                        f"stuck after hints): {q.get('correct', '')}. Worked explanation: {q.get('explanation', '')}"
                    )
                return "\n".join(lines)
    return _assignment_question_grounding(db, question_id)


def _assignment_question_grounding(db: Session, question_id: str) -> Optional[str]:
    """A lesson assignment question. Its answer and worked solution are never
    given to the tutor: the assignment decides whether the next lesson opens,
    so hints only."""
    from models.assignment import AssignmentQuestion

    q = db.query(AssignmentQuestion).filter(AssignmentQuestion.question_id == str(question_id)).first()
    if q is None or q.lesson is None:
        return None
    lines = [f'The student is stuck on this assignment question for the lesson "{q.lesson.title}":', q.question]
    if q.type == "mcq" and q.options:
        lines.append("Options: " + " | ".join(str(o) for o in q.options))
    elif q.unit:
        lines.append(f"The answer is a number, in {q.unit}.")
    return "\n".join(lines)


def build_grounding_context(
    db: Session, subject_id: Optional[str], lesson_id: Optional[str], message: str
) -> Optional[str]:
    if lesson_id:
        grounding = _lesson_grounding(db, lesson_id)
        if grounding:
            return grounding

    if subject_id:
        return _subject_grounding(db, subject_id, message)

    return None
