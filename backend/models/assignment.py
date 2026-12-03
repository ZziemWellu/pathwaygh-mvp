"""Lesson assignments: the question pools, each pupil's attempts, and staff
unlocks. See modules/assignments for the rules.

Why a new assignment_questions table rather than more columns on exercises:
exercises are the old optional per-lesson multiple-choice checks, keyed by an
integer id with only a correct_index. Assignment questions need a stable text
id (the pool files' ids, so a re-import can match them), a numeric type with
a tolerance and unit, a difficulty for the 3/5/2 mix, and a review status a
teacher can change. Bolting those onto exercises would leave most columns
meaningless for one kind or the other, and would put unreviewed drafts next to
questions pupils already see. Exercises are left exactly as they are.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, false
from sqlalchemy.orm import relationship

from core.database import Base


def _now():
    return datetime.now(timezone.utc)


class AssignmentQuestion(Base):
    __tablename__ = "assignment_questions"

    id = Column(Integer, primary_key=True)
    # The pool file's id, e.g. "jhs-math-mean-007". Imports match on it.
    question_id = Column(String(80), nullable=False, unique=True, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(10), nullable=False)  # mcq, numeric
    question = Column(Text, nullable=False)
    options = Column(JSON, nullable=True)  # mcq: four strings
    correct_index = Column(Integer, nullable=True)  # mcq: index into options
    answer = Column(Float, nullable=True)  # numeric
    tolerance = Column(Float, nullable=False, default=0.0, server_default="0")
    unit = Column(String(40), nullable=True)
    explanation = Column(Text, nullable=False)  # the worked solution
    difficulty = Column(String(10), nullable=False, default="medium")
    order_index = Column(Integer, nullable=False, default=0)
    # core/drafts.py values: pending_review, approved or rejected. Rejected is
    # how a question is removed, so past attempts that served it still make sense.
    review_status = Column(String(20), nullable=False, default="pending_review", server_default="pending_review")
    source = Column(String(255), nullable=True)  # the pool file it came from
    # Set once a person edits or reviews the question. The importer never
    # changes a question either is set on.
    edited_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    lesson = relationship("Lesson")


class AssignmentTemplate(Base):
    """A question template written in code (modules/assignments/templates),
    which makes a new typed-number question for every attempt. The code holds
    the maths; this row holds its review status. The importer adds a row for
    each template whose lesson exists, and retires rows whose template has
    left the code. A reviewer approves a template after seeing three sample
    instances, instead of approving each question."""

    __tablename__ = "assignment_templates"

    id = Column(Integer, primary_key=True)
    template_id = Column(String(120), nullable=False, unique=True, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    difficulty = Column(String(10), nullable=False, default="medium")
    # core/drafts.py values, as for questions.
    review_status = Column(String(20), nullable=False, default="pending_review", server_default="pending_review")
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    lesson = relationship("Lesson")


class AssignmentAttempt(Base):
    """One go at a lesson's assignment. The questions served, and the order
    their options were shown in, are fixed when the attempt starts; the
    server marks it from those, never from anything the client claims."""

    __tablename__ = "assignment_attempts"
    __table_args__ = (Index("ix_assignment_attempts_user_lesson", "user_id", "lesson_id"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    # Item ids, in the order served: a pool question's question_id, or
    # "t:<template id>:<n>" for a question made from a template.
    question_ids = Column(JSON, nullable=False)
    # {question_id: [original option index, ...]} in the order shown.
    option_orders = Column(JSON, nullable=False, default=dict)
    answers = Column(JSON, nullable=True)  # {question_id: what the pupil gave}
    results = Column(JSON, nullable=True)  # {question_id: true/false}
    correct_count = Column(Integer, nullable=True)
    total_questions = Column(Integer, nullable=False)
    score = Column(Integer, nullable=True)  # percentage 0-100
    passed = Column(Boolean, nullable=True)
    # Taken before watching the lesson, on a course with test out on.
    test_out = Column(Boolean, nullable=False, default=False, server_default=false())
    # Template questions are rebuilt from this, for marking and for the
    # results, so their answers are never stored or sent before hand-in.
    # Null for attempts from before templates (all pool questions).
    seed = Column(BigInteger, nullable=True)
    started_at = Column(DateTime, nullable=False, default=_now)
    submitted_at = Column(DateTime, nullable=True)
    # When the pupil opened the worked solutions. A retry waits for it.
    solutions_seen_at = Column(DateTime, nullable=True)


class LessonUnlock(Base):
    """A teacher opened a lesson for a pupil who was stuck. The lesson counts
    as open, not passed."""

    __tablename__ = "lesson_unlocks"
    __table_args__ = (Index("ix_lesson_unlocks_user_lesson", "user_id", "lesson_id"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    unlocked_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=_now)


class UnitOpening(Base):
    """A school admin opened a unit of a course for a whole class (issue
    #109), e.g. "JHS 2 is on Statistics". The unit's first lesson opens for
    every pupil in that class at that school, whatever comes before it in the
    course; inside the unit each lesson still needs the one before it passed.
    A unit is a strand of the syllabus map (data/syllabus/gh.json), read from
    each lesson's syllabus_topic. Who opened it, when and for which class are
    kept, as for single-pupil unlocks."""

    __tablename__ = "unit_openings"
    __table_args__ = (Index("ix_unit_openings_school_grade", "school_id", "grade"),)

    id = Column(Integer, primary_key=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    grade = Column(String(50), nullable=False)  # the class, as on users.grade
    course_id = Column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    unit_id = Column(String(120), nullable=False)  # a strand id, e.g. "jhs3.maths.data"
    opened_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=_now)
    # Closing keeps the row, so the record of who opened it stays.
    closed_at = Column(DateTime, nullable=True)
    closed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
