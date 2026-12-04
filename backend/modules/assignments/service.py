"""Lesson gating: which lessons a pupil may open, and the assignment rules.

The rules (issue #102, decided 2 Dec 2026; units from issue #109):

- Lessons in a course are taken in order_index order. The first is open. Each
  later lesson opens when the one before it is passed.
- Lessons belong to units: the syllabus strand of their syllabus_topic (e.g.
  Number, Algebra, Handling Data). A school admin can open a unit for a whole
  class. Then the unit's first lesson is open for those pupils whatever comes
  before it, and inside the unit each lesson still needs the one before it
  passed. Nothing opens this way unless a teacher does it.
- Passed means scoring at least 70% on that lesson's assignment. Watching is
  not enough; starting the assignment needs the lesson marked watched or read
  first, unless the course allows "test out".
- A lesson with no assignment questions available doesn't block the next one.
  Approved questions are available; drafts too while SERVE_DRAFT_QUESTIONS=1.
  Question templates (issue #109) count the same way.
- A teacher can unlock a lesson for a stuck pupil. That makes it open, not
  passed.
- Lessons watched before this release stay open, and open the next lesson,
  as if passed (grandfathered by the migration that added assignments). They
  are not counted as passed (issue #109): every count shows them separately
  as "opened before assignments", until the pupil passes the assignment.
- Already-passed lessons always stay open, whatever happens before them.

Everything here is decided on the server. The client is told the outcome.
"""

import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from core.drafts import drafts_served_to, is_draft, is_live, serve_drafts
from models.assignment import AssignmentAttempt, AssignmentQuestion, AssignmentTemplate, LessonUnlock, UnitOpening
from models.course import Course, Lesson
from models.progress import LessonProgress
from models.user import User
from modules.assignments import templates as question_templates
from modules.content.syllabus import topic_index

PASS_MARK = 70
QUESTIONS_PER_ATTEMPT = 10
DIFFICULTY_MIX = (("easy", 3), ("medium", 5), ("hard", 2))
# A lesson's question bank is sized at 36: when a lesson has templates, its
# stored (multiple choice) questions take their share of an attempt against
# that, and templates make the rest.
BANK_SIZE = 36
STUCK_AFTER_FAILURES = 3
# From the 4th failed attempt, the next one waits 2 minutes unless the pupil
# goes back to the lesson first. There is no daily cap.
WAIT_FROM_FAILURE = 4
WAIT = timedelta(minutes=2)

