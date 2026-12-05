from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, String, Text, false
from sqlalchemy.orm import relationship

from core.database import Base


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True)
    slug = Column(String(255), unique=True, nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    level = Column(String(50), nullable=False)  # jhs, shs, skills, tvet
    country = Column(String(2), nullable=False, default="GH")
    # See core/drafts.py. Courses made before drafts existed are "published".
    review_status = Column(String(20), nullable=False, default="published", server_default="published")
    # Lets a pupil take a lesson's assignment before watching it; passing
    # counts as passing the lesson (modules/assignments). Set by an admin.
    test_out_enabled = Column(Boolean, nullable=False, default=False, server_default=false())

    lessons = relationship(
        "Lesson", back_populates="course", cascade="all, delete-orphan", order_by="Lesson.order_index"
    )
    enrollments = relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    slug = Column(String(255), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    lesson_type = Column(String(20), nullable=False, default="video")  # video, text, quiz
    order_index = Column(Integer, nullable=False, default=0)
    is_free_preview = Column(Boolean, nullable=False, default=False)
    duration_minutes = Column(Integer, nullable=True)

    # Video-specific fields (null for non-video lessons)
    video_url = Column(String(500), nullable=True)
    video_provider = Column(String(20), nullable=True)  # youtube, vimeo
    duration_seconds = Column(Integer, nullable=True)

    # Text-lesson body (markdown), null for video-only lessons
    content = Column(Text, nullable=True)

    # See core/drafts.py. Lessons made before drafts existed are "published".
    review_status = Column(String(20), nullable=False, default="published", server_default="published")
    # A topic id from a syllabus map (data/syllabus/*.json), for the coverage report.
    syllabus_topic = Column(String(120), nullable=True, index=True)
    # Where reused material came from (CC BY, CC BY-SA, CC0 or public domain
    # only), shown under the lesson. Null for original writing.
    attribution = Column(Text, nullable=True)

    course = relationship("Course", back_populates="lessons")
    progress_entries = relationship("LessonProgress", back_populates="lesson", cascade="all, delete-orphan")
    exercises = relationship(
        "Exercise", back_populates="lesson", cascade="all, delete-orphan", order_by="Exercise.order_index"
    )


class Exercise(Base):
    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    options = Column(JSON, nullable=False)  # list of strings
    correct_index = Column(Integer, nullable=False)  # index into options
    explanation = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)

    lesson = relationship("Lesson", back_populates="exercises")
