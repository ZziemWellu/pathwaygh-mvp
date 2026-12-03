from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, UniqueConstraint, false
from sqlalchemy.orm import relationship

from core.database import Base


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_progress_user_lesson"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=False, index=True)
    watched = Column(Boolean, nullable=False, default=False)
    watched_at = Column(DateTime, nullable=True)
    # Watched before assignments gated lessons (migration b0c1d2e3f4a5), so
    # it counts as passed: pupils keep the work they had already done.
    grandfathered_pass = Column(Boolean, nullable=False, default=False, server_default=false())
    # Last time the pupil opened the lesson page. From the 4th failed
    # assignment, going back to the lesson lets them retry without waiting.
    last_opened_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="lesson_progress")
    lesson = relationship("Lesson", back_populates="progress_entries")