LOCKED, OPEN, DUE, PASSED, UNLOCKED = "locked", "open", "assignment_due", "passed", "unlocked"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: Optional[datetime]) -> Optional[datetime]:
    """SQLite hands datetimes back naive; Postgres keeps what was stored.
    Every time here is UTC, so a naive one is UTC too."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def bypasses_gate(user: Optional[User]) -> bool:
    """Staff and content reviewers see every lesson: they have to check them."""
    return bool(user and (user.is_admin or user.is_school_admin or getattr(user, "is_contributor", False)))


def question_available(review_status: Optional[str], include_drafts: Optional[bool] = None) -> bool:
    """include_drafts: whether drafts are served to this viewer
    (core.drafts.drafts_served_to). None means what a real pupil gets."""
    if is_draft(review_status):
        return serve_drafts() if include_drafts is None else include_drafts
    return is_live(review_status)


def available_questions(db: Session, lesson_id: int, include_drafts: Optional[bool] = None) -> List[AssignmentQuestion]:
    rows = (
        db.query(AssignmentQuestion)
        .filter(AssignmentQuestion.lesson_id == lesson_id)
        .order_by(AssignmentQuestion.order_index, AssignmentQuestion.id)
        .all()
    )
    return [q for q in rows if question_available(q.review_status, include_drafts)]


def available_templates(db: Session, lesson_id: int, include_drafts: Optional[bool] = None) -> List[AssignmentTemplate]:
    """Templates pupils may get: reviewed like questions, and still in code."""
    rows = (
        db.query(AssignmentTemplate)
        .filter(AssignmentTemplate.lesson_id == lesson_id)
        .order_by(AssignmentTemplate.id)
        .all()
    )
    return [t for t in rows if t.template_id in question_templates.TEMPLATES and question_available(t.review_status, include_drafts)]


def available_counts(db: Session, lesson_ids: Iterable[int], include_drafts: Optional[bool] = None) -> Dict[int, int]:
    """Stored questions plus templates pupils may get, per lesson."""
    lesson_ids = list(lesson_ids)
    if not lesson_ids:
        return {}
    rows = (
        db.query(AssignmentQuestion.lesson_id, AssignmentQuestion.review_status, func.count(AssignmentQuestion.id))
        .filter(AssignmentQuestion.lesson_id.in_(lesson_ids))
        .group_by(AssignmentQuestion.lesson_id, AssignmentQuestion.review_status)
        .all()
    )
    counts: Dict[int, int] = defaultdict(int)
    for lesson_id, status, count in rows:
        if question_available(status, include_drafts):
            counts[lesson_id] += count
    for lesson_id, template_id, status in (
        db.query(AssignmentTemplate.lesson_id, AssignmentTemplate.template_id, AssignmentTemplate.review_status)
        .filter(AssignmentTemplate.lesson_id.in_(lesson_ids))
        .all()
    ):
        if template_id in question_templates.TEMPLATES and question_available(status, include_drafts):
            counts[lesson_id] += 1
    return counts


# ---------------------------------------------------------------------------
# Lesson states
# ---------------------------------------------------------------------------


@dataclass
class LessonState:
    status: str
    open: bool
    passed: bool
    watched: bool
    has_assignment: bool
    question_count: int
    best_score: Optional[int]
    attempts: int
    failed_attempts: int
    grandfathered: bool
    unlock: Optional[dict]
    # Passed by an assignment attempt (not just grandfathered).
    assessed: bool = False
    # The lesson that has to be passed to open this one, when it's locked.
    blocked_by: Optional[Lesson] = None
    stuck: bool = False
    unit: Optional[dict] = None
    # Set when this lesson is open because its unit was opened for the class.
    unit_opening: Optional[dict] = None
    extra: dict = field(default_factory=dict)

    @property
    def opened_before_assignments(self) -> bool:
        """Open only because it was done before assignments started: the
        access stays, but it isn't counted as passed."""
        return self.grandfathered and not self.assessed

    @property
    def counts_as_passed(self) -> bool:
        return self.passed and not self.opened_before_assignments

    def out(self) -> dict:
        return {
            "status": self.status,
            "open": self.open,
            "passed": self.passed,
            "counts_as_passed": self.counts_as_passed,
            "opened_before_assignments": self.opened_before_assignments,
            "has_assignment": self.has_assignment,
            "no_assignment": not self.has_assignment,
            "best_score": self.best_score,
            "attempts": self.attempts,
            "failed_attempts": self.failed_attempts,
            "stuck": self.stuck,
            "grandfathered": self.grandfathered,
            "unlock": self.unlock,
            "unit": self.unit,
            "unit_opening": self.unit_opening,
            "blocked_by": (
                {"id": self.blocked_by.slug, "title": self.blocked_by.title} if self.blocked_by is not None else None
            ),
        }


@dataclass
class PupilData:
    """What one pupil has done in the lessons being looked at."""

    attempts: Dict[int, list] = field(default_factory=lambda: defaultdict(list))
    unlocks: Dict[int, list] = field(default_factory=lambda: defaultdict(list))
    progress: Dict[int, LessonProgress] = field(default_factory=dict)
    # {(course id, unit id): opening} for units opened for the pupil's class.
    open_units: Dict[tuple, dict] = field(default_factory=dict)


