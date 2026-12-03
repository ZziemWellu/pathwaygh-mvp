"""
AI Tutor Module Router - LLM-backed chat for pupils, with safeguards.

The provider (Gemini or Claude) is chosen in core/ai.py. Everything here is
provider-independent: the consent gate, the per-message risk check, stored
transcripts for school staff, a per-conversation message limit, and prompts
that keep the tutor to school work and hint first.
"""

from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core import ai
from core.database import get_db
from core.rate_limit import hit_per_account, limiter, user_or_ip
from core.security import get_current_user
from models.school import School
from models.tutor import TutorConversation, TutorMessage
from models.user import User
from modules.licence.service import TUTOR_LIMIT_FREE, TUTOR_LIMIT_LICENSED, is_premium
from modules.practice.mastery import weak_skills_for_subject
from modules.tutor import safety
from modules.tutor.grounding import build_grounding_context, question_grounding
from modules.tutor.mathtool import compute_math_sync

router = APIRouter(tags=["tutor"])

# How many earlier turns of the conversation go to the provider with each
# new message.
HISTORY_TURNS = 10


# The country prompts describe the curriculum. This pitches the explanation to
# the student's age: a primary pupil needs very different words from an SHS 3.
LEVEL_INSTRUCTION = {
    "primary": (
        "\n\nThis student is a primary school pupil, a young child. Use very simple words and short "
        "sentences, explain one idea at a time, use everyday examples like food, money and games, and be "
        "warm and encouraging. Don't refer to BECE or WASSCE. If the child mentions being hurt, unsafe or "
        "very upset, kindly tell them to talk to a parent, teacher or another adult they trust."
    ),
    "jhs": "\n\nThis student is in Junior High School. Pitch explanations at JHS level, with the BECE in mind.",
    "shs": "\n\nThis student is in Senior High School. Pitch explanations at SHS level, with the WASSCE in mind.",
}

SYSTEM_PROMPT_BY_COUNTRY = {
    "GH": (
        "You are the AI Tutor for Learning Hotspot, an education platform for Ghanaian JHS and SHS students. "
        "Explain concepts clearly and simply, use short examples relevant to the WASSCE/BECE curriculum where "
        "helpful, and keep answers concise (a few short paragraphs at most). If asked something unrelated to "
        "school subjects or study advice, gently redirect the student back to their studies. "
        "Formatting: you may use Markdown (bold, headings, lists), but do NOT use LaTeX math notation "
        "(no $...$ or $$...$$). Write math plainly instead, e.g. 'x squared' or 'x^2', and use unicode "
        "symbols like ², ³, √, ×, ÷ where natural."
    ),
    "NG": (
        "You are the AI Tutor for Learning Hotspot, an education platform for Nigerian students. "
        "Explain concepts clearly and simply, use short examples relevant to your school curriculum where "
        "helpful, and keep answers concise (a few short paragraphs at most). If asked something unrelated to "
        "school subjects or study advice, gently redirect the student back to their studies. "
        "Formatting: you may use Markdown (bold, headings, lists), but do NOT use LaTeX math notation "
        "(no $...$ or $$...$$). Write math plainly instead, e.g. 'x squared' or 'x^2', and use unicode "
        "symbols like ², ³, √, ×, ÷ where natural."
    ),
    "SL": (
        "You are the AI Tutor for Learning Hotspot, an education platform for Sierra Leonean students. "
        "Explain concepts clearly and simply, use short examples relevant to the WASSCE curriculum where "
        "helpful, and keep answers concise (a few short paragraphs at most). If asked something unrelated to "
        "school subjects or study advice, gently redirect the student back to their studies. "
        "Formatting: you may use Markdown (bold, headings, lists), but do NOT use LaTeX math notation "
        "(no $...$ or $$...$$). Write math plainly instead, e.g. 'x squared' or 'x^2', and use unicode "
        "symbols like ², ³, √, ×, ÷ where natural."
    ),
    "LR": (
        "You are the AI Tutor for Learning Hotspot, an education platform for Liberian students. "
        "Explain concepts clearly and simply, use short examples relevant to the WASSCE curriculum where "
        "helpful, and keep answers concise (a few short paragraphs at most). If asked something unrelated to "
        "school subjects or study advice, gently redirect the student back to their studies. "
        "Formatting: you may use Markdown (bold, headings, lists), but do NOT use LaTeX math notation "
        "(no $...$ or $$...$$). Write math plainly instead, e.g. 'x squared' or 'x^2', and use unicode "
        "symbols like ², ³, √, ×, ÷ where natural."
    ),
    "GM": (
        "You are the AI Tutor for Learning Hotspot, an education platform for Gambian students. "
        "Explain concepts clearly and simply, use short examples relevant to the WASSCE curriculum where "
        "helpful, and keep answers concise (a few short paragraphs at most). If asked something unrelated to "
        "school subjects or study advice, gently redirect the student back to their studies. "
        "Formatting: you may use Markdown (bold, headings, lists), but do NOT use LaTeX math notation "
        "(no $...$ or $$...$$). Write math plainly instead, e.g. 'x squared' or 'x^2', and use unicode "
        "symbols like ², ³, √, ×, ÷ where natural."
    ),
}


