from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship

from core.database import Base


def _now():
    return datetime.now(timezone.utc)


class TutorConversation(Base):
    """One AI tutor conversation, opened from a lesson or a practice
    question. Kept so the pupil's own school staff (and platform admins) can
    read what was said - see modules/tutor/transcripts.py."""

    __tablename__ = "tutor_conversations"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    # The pupil's school when the conversation started. Access is decided by
    # this, so a pupil who later moves school doesn't take old conversations
    # to the new school's staff, or leave new ones readable by the old.
    school_id = Column(Integer, ForeignKey("schools.id"), nullable=True, index=True)
    subject_id = Column(String(64), nullable=True)
    lesson_id = Column(String(64), nullable=True)
    question_id = Column(String(128), nullable=True)
    # "learn" (hint first) or "assignment" (hints only, never the answer).
    mode = Column(String(16), nullable=False, default="learn")
    # Highest flag level of any pupil message: none, yellow or red.
    flag_level = Column(String(8), nullable=False, default="none")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now)

    messages = relationship(
        "TutorMessage", back_populates="conversation", cascade="all, delete-orphan", order_by="TutorMessage.id"
    )


class TutorMessage(Base):
    __tablename__ = "tutor_messages"
    __table_args__ = (Index("ix_tutor_messages_flag_level", "flag_level"),)

    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("tutor_conversations.id"), nullable=False, index=True)
    # "user" (the pupil) or "assistant" (the tutor, or the safe-help message).
    role = Column(String(16), nullable=False)
    # Exactly what the pupil typed / was shown. Names and contact details are
    # stripped only from what goes to the AI provider, not from the record
    # staff read.
    content = Column(Text, nullable=False)
    flag_level = Column(String(8), nullable=False, default="none")
    flag_categories = Column(JSON, nullable=False, default=list)
    # False for a red-flagged message (never sent) and for the safe-help reply.
    sent_to_provider = Column(Boolean, nullable=False, default=False)
    flag_reviewed_at = Column(DateTime, nullable=True)
    flag_reviewed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=_now)

    conversation = relationship("TutorConversation", back_populates="messages")
