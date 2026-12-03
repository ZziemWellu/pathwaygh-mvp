"""
AI Questions Module Router - on-demand, verified bonus Mathematics
practice questions (see generator.py for why this is scoped to math
only and never touches BKT mastery).
"""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from core import ai
from core.rate_limit import limiter, user_or_ip
from core.security import get_current_user
from models.user import User
from modules.ai_questions.generator import generate_math_question

router = APIRouter(tags=["ai_questions"])


class GenerateQuestionRequest(BaseModel):
    topic: Optional[str] = None
    difficulty: Literal["easy", "medium", "hard"] = "medium"


@router.get("/")
def ai_questions_root():
    return {"module": "ai_questions", "status": "active"}


@router.get("/status")
def ai_questions_status(current_user: User = Depends(get_current_user)):
    """Whether this account may make AI practice questions right now."""
    return {"success": True, "available": not ai.closed_to_pupil(current_user)}


@router.post("/generate")
@limiter.limit("10/hour", key_func=user_or_ip)
def generate_question(
    request: Request,
    body: GenerateQuestionRequest,
    current_user: User = Depends(get_current_user),
):
    # Pupils never reach Gemini (core/ai.py): staff testing only.
    if ai.closed_to_pupil(current_user):
        raise HTTPException(status_code=403, detail={"code": "ai_off", "message": "AI practice questions aren't switched on yet."})
    if not ai.is_configured():
        raise HTTPException(status_code=503, detail=f"AI question generation is not available: {ai.not_configured_detail()}")

    question = generate_math_question(
        body.topic, body.difficulty, level=current_user.level, private_terms=ai.private_terms_for(current_user)
    )
    if question is None:
        raise HTTPException(
            status_code=502,
            detail="Could not generate a verified question right now - please try again",
        )

    return {"success": True, "question": question, "tracked": False}