def lesson_unit(lesson: Lesson) -> Optional[dict]:
    """The unit a lesson is in: the syllabus strand of its topic."""
    entry = topic_index().get(lesson.syllabus_topic) if lesson.syllabus_topic else None
    if entry is None:
        return None
    return {"id": entry["strand"]["id"], "name": entry["strand"]["name"]}


def course_units(lessons: List[Lesson]) -> List[dict]:
    """A course's units, in the order their first lesson comes."""
    units: Dict[str, dict] = {}
    for lesson in lessons:
        unit = lesson_unit(lesson)
        if unit and unit["id"] not in units:
            units[unit["id"]] = unit
    return list(units.values())


def opening_out(opening: UnitOpening, by_name: Optional[str], unit_name: Optional[str] = None, course: Optional[Course] = None) -> dict:
    out = {
        "id": opening.id,
        "grade": opening.grade,
        "unit": {"id": opening.unit_id, "name": unit_name or unit_name_for(opening.unit_id)},
        "by": by_name,
        "at": as_utc(opening.created_at).isoformat() if opening.created_at else None,
    }
    if course is not None:
        out["course"] = {"id": course.slug, "title": course.title}
    return out


def unit_name_for(unit_id: str) -> str:
    for entry in topic_index().values():
        if entry["strand"]["id"] == unit_id:
            return entry["strand"]["name"]
    return unit_id


def load_open_units(db: Session, users: List[User]) -> Dict[int, Dict[tuple, dict]]:
    """{user id: {(course id, unit id): opening}} for units opened for each
    pupil's class at their school."""
    out: Dict[int, Dict[tuple, dict]] = {u.id: {} for u in users}
    classes = {(u.school_id, u.grade) for u in users if u.school_id and u.grade}
    if not classes:
        return out
    rows = (
        db.query(UnitOpening, User.full_name)
        .outerjoin(User, User.id == UnitOpening.opened_by_id)
        .filter(UnitOpening.school_id.in_({school for school, _ in classes}), UnitOpening.closed_at.is_(None))
        .order_by(UnitOpening.id)
        .all()
    )
    by_class: Dict[tuple, Dict[tuple, dict]] = defaultdict(dict)
    for opening, by_name in rows:
        by_class[(opening.school_id, opening.grade)][(opening.course_id, opening.unit_id)] = opening_out(opening, by_name)
    for u in users:
        out[u.id] = dict(by_class.get((u.school_id, u.grade), {}))
    return out


def load_pupil_data(db: Session, user_ids: List[int], lesson_ids: List[int]) -> Dict[int, PupilData]:
    data = {uid: PupilData() for uid in user_ids}
    if not user_ids or not lesson_ids:
        return data
    users = db.query(User).filter(User.id.in_(user_ids)).all()
    for uid, units in load_open_units(db, users).items():
        data[uid].open_units = units
    for attempt in (
        db.query(AssignmentAttempt)
        .filter(AssignmentAttempt.user_id.in_(user_ids), AssignmentAttempt.lesson_id.in_(lesson_ids))
        .order_by(AssignmentAttempt.id)
        .all()
    ):
        data[attempt.user_id].attempts[attempt.lesson_id].append(attempt)
    unlock_rows = (
        db.query(LessonUnlock, User.full_name)
        .outerjoin(User, User.id == LessonUnlock.unlocked_by_id)
        .filter(LessonUnlock.user_id.in_(user_ids), LessonUnlock.lesson_id.in_(lesson_ids))
        .order_by(LessonUnlock.id)
        .all()
    )
    for unlock, by_name in unlock_rows:
        data[unlock.user_id].unlocks[unlock.lesson_id].append(unlock_out(unlock, by_name))
    for progress in (
        db.query(LessonProgress)
        .filter(LessonProgress.user_id.in_(user_ids), LessonProgress.lesson_id.in_(lesson_ids))
        .all()
    ):
        data[progress.user_id].progress[progress.lesson_id] = progress
    return data


