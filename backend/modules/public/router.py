"""Public, signed-out facts about what is live, so the landing page can show
every feature and country honestly: what works today, and what is coming."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core import ai, whatsapp
from core.availability import COUNTRIES, course_counts, practice_question_counts
from core.database import get_db

router = APIRouter(tags=["public"])

# Lessons have no language of their own yet: every one is written in English.
# Twi or Pidgin joins this list once lesson content exists in it.
LESSON_LANGUAGES = ["en"]


@router.get("/status")
def public_status(db: Session = Depends(get_db)):
    courses = course_counts(db)
    questions = practice_question_counts(db)
    return {
        # Pupils can use the tutor only with a provider they may use, and its key set.
        "tutor_for_pupils": ai.tutor_open_to_pupils(),
        "whatsapp_summaries": whatsapp.is_configured(),
        "lesson_languages": LESSON_LANGUAGES,
        "countries": [
            {"code": code, "courses": courses.get(code, 0), "practice_questions": questions.get(code, 0)}
            for code in COUNTRIES
        ],
    }