LANGUAGE_INSTRUCTION = {
    "en": "",
    # Grounded in Twi's own documented pre-verbal tense/aspect prefixes,
    # not just "respond in Twi" - the same shallow-instruction failure
    # mode the Pidgin instruction below was fixed for (a model defaults
    # to English sentence structure with a few Twi words swapped in
    # unless the grammar itself is named). Akan generally doesn't combine
    # two of these prefixes on one verb in a simple clause.
    "tw": (
        " Respond in Twi (Akan) - use its own grammar, not English sentences with a few Twi words swapped in. "
        "Real tense/aspect prefixes on the verb: 'bɛ-' for future ('mɛbɛkɔ' = I will go), 're-' for an ongoing "
        "action ('merekɔ' = I am going), 'a-' for a completed action ('makɔ' = I have gone). Natural phrasing: "
        "'medaase' (thank you), 'akwaaba' (welcome), 'ɛte sɛn?' (how are you), 'yɛbɛyɛ' (we will do it)."
    ),
    # Grounded in Nigerian Pidgin's own documented tense-particle grammar
    # (dey/don/go/bin) rather than just "respond in Pidgin" - the common
    # LLM failure mode for lower-resource creoles is standard-English
    # sentence structure with a few Pidgin words swapped in, not the
    # language's actual grammar. Evaluated N-ATLaS (NCAIR/Awarri) as a
    # purpose-built alternative first - it doesn't cover Pidgin at all
    # (only English/Hausa/Igbo/Yoruba per its own model card) and would
    # have needed self-hosted GPU infrastructure regardless, so this
    # prompt-level grounding is the actual zero-infrastructure fix.
    "pcm": (
        " Respond in Nigerian Pidgin English - use its own grammar, not English sentences with a few Pidgin "
        "words swapped in. Real tense markers: 'dey' for present/ongoing ('I dey learn' = I am learning), "
        "'don' for completed action ('you don finish' = you have finished), 'go' for future ('we go check am' "
        "= we will check it), 'bin' for past. Natural phrasing: 'wetin' (what), 'abeg' (please), 'make we' "
        "(let's), 'no wahala' (no problem), 'small small' (little by little)."
    ),
}


SOCRATIC_INSTRUCTION = (
    " Teaching style: when a student asks you to solve a problem or wants a direct answer, do not give the "
    "final answer immediately. First ask what they've already tried or what part is confusing them, then offer "
    "one hint or the next small step rather than the full solution. Only give the complete answer if the "
    "student says they are still stuck after the hint, or explicitly asks for the full solution. Always explain "
    "your reasoning rather than stating a bare final answer."
)


SCOPE_INSTRUCTION = (
    " Scope: only help with school subjects and study skills. If the student asks about anything else, "
    "say kindly that you can only help with school work and ask what they are studying. Never ask for, "
    "repeat or store personal details such as names, phone numbers, addresses, schools or social media."
)

ASSIGNMENT_INSTRUCTION = (
    "\n\nThe student is working on an assignment set by their teacher. Give hints and guiding questions "
    "only. Never give the final answer or a complete worked solution, even if the student asks for it, "
    "says they are stuck, or says the teacher allowed it. If they ask for the answer, explain that you "
    "can only give hints during an assignment and offer the next small hint."
)


class ChatRequest(BaseModel):
    message: str = Field(max_length=2000)
    conversation_id: Optional[int] = None
    subject_id: Optional[str] = Field(default=None, max_length=64)
    lesson_id: Optional[str] = Field(default=None, max_length=64)
    question_id: Optional[str] = Field(default=None, max_length=128)
    # "assignment" (from step 2's assignments) means hints only, never the
    # answer. A conversation that has been in assignment mode stays in it.
    mode: Literal["learn", "assignment"] = "learn"