def unlock_out(unlock: LessonUnlock, by_name: Optional[str], lesson: Optional[Lesson] = None) -> dict:
    out = {
        "id": unlock.id,
        "by": by_name,
        "reason": unlock.reason,
        "at": as_utc(unlock.created_at).isoformat() if unlock.created_at else None,
    }
    if lesson is not None:
        out["lesson"] = {"id": lesson.slug, "title": lesson.title}
    return out


def compute_states(lessons: List[Lesson], counts: Dict[int, int], pupil: PupilData, bypass: bool = False) -> Dict[int, LessonState]:
    """lessons must be the course's visible lessons, in order."""
    states: Dict[int, LessonState] = {}
    previous_clears = True
    previous: Optional[Lesson] = None
    previous_unit_id = None
    for lesson in lessons:
        submitted = [a for a in pupil.attempts.get(lesson.id, []) if a.submitted_at is not None]
        failed = sum(1 for a in submitted if not a.passed)
        best = max((a.score for a in submitted if a.score is not None), default=None)
        progress = pupil.progress.get(lesson.id)
        watched = bool(progress and progress.watched)
        grandfathered = bool(progress and progress.grandfathered_pass)
        assessed = any(a.passed for a in submitted)
        passed = grandfathered or assessed
        unlocks = pupil.unlocks.get(lesson.id) or []
        count = counts.get(lesson.id, 0)
        has_assignment = count > 0
        unit = lesson_unit(lesson)
        unit_id = unit["id"] if unit else None

        # The first lesson of a unit opened for the pupil's class starts a
        # fresh chain: it doesn't wait for anything before it.
        opening = None
        if unit_id and unit_id != previous_unit_id:
            opening = pupil.open_units.get((lesson.course_id, unit_id))
        chain_clears = previous_clears or opening is not None

        is_open = bypass or chain_clears or bool(unlocks) or passed
        if passed:
            status = PASSED
        elif not is_open:
            status = LOCKED
        elif unlocks and not chain_clears:
            status = UNLOCKED
        elif has_assignment and watched:
            status = DUE
        else:
            status = OPEN

        states[lesson.id] = LessonState(
            status=status,
            open=is_open,
            passed=passed,
            watched=watched,
            has_assignment=has_assignment,
            question_count=count,
            best_score=best,
            attempts=len(submitted),
            failed_attempts=failed,
            grandfathered=grandfathered,
            unlock=unlocks[-1] if unlocks else None,
            assessed=assessed,
            blocked_by=previous if status == LOCKED else None,
            stuck=not passed and failed >= STUCK_AFTER_FAILURES,
            unit=unit,
            unit_opening=opening if opening is not None and not previous_clears else None,
        )
        # A lesson with no assignment can't block - but only once it's open
        # itself, so it can't be used to skip past a locked one.
        previous_clears = passed or (is_open and not has_assignment)
        previous = lesson
        previous_unit_id = unit_id
    # A locked lesson names the lesson that actually has to be passed: the
    # nearest lesson before it that is open but not passed.
    last_blocker = None
    for lesson in lessons:
        state = states[lesson.id]
        if state.status == LOCKED:
            state.blocked_by = last_blocker or state.blocked_by
        elif not state.passed and state.has_assignment:
            last_blocker = lesson
        elif state.passed:
            last_blocker = None
    return states


def pass_counts(lessons: List[Lesson], states: Dict[int, LessonState]) -> dict:
    """What "4 of 9 passed · 1 opened before assignments" counts."""
    return {
        "lessons_passed": sum(1 for lesson in lessons if states[lesson.id].counts_as_passed),
        "lessons_opened_before_assignments": sum(1 for lesson in lessons if states[lesson.id].opened_before_assignments),
    }


def course_states(db: Session, user: Optional[User], course: Course, lessons: List[Lesson]) -> Dict[int, LessonState]:
    counts = available_counts(db, [lesson.id for lesson in lessons], drafts_served_to(user))
    if user is None:
        return compute_states(lessons, counts, PupilData())
    pupil = load_pupil_data(db, [user.id], [lesson.id for lesson in lessons])[user.id]
    return compute_states(lessons, counts, pupil, bypass=bypasses_gate(user))


