"""
AI tutor transcripts and flags, for adults.

- A school admin (the school's staff account) reads conversations pupils had
  while at their school, and sees and clears that school's flags.
- A platform admin reads every conversation and every flag.
- Anyone else, including staff of another school, gets 403.

Access is by the conversation's school_id (the pupil's school when it
started), never by a school id the caller sends.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import get_current_user
from models.tutor import TutorConversation, TutorMessage
from models.user import User
from modules.tutor import safety

router = APIRouter()


def require_tutor_reviewer(user: User = Depends(get_current_user)) -> User:
    if user.is_admin or (user.is_school_admin and user.school_id):
        return user
    raise HTTPException(status_code=403, detail="Only school staff and platform admins can read tutor conversations")


def _scoped(query, reviewer: User):
    if reviewer.is_admin:
        return query
    return query.filter(TutorConversation.school_id == reviewer.school_id)


def _can_read(reviewer: User, conversation: TutorConversation) -> bool:
    return reviewer.is_admin or (conversation.school_id is not None and conversation.school_id == reviewer.school_id)


def _iso(value) -> Optional[str]:
    return value.isoformat() if value else None


def _students_by_id(db: Session, ids) -> dict:
    ids = {i for i in ids if i is not None}
    if not ids:
        return {}
    return {u.id: u for u in db.query(User).filter(User.id.in_(ids)).all()}


def _student_out(user: Optional[User]) -> dict:
    if user is None:
        return {"id": None, "full_name": None}
    return {"id": user.id, "full_name": user.full_name, "username": user.username, "level": user.level}


@router.get("/transcripts")
def list_transcripts(
    student_id: Optional[int] = None,
    flagged_only: bool = False,
    reviewer: User = Depends(require_tutor_reviewer),
    db: Session = Depends(get_db),
):
    query = _scoped(db.query(TutorConversation), reviewer)
    if student_id is not None:
        query = query.filter(TutorConversation.user_id == student_id)
    if flagged_only:
        query = query.filter(TutorConversation.flag_level != safety.NONE)
    conversations = query.order_by(TutorConversation.updated_at.desc()).limit(200).all()
    students = _students_by_id(db, [c.user_id for c in conversations])
    counts = {}
    if conversations:
        for conversation_id, in db.query(TutorMessage.conversation_id).filter(
            TutorMessage.conversation_id.in_([c.id for c in conversations]), TutorMessage.role == "user"
        ):
            counts[conversation_id] = counts.get(conversation_id, 0) + 1
    return {
        "success": True,
        "conversations": [
            {
                "id": c.id,
                "student": _student_out(students.get(c.user_id)),
                "subject_id": c.subject_id,
                "lesson_id": c.lesson_id,
                "question_id": c.question_id,
                "mode": c.mode,
                "flag_level": c.flag_level,
                "pupil_messages": counts.get(c.id, 0),
                "created_at": _iso(c.created_at),
                "updated_at": _iso(c.updated_at),
            }
            for c in conversations
        ],
    }


@router.get("/transcripts/{conversation_id}")
def get_transcript(
    conversation_id: int, reviewer: User = Depends(require_tutor_reviewer), db: Session = Depends(get_db)
):
    conversation = db.query(TutorConversation).filter(TutorConversation.id == conversation_id).first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if not _can_read(reviewer, conversation):
        raise HTTPException(status_code=403, detail="This conversation belongs to a pupil at another school")
    student = db.query(User).filter(User.id == conversation.user_id).first()
    return {
        "success": True,
        "conversation": {
            "id": conversation.id,
            "student": _student_out(student),
            "subject_id": conversation.subject_id,
            "lesson_id": conversation.lesson_id,
            "question_id": conversation.question_id,
            "mode": conversation.mode,
            "flag_level": conversation.flag_level,
            "created_at": _iso(conversation.created_at),
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "flag_level": m.flag_level,
                    "flag_categories": m.flag_categories or [],
                    "sent_to_provider": m.sent_to_provider,
                    "flag_reviewed_at": _iso(m.flag_reviewed_at),
                    "created_at": _iso(m.created_at),
                }
                for m in conversation.messages
            ],
        },
    }


@router.get("/flags")
def list_flags(
    include_reviewed: bool = False, reviewer: User = Depends(require_tutor_reviewer), db: Session = Depends(get_db)
):
    query = _scoped(
        db.query(TutorMessage, TutorConversation).join(
            TutorConversation, TutorMessage.conversation_id == TutorConversation.id
        ),
        reviewer,
    ).filter(TutorMessage.role == "user", TutorMessage.flag_level != safety.NONE)
    if not include_reviewed:
        query = query.filter(TutorMessage.flag_reviewed_at.is_(None))
    rows = query.order_by(TutorMessage.id.desc()).limit(200).all()
    students = _students_by_id(db, [c.user_id for _, c in rows])
    return {
        "success": True,
        "flags": [
            {
                "message_id": m.id,
                "conversation_id": c.id,
                "student": _student_out(students.get(c.user_id)),
                "level": m.flag_level,
                "categories": m.flag_categories or [],
                "content": m.content,
                "created_at": _iso(m.created_at),
                "reviewed_at": _iso(m.flag_reviewed_at),
            }
            for m, c in rows
        ],
    }


@router.post("/flags/{message_id}/review")
def review_flag(message_id: int, reviewer: User = Depends(require_tutor_reviewer), db: Session = Depends(get_db)):
    row = (
        db.query(TutorMessage, TutorConversation)
        .join(TutorConversation, TutorMessage.conversation_id == TutorConversation.id)
        .filter(TutorMessage.id == message_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Flag not found")
    message, conversation = row
    if not _can_read(reviewer, conversation):
        raise HTTPException(status_code=403, detail="This flag belongs to a pupil at another school")
    if message.flag_level == safety.NONE:
        raise HTTPException(status_code=400, detail="This message isn't flagged")
    message.flag_reviewed_at = datetime.now(timezone.utc)
    message.flag_reviewed_by_id = reviewer.id
    db.commit()
    return {"success": True}