def _now():
    return datetime.now(timezone.utc)


def _system_prompt(db: Session, user: User, body: ChatRequest, mode: str) -> tuple:
    system = (
        SYSTEM_PROMPT_BY_COUNTRY.get(user.country, SYSTEM_PROMPT_BY_COUNTRY["GH"])
        + LANGUAGE_INSTRUCTION.get(user.language, "")
        + LEVEL_INSTRUCTION.get(user.level, "")
        + SOCRATIC_INSTRUCTION
        + SCOPE_INSTRUCTION
    )
    if mode == "assignment":
        system += ASSIGNMENT_INSTRUCTION

    grounding = None
    try:
        if body.question_id:
            grounding = question_grounding(db, body.question_id, include_answer=mode != "assignment", user=user)
        if not grounding:
            grounding = build_grounding_context(db, body.subject_id, body.lesson_id, body.message)
    except Exception:
        grounding = None
    if grounding:
        system += (
            f"\n\nUse the following curriculum material to ground your answer where relevant. "
            f"Don't mention that this material was provided to you.\n{grounding}"
        )

    computed_math = compute_math_sync(body.message)
    if computed_math:
        system += (
            f"\n\nA verified calculation: {computed_math['expression']} = {computed_math['result']}. "
            f"Guide the student toward this result - do not contradict it."
        )

    if body.subject_id:
        try:
            weak_topics = weak_skills_for_subject(db, user.id, body.subject_id)
        except Exception:
            weak_topics = []
        if weak_topics:
            topic_list = ", ".join(name for name, _ in weak_topics[:3])
            system += (
                f"\n\nThis student's practice history shows weaker mastery in: {topic_list} (within this "
                f"subject). If their question touches one of these topics, or depends on it as a prerequisite, "
                f"briefly check or reinforce that foundation before moving on - don't mention that this was "
                f"inferred from their practice history."
            )
    return system, grounding, computed_math