def lesson_state(db: Session, user: Optional[User], lesson: Lesson, lessons: List[Lesson]) -> LessonState:
    """lessons: the course's visible lessons for this viewer, in order."""
    if lesson not in lessons:
        lessons = sorted([*lessons, lesson], key=lambda item: item.order_index)
    return course_states(db, user, lesson.course, lessons)[lesson.id]


def locked_message(state: LessonState) -> str:
    if state.blocked_by is not None:
        return f"Pass the assignment for {state.blocked_by.title} to open this."
    return "Pass the assignment for the lesson before to open this."


# ---------------------------------------------------------------------------
# Attempts
# ---------------------------------------------------------------------------


def _shuffled(items, rng) -> list:
    items = list(items)
    rng.shuffle(items)
    return items


def _pick_from_pool(pool, count: int, need: Dict[str, int], seen: set, rng) -> list:
    """count questions, filling the difficulty mix in `need` where it can.
    Questions this pupil hasn't seen come first; one they have seen is only
    repeated once every unseen one is used."""
    fresh = _shuffled((q for q in pool if q.question_id not in seen), rng)
    repeats = _shuffled((q for q in pool if q.question_id in seen), rng)
    chosen: list = []
    for group in (fresh, repeats):
        for wanted_level in (True, False):
            for q in group:
                if len(chosen) >= count:
                    return chosen
                if q in chosen or (wanted_level and need.get(q.difficulty, 0) <= 0):
                    continue
                chosen.append(q)
                if need.get(q.difficulty, 0) > 0:
                    need[q.difficulty] -= 1
    return chosen


def draw_questions(pool: List[AssignmentQuestion], seen_ids: Iterable[str], rng: Optional[random.Random] = None) -> List[AssignmentQuestion]:
    """10 stored questions with about 3 easy, 5 medium and 2 hard, avoiding
    every question the pupil has already seen on this lesson until all the
    unseen ones are used up."""
    rng = rng or random.SystemRandom()
    chosen = _pick_from_pool(pool, min(QUESTIONS_PER_ATTEMPT, len(pool)), dict(DIFFICULTY_MIX), set(seen_ids), rng)
    rng.shuffle(chosen)
    return chosen


def pool_share(pool_count: int, template_count: int) -> int:
    """How many of an attempt's questions come from the stored pool."""
    if not template_count:
        return min(QUESTIONS_PER_ATTEMPT, pool_count)
    share = round(QUESTIONS_PER_ATTEMPT * pool_count / max(BANK_SIZE, pool_count + template_count))
    # At least one question from a template, so the numbers always change.
    return min(share, pool_count, QUESTIONS_PER_ATTEMPT - 1)


def attempt_size(pool_count: int, template_count: int) -> int:
    return QUESTIONS_PER_ATTEMPT if template_count else min(QUESTIONS_PER_ATTEMPT, pool_count)


def draw_items(
    pool: List[AssignmentQuestion],
    template_rows: List[AssignmentTemplate],
    seen_ids: Iterable[str],
    seen_texts: Iterable[str],
    seed: int,
    rng: Optional[random.Random] = None,
) -> list:
    """An attempt's questions: stored (multiple choice) ones drawn from the
    pool, and typed-number ones made fresh from templates with this attempt's
    seed. Returns question-like objects whose question_id is the item id."""
    rng = rng or random.SystemRandom()
    if not template_rows:
        return draw_questions(pool, seen_ids, rng)
    need = dict(DIFFICULTY_MIX)
    chosen = _pick_from_pool(pool, pool_share(len(pool), len(template_rows)), need, set(seen_ids), rng)

    uses: Dict[str, int] = defaultdict(int)
    order = _shuffled(template_rows, rng)
    picks = []
    while len(chosen) + len(picks) < QUESTIONS_PER_ATTEMPT:
        level = next((name for name, _ in DIFFICULTY_MIX if need.get(name, 0) > 0), None)
        candidates = [t for t in order if t.difficulty == level] or order
        template = min(candidates, key=lambda t: uses[t.template_id])
        uses[template.template_id] += 1
        if need.get(template.difficulty, 0) > 0:
            need[template.difficulty] -= 1
        picks.append(template)

    # Make each instance. A question the pupil has already seen, or one
    # already in this attempt, is skipped for the next instance.
    texts = set(seen_texts)
    next_n: Dict[str, int] = defaultdict(int)
    for template in picks:
        made = None
        for _ in range(25):
            n = next_n[template.template_id]
            next_n[template.template_id] += 1
            made = question_templates.instance(seed, question_templates.item_id(template.template_id, n))
            if made is not None and made.question not in texts:
                break
        if made is None:
            continue
        made.review_status = template.review_status
        texts.add(made.question)
        chosen.append(made)
    rng.shuffle(chosen)
    return chosen


def attempt_items(db: Session, attempt: AssignmentAttempt) -> dict:
    """{item id: question} for an attempt: stored questions from the table,
    template questions rebuilt from the attempt's seed."""
    ids = list(attempt.question_ids or [])
    stored = [i for i in ids if question_templates.parse_item_id(i) is None]
    out = {}
    if stored:
        out.update({q.question_id: q for q in db.query(AssignmentQuestion).filter(AssignmentQuestion.question_id.in_(stored)).all()})
    made = [i for i in ids if i not in out and question_templates.parse_item_id(i) is not None]
    if made:
        template_ids = {question_templates.parse_item_id(i)[0] for i in made}
        statuses = dict(
            db.query(AssignmentTemplate.template_id, AssignmentTemplate.review_status)
            .filter(AssignmentTemplate.template_id.in_(template_ids))
            .all()
        )
        for item in made:
            q = question_templates.instance(attempt.seed, item)
            if q is not None:
                q.review_status = statuses.get(q.template_id)
                out[item] = q
    return out


def option_order(question: AssignmentQuestion, rng: Optional[random.Random] = None) -> List[int]:
    rng = rng or random.SystemRandom()
    order = list(range(len(question.options or [])))
    rng.shuffle(order)
    return order


def served_question_out(question: AssignmentQuestion, order: Optional[List[int]]) -> dict:
    """A question as the pupil sees it during an attempt: never the answer,
    the correct option or the worked solution."""
    out = {
        "id": question.question_id,
        "type": question.type,
        "question": question.question,
        "unit": question.unit,
        "is_draft": is_draft(question.review_status),
    }
    if question.type == "mcq":
        out["options"] = [question.options[i] for i in (order or range(len(question.options)))]
    return out


def format_number(value: float, unit: Optional[str] = None) -> str:
    text = str(int(value)) if float(value).is_integer() else f"{value:.4f}".rstrip("0").rstrip(".")
    text = text.replace("-", "−")
    if not unit:
        return text
    return f"{text}{unit}" if unit in ("°", "%") else f"{text} {unit}"


def wait_state(db: Session, user: User, lesson: Lesson, submitted: List[AssignmentAttempt]) -> Optional[dict]:
    """From the 4th failed attempt, the next waits 2 minutes, or until the
    pupil goes back to the lesson."""
    failed = [a for a in submitted if not a.passed]
    if len(failed) < WAIT_FROM_FAILURE or not submitted or submitted[-1].passed:
        return None
    last = as_utc(submitted[-1].submitted_at)
    progress = (
        db.query(LessonProgress).filter(LessonProgress.user_id == user.id, LessonProgress.lesson_id == lesson.id).first()
    )
    opened = as_utc(progress.last_opened_at) if progress else None
    if opened and opened > last:
        return None
    until = last + WAIT
    if utcnow() >= until:
        return None
    return {"wait_until": until.isoformat(), "seconds": max(1, int((until - utcnow()).total_seconds()))}