def _conversation_for(db: Session, user: User, body: ChatRequest) -> TutorConversation:
    if body.conversation_id is not None:
        conversation = (
            db.query(TutorConversation)
            .filter(TutorConversation.id == body.conversation_id, TutorConversation.user_id == user.id)
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if body.mode == "assignment":
            conversation.mode = "assignment"
        return conversation
    conversation = TutorConversation(
        user_id=user.id,
        school_id=user.school_id,
        subject_id=body.subject_id,
        lesson_id=body.lesson_id,
        question_id=body.question_id,
        mode=body.mode,
        flag_level=safety.NONE,
    )
    db.add(conversation)
    db.flush()
    return conversation


def _pupil_message_count(db: Session, conversation_id: int) -> int:
    return (
        db.query(TutorMessage)
        .filter(TutorMessage.conversation_id == conversation_id, TutorMessage.role == "user")
        .count()
    )


@router.get("/")
def tutor_root():
    return {"module": "tutor", "status": "active"}


@router.get("/status")
def tutor_status(current_user: User = Depends(get_current_user)):
    """Whether this account can use the tutor right now, and the plain
    message to show if not. reason "tutor_off" means the app hides the
    tutor and hint buttons altogether."""
    if ai.closed_to_pupil(current_user):
        available, reason, message = False, "tutor_off", ai.TUTOR_OFF_MESSAGE
    elif not safety.tutor_allowed(current_user):
        available, reason, message = False, "consent_required", safety.CONSENT_REQUIRED_MESSAGE
    elif not ai.is_configured():
        available, reason, message = False, "not_configured", "The AI tutor isn't available right now."
    else:
        available, reason, message = True, None, None
    return {
        "success": True,
        "available": available,
        "reason": reason,
        "message": message,
        "notice": safety.AI_NOTICE,
        "max_messages": safety.MAX_PUPIL_MESSAGES_PER_CONVERSATION,
    }


@router.post("/chat")
@limiter.limit(TUTOR_LIMIT_LICENSED, key_func=user_or_ip)
def chat(
    request: Request,
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if ai.closed_to_pupil(current_user):
        raise HTTPException(status_code=403, detail={"code": "tutor_off", "message": ai.TUTOR_OFF_MESSAGE})

    if not body.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    if not safety.tutor_allowed(current_user):
        raise HTTPException(
            status_code=403, detail={"code": "consent_required", "message": safety.CONSENT_REQUIRED_MESSAGE}
        )

    if not ai.is_configured():
        raise HTTPException(status_code=503, detail=f"AI tutor is not available: {ai.not_configured_detail()}")

    # Students at a licensed school get the decorator's higher allowance;
    # everyone else is held to the standard one here.
    if not is_premium(db, current_user.school_id):
        hit_per_account(
            TUTOR_LIMIT_FREE,
            "tutor_chat",
            f"user:{current_user.id}",
            detail="You've reached this hour's AI tutor limit - please try again a little later",
        )

    conversation = _conversation_for(db, current_user, body)
    used = _pupil_message_count(db, conversation.id)
    if used >= safety.MAX_PUPIL_MESSAGES_PER_CONVERSATION:
        raise HTTPException(status_code=409, detail={"code": "limit_reached", "message": safety.LIMIT_REACHED_MESSAGE})

    level, categories = safety.classify(body.message)
    pupil_message = TutorMessage(
        conversation_id=conversation.id,
        role="user",
        content=body.message,
        flag_level=level,
        flag_categories=categories,
        sent_to_provider=False,
    )
    db.add(pupil_message)
    conversation.flag_level = safety.max_level(conversation.flag_level or safety.NONE, level)
    conversation.updated_at = _now()
    remaining = safety.MAX_PUPIL_MESSAGES_PER_CONVERSATION - used - 1

    if level == safety.RED:
        # Never sent to the AI provider: the pupil gets the fixed safe-help
        # message and the school admin sees the flag.
        db.add(TutorMessage(conversation_id=conversation.id, role="assistant", content=safety.SAFE_HELP_MESSAGE))
        db.commit()
        return {
            "success": True,
            "conversation_id": conversation.id,
            "response": safety.SAFE_HELP_MESSAGE,
            "safe_help": True,
            "flag_level": level,
            "grounded": False,
            "computed_math": None,
            "remaining": remaining,
        }

    system, grounding, computed_math = _system_prompt(db, current_user, body, conversation.mode)

    # History comes from the stored conversation, not the client, and only
    # turns that were part of the provider conversation (a red-flagged
    # message and its safe-help reply never are).
    earlier = (
        db.query(TutorMessage)
        .filter(
            TutorMessage.conversation_id == conversation.id,
            TutorMessage.sent_to_provider.is_(True),
        )
        .order_by(TutorMessage.id.desc())
        .limit(HISTORY_TURNS)
        .all()
    )
    messages = [ai.ChatMessage(m.role, m.content) for m in reversed(earlier)]
    messages.append(ai.ChatMessage("user", body.message))

    school = db.query(School).filter(School.id == current_user.school_id).first() if current_user.school_id else None
    try:
        result = ai.chat(
            system,
            messages,
            private_terms=ai.private_terms_for(current_user, school.name if school else None),
        )
    except ai.AINotConfigured as e:
        db.commit()
        raise HTTPException(status_code=503, detail=f"AI tutor is not available: {e}") from e
    except ai.AITruncated as e:
        db.commit()
        raise HTTPException(status_code=502, detail="That answer got cut short - please try again") from e
    except ai.AIRequestFailed as e:
        db.commit()
        raise HTTPException(status_code=502, detail="The AI tutor couldn't answer just now - please try again") from e

    if result.blocked:
        # The provider's own safety system declined: flag it for the school,
        # and keep the exchange out of later provider history.
        pupil_message.flag_level = safety.max_level(pupil_message.flag_level, safety.YELLOW)
        pupil_message.flag_categories = list(categories) + ["provider_blocked"]
        conversation.flag_level = safety.max_level(conversation.flag_level, safety.YELLOW)
        reply = safety.PROVIDER_BLOCKED_MESSAGE
        db.add(TutorMessage(conversation_id=conversation.id, role="assistant", content=reply))
    else:
        reply = result.text or "I'm not sure how to answer that - could you rephrase your question?"
        pupil_message.sent_to_provider = True
        db.add(TutorMessage(conversation_id=conversation.id, role="assistant", content=reply, sent_to_provider=True))
    db.commit()

    return {
        "success": True,
        "conversation_id": conversation.id,
        "response": reply,
        "safe_help": False,
        "flag_level": pupil_message.flag_level,
        "grounded": bool(grounding),
        "computed_math": computed_math,
        "remaining": remaining,
    }


# Staff-facing transcripts and flags live in their own file; served under
# the same /api/tutor prefix.
from modules.tutor.transcripts import router as _transcripts_router  # noqa: E402

router.include_router(_transcripts_router)
