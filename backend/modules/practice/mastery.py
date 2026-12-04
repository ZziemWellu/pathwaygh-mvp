"""
Bayesian Knowledge Tracing (BKT) for per-topic mastery, plus the adaptive
slot allocation that uses it to bias practice-quiz question selection
toward a student's weakest topics.

Fixed-parameter BKT: these are standard literature defaults, not fitted
from Learning Hotspot's own attempt data - there isn't enough attempt volume yet
to fit parameters honestly. This is an explicit, documented starting
point, not a calibrated model. Guess probability is computed per-question
from the actual option count rather than a fixed constant, since not
every question has the same number of options.
"""

import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from sqlalchemy.orm import Session

from core.drafts import APPROVED, DRAFT, REJECTED, serve_drafts
from models.skill_mastery import SkillMastery
from models.sub_skill_mastery import SubSkillMastery

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
QUESTIONS_FILE = PROJECT_ROOT / "data" / "practice" / "questions.json"
# Built by scripts/build_question_bank.py. A subject whose id is already in
# questions.json adds to it (topic by topic); a new id is a new subject.
BANK_FILES = (PROJECT_ROOT / "data" / "practice" / "bank_gh.json",)
_bank_cache: dict = {}
# Assembled banks, keyed by the files, the database content and who asks.
_assembled_cache: dict = {}

DEFAULT_PRIOR = 0.3
P_TRANSIT = 0.1
P_SLIP = 0.1

# Forgetting/decay: published research (JEDM's BKT-vs-DKT comparison; the
# 2026 concept-drift study on knowledge tracing) finds that extending BKT
# with a time-decay term closes most of the gap with full deep knowledge
# tracing, while staying more stable than deep models as the student
# population shifts - without needing any training pipeline. 21 days is a
# literature-plausible starting half-life (comparable to short-term-
# retention constants used in spaced-repetition systems), not fitted from
# Learning Hotspot's own data - same documented-default status as P_TRANSIT/
# P_SLIP above. Decay reverts toward DEFAULT_PRIOR (the "no information"
# baseline) rather than toward zero, since forgetting means "we're no
# longer confident," not "definitely doesn't know this."
FORGETTING_HALF_LIFE_DAYS = 21.0


def decay_mastery(probability: float, last_updated: Optional[datetime], now: Optional[datetime] = None) -> float:
    """Applies exponential decay toward DEFAULT_PRIOR based on elapsed time
    since last_updated. A pure function of stored state - callers store
    the un-decayed probability and last_updated timestamp as usual; this
    is applied at read time (and again as the starting point for the next
    Bayes update), never written back as a lazy background job."""
    if last_updated is None:
        return probability

    if last_updated.tzinfo is None:
        last_updated = last_updated.replace(tzinfo=timezone.utc)
    reference = now or datetime.now(timezone.utc)
    elapsed_days = max((reference - last_updated).total_seconds() / 86400, 0.0)

    retention = math.exp(-elapsed_days / FORGETTING_HALF_LIFE_DAYS * math.log(2))
    return DEFAULT_PRIOR + (probability - DEFAULT_PRIOR) * retention


def effective_mastery(mastery: SkillMastery, now: Optional[datetime] = None) -> float:
    """Decayed mastery for a stored SkillMastery row - what every read-only
    consumer (dashboard weak-topics, adaptive slot allocation, the
    student-facing mastery summary) should show instead of the raw stored
    value, so a topic not practiced in months doesn't still read as
    mastered."""
    return decay_mastery(mastery.mastery_probability, mastery.last_updated, now)


def serve_draft_questions() -> bool:
    """Questions no teacher has checked stay away from students unless this is
    deliberately switched on, because a wrong answer teaches something wrong.
    It never shows pupils a whole draft course or lesson: see core/drafts.py."""
    return serve_drafts()


def _merge_bank(data: dict, bank: dict) -> None:
    """Adds a bank file's subjects to `data`, every review status included.
    Drafts are filtered out later, in _assemble, after any decisions made in
    the app have been applied."""
    by_id = {s["id"]: s for s in data["subjects"]}
    for subject in bank.get("subjects", []):
        existing = by_id.get(subject["id"])
        if existing is None:
            data["subjects"].append(subject)
            continue
        if subject.get("levels"):
            existing["levels"] = subject["levels"]
        topics = {t["id"]: t for t in existing["topics"]}
        for topic in subject["topics"]:
            if topic["id"] in topics:
                topics[topic["id"]]["questions"].extend(topic["questions"])
            else:
                existing["topics"].append(topic)


def subject_is_for_level(subject: dict, level: Optional[str]) -> bool:
    """Banks with no "levels" of their own predate the primary/JHS/SHS split
    and cover JHS and SHS. No level (an older account, or an anonymous
    visitor) sees everything in their country."""
    return level is None or level in subject.get("levels", ("jhs", "shs"))


def question_is_for_class(question: dict, class_number: Optional[int]) -> bool:
    """Primary spans ages six to twelve, so a question can name the first class
    it suits. With no class known, nothing is held back."""
    return class_number is None or question.get("min_class", 1) <= class_number


def _file_bank() -> Optional[dict]:
    """Every question in the JSON files, whatever its review status. Parsed
    once, and again only if a file on disk changes."""
    if not QUESTIONS_FILE.exists():
        return None
    paths = [QUESTIONS_FILE, *(p for p in BANK_FILES if p.exists())]
    cache_key = tuple((str(p), p.stat().st_mtime) for p in paths)
    if _bank_cache.get("key") == cache_key:
        return _bank_cache["data"]
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not data.get("subjects"):
        return None
    for path in paths[1:]:
        with open(path, "r", encoding="utf-8") as f:
            _merge_bank(data, json.load(f))
    _bank_cache.clear()
    _bank_cache.update(key=cache_key, data=data)
    return data


def _db_version(db: Session) -> tuple:
    """Changes whenever a database question or an in-app review decision
    does, so the assembled bank is only rebuilt when something changed."""
    from sqlalchemy import func

    from models.content import ContentQuestion, ContentReview

    questions = db.query(func.count(ContentQuestion.id), func.max(ContentQuestion.updated_at)).one()
    reviews = (
        db.query(func.count(ContentReview.id), func.max(ContentReview.id), func.max(ContentReview.created_at))
        .filter(ContentReview.item_type == "question")
        .one()
    )
    return (tuple(questions), tuple(reviews))


def question_decisions(db: Session) -> Dict[str, str]:
    """The latest in-app approve/reject for each question, by question id."""
    from models.content import ContentReview

    rows = (
        db.query(ContentReview.item_id, ContentReview.action)
        .filter(ContentReview.item_type == "question", ContentReview.action.in_(("approved", "rejected")))
        .order_by(ContentReview.id)
        .all()
    )
    return {item_id: action for item_id, action in rows}


def db_question_out(row) -> dict:
    out = {
        "id": row.question_id,
        "question": row.question,
        "options": list(row.options),
        "correct": row.correct,
        "explanation": row.explanation,
        "difficulty": row.difficulty,
        "review_status": row.review_status,
        "sub_skill": row.sub_skill,
        "source": "database",
    }
    if row.syllabus_topic:
        out["syllabus"] = row.syllabus_topic
    if row.attribution:
        out["attribution"] = row.attribution
    return out


def _assemble(raw: dict, decisions: Dict[str, str], db_rows: list, keep) -> dict:
    extra: Dict[str, dict] = {}
    for row in db_rows:
        topic = extra.setdefault(row.subject_id, {}).setdefault(row.topic_id, {"name": row.topic_name, "questions": []})
        topic["questions"].append(db_question_out(row))

    def decided(q):
        decision = decisions.get(q["id"])
        if decision == "rejected":
            return {**q, "review_status": REJECTED}
        if decision == "approved" and q.get("review_status") == DRAFT:
            return {**q, "review_status": APPROVED}
        return q

    subjects = []
    for subject in raw["subjects"]:
        more = extra.get(subject["id"], {})
        topics = []
        for topic in subject["topics"]:
            added = more.get(topic["id"], {}).get("questions", [])
            questions = [q for q in (*map(decided, topic["questions"]), *added) if keep(q)]
            if questions:
                topics.append({**topic, "questions": questions})
        known = {t["id"] for t in subject["topics"]}
        for topic_id, topic in more.items():
            questions = [q for q in topic["questions"] if keep(q)]
            if topic_id not in known and questions:
                topics.append({"id": topic_id, "name": topic["name"], "questions": questions})
        if topics:
            subjects.append({**subject, "topics": topics})
    return {**raw, "subjects": subjects}


def _for_students(include_drafts: bool):
    def keep(q):
        status = q.get("review_status")
        return status != REJECTED and (include_drafts or status != DRAFT)

    return keep


def load_questions(db: Optional[Session] = None, include_drafts: Optional[bool] = None, review: bool = False) -> dict:
    """The practice question bank: the JSON files, plus (given a database
    session) questions imported or written in the app and the approve/reject
    decisions reviewers made there. Falls back to a tiny built-in sample if
    the data file is missing or unreadable.

    Students get live questions only, and drafts too when
    SERVE_DRAFT_QUESTIONS=1 (or, given include_drafts from
    core.drafts.drafts_served_to, always for a demo school's users). review=True returns everything, rejected
    questions included, for the content tools.

    Shared by the practice router (question selection), the dashboard (topic
    names for weak-topic reporting), the tutor and practice SMS."""
    if include_drafts is None:
        include_drafts = serve_draft_questions()
    try:
        raw = _file_bank()
        if raw is not None:
            version, decisions, db_rows = None, {}, []
            if db is not None:
                try:
                    from models.content import ContentQuestion

                    version = _db_version(db)
                except Exception as e:
                    # The content tables are missing or unreachable: the
                    # JSON bank alone is still a full practice bank.
                    logger.error(f"Error loading database questions: {e}")
                    db.rollback()
                    db = None
            cache_key = (_bank_cache["key"], version, include_drafts, review)
            cached = _assembled_cache.get(cache_key)
            if cached is not None:
                return cached
            if db is not None:
                decisions = question_decisions(db)
                db_rows = db.query(ContentQuestion).order_by(ContentQuestion.id).all()
            data = _assemble(raw, decisions, db_rows, (lambda q: True) if review else _for_students(include_drafts))
            if len(_assembled_cache) > 16:
                _assembled_cache.clear()
            _assembled_cache[cache_key] = data
            return data
    except Exception as e:
        logger.error(f"Error loading questions: {e}")

    return {
        "subjects": [
            {
                "id": "mathematics",
                "name": "Mathematics",
                "icon": "\U0001F4D0",
                "country": "GH",
                "topics": [
                    {
                        "id": "algebra",
                        "name": "Algebra",
                        "questions": [
                            {"id": "math_001", "question": "What is 2 + 2?", "options": ["3", "4", "5", "6"], "correct": "4", "difficulty": "easy"},
                            {"id": "math_002", "question": "What is 3 x 3?", "options": ["6", "8", "9", "12"], "correct": "9", "difficulty": "easy"},
                            {"id": "math_003", "question": "What is the square root of 16?", "options": ["2", "3", "4", "5"], "correct": "4", "difficulty": "medium"},
                        ],
                    },
                ],
            },
        ]
    }


def topic_names_by_id(db: Optional[Session] = None) -> Dict[str, str]:
    data = load_questions(db, review=True)
    names: Dict[str, str] = {}
    for subject in data.get("subjects", []):
        for topic in subject.get("topics", []):
            names[topic["id"]] = topic["name"]
    return names


def weak_topics_for_subject(db: Session, user_id: int, subject_id: str, threshold: float = 0.5) -> list:
    """This student's topics in `subject_id` with effective (decayed)
    mastery below `threshold`, weakest first. Feeds the AI tutor's
    prerequisite-check instruction (see modules/tutor/router.py) -
    atama+'s approach is to trace a struggling student back to the
    earliest unmastered prerequisite and remediate there first, rather
    than only re-serving harder/easier items on the current topic. This
    reuses the exact mastery data the practice-quiz adaptive engine
    already computes - no new model, no new ML."""
    rows = db.query(SkillMastery).filter(SkillMastery.user_id == user_id, SkillMastery.subject_id == subject_id).all()
    names = topic_names_by_id(db)
    weak = [(names.get(m.topic_id, m.topic_id), effective_mastery(m)) for m in rows]
    weak = [(name, mastery) for name, mastery in weak if mastery < threshold]
    weak.sort(key=lambda item: item[1])
    return weak


def _humanize_sub_skill(sub_skill: str) -> str:
    words = sub_skill.replace("_", " ")
    return words[:1].upper() + words[1:]


def weak_skills_for_subject(db: Session, user_id: int, subject_id: str, threshold: float = 0.5) -> list:
    """Sub-skill-level weak areas for this student in `subject_id` (weakest
    first, labeled "{topic name}: {sub-skill}") when tagged attempt data
    exists - falling back to whole-topic granularity via
    weak_topics_for_subject when it doesn't (a subject/country whose
    content predates sub_skill tagging, or a student who hasn't attempted
    anything since it was added). This is what the AI tutor's
    prerequisite-check instruction should call instead of
    weak_topics_for_subject directly, so it gets the more precise signal
    the moment it's actually available."""
    rows = (
        db.query(SubSkillMastery).filter(SubSkillMastery.user_id == user_id, SubSkillMastery.subject_id == subject_id).all()
    )
    if not rows:
        return weak_topics_for_subject(db, user_id, subject_id, threshold)

    names = topic_names_by_id(db)
    weak = [
        (f"{names.get(m.topic_id, m.topic_id)}: {_humanize_sub_skill(m.sub_skill)}", effective_mastery(m)) for m in rows
    ]
    weak = [(label, mastery) for label, mastery in weak if mastery < threshold]
    weak.sort(key=lambda item: item[1])
    return weak


def update_mastery(prior: float, is_correct: bool, num_options: int) -> float:
    """One Bayesian Knowledge Tracing step: a Bayes update on the observed
    answer (reflecting the knowledge state as it existed BEFORE this
    attempt), then the forward-looking learning transition. This ordering
    is the textbook-correct one (Corbett & Anderson, 1995) - applying the
    transition first would use an already-inflated prior to interpret
    evidence that couldn't yet reflect that learning."""
    p_guess = 1 / num_options if num_options > 0 else 0.25

    if is_correct:
        numerator = prior * (1 - P_SLIP)
        denominator = numerator + (1 - prior) * p_guess
    else:
        numerator = prior * P_SLIP
        denominator = numerator + (1 - prior) * (1 - p_guess)

    posterior = numerator / denominator if denominator > 0 else prior
    posterior = min(max(posterior, 0.0), 1.0)
    return posterior + (1 - posterior) * P_TRANSIT


def record_topic_attempt(
    db: Session,
    cache: Dict[tuple, SkillMastery],
    user_id: int,
    subject_id: str,
    topic_id: Optional[str],
    is_correct: bool,
    num_options: int,
) -> Optional[SkillMastery]:
    """Get-or-create the SkillMastery row for this student+topic and apply
    one BKT update. Does not commit - the caller commits once after
    processing every answered question in a quiz, alongside the QuizAttempt
    insert, so this stays one transaction.

    `cache` must be a dict the caller creates fresh per request (e.g. per
    quiz submission) and passes to every call in that request. A single
    quiz commonly has multiple questions from the same topic (many
    subjects only have one topic today), and a newly `db.add()`-ed row
    has no id yet until flush/commit - without this cache, a second call
    for the same topic within the same request wouldn't find the first
    call's not-yet-flushed row and would try to insert a duplicate,
    violating the (user_id, subject_id, topic_id) unique constraint."""
    if not topic_id:
        return None

    key = (user_id, subject_id, topic_id)
    mastery = cache.get(key)
    if mastery is None:
        mastery = (
            db.query(SkillMastery)
            .filter(SkillMastery.user_id == user_id, SkillMastery.subject_id == subject_id, SkillMastery.topic_id == topic_id)
            .first()
        )
        if not mastery:
            # attempts_count and mastery_probability are set explicitly
            # here rather than relying on the Column default= (which only
            # applies at flush/commit, not immediately on construction) -
            # we need to read and increment attempts_count right below
            # without a flush.
            mastery = SkillMastery(
                user_id=user_id, subject_id=subject_id, topic_id=topic_id, mastery_probability=DEFAULT_PRIOR, attempts_count=0
            )
            db.add(mastery)
        cache[key] = mastery

    decayed_prior = decay_mastery(mastery.mastery_probability, mastery.last_updated)
    mastery.mastery_probability = update_mastery(decayed_prior, is_correct, num_options)
    mastery.attempts_count += 1
    return mastery


def record_sub_skill_attempt(
    db: Session,
    cache: Dict[tuple, SubSkillMastery],
    user_id: int,
    subject_id: str,
    topic_id: Optional[str],
    sub_skill: Optional[str],
    is_correct: bool,
    num_options: int,
) -> Optional[SubSkillMastery]:
    """Same get-or-create-and-update-one-BKT-step as record_topic_attempt,
    but keyed on (user_id, subject_id, topic_id, sub_skill) instead of
    just (user_id, subject_id, topic_id). A no-op (returns None) when the
    attempted question has no sub_skill tag, which is the case for any
    content authored before sub-skill tagging existed - those attempts
    still update the topic-level SkillMastery row via record_topic_attempt
    as before, they just don't also get a sub-skill-level row.

    `cache` follows the same per-request-fresh-dict contract as
    record_topic_attempt's, for the same not-yet-flushed-row reason."""
    if not topic_id or not sub_skill:
        return None

    key = (user_id, subject_id, topic_id, sub_skill)
    mastery = cache.get(key)
    if mastery is None:
        mastery = (
            db.query(SubSkillMastery)
            .filter(
                SubSkillMastery.user_id == user_id,
                SubSkillMastery.subject_id == subject_id,
                SubSkillMastery.topic_id == topic_id,
                SubSkillMastery.sub_skill == sub_skill,
            )
            .first()
        )
        if not mastery:
            mastery = SubSkillMastery(
                user_id=user_id,
                subject_id=subject_id,
                topic_id=topic_id,
                sub_skill=sub_skill,
                mastery_probability=DEFAULT_PRIOR,
                attempts_count=0,
            )
            db.add(mastery)
        cache[key] = mastery

    decayed_prior = decay_mastery(mastery.mastery_probability, mastery.last_updated)
    mastery.mastery_probability = update_mastery(decayed_prior, is_correct, num_options)
    mastery.attempts_count += 1
    return mastery


def allocate_adaptive_slots(topic_question_counts: Dict[str, int], masteries: Dict[str, float], total: int) -> Dict[str, int]:
    """Largest-remainder (Hamilton) apportionment of `total` question slots
    across topics, weighted toward whichever topics the student has
    mastered least. `topic_question_counts` is {topic_id: available count};
    missing entries in `masteries` default to DEFAULT_PRIOR (no attempt
    history yet). Returns {topic_id: slot_count} summing to
    min(total, sum(available)) - capped per topic by what's actually
    available, with any freed slots redistributed to remaining topics.

    With identical mastery across topics (e.g. a student's first-ever quiz
    in a subject, where no history exists for any topic), weakness is
    identical and this degenerates to an even split - equivalent to plain
    random. A single-topic subject gets 100% of slots by the same general
    formula - no special-casing needed for either case.
    """
    topic_ids = [t for t, count in topic_question_counts.items() if count > 0]
    total = min(total, sum(topic_question_counts.values()))
    if not topic_ids or total <= 0:
        return {t: 0 for t in topic_question_counts}

    remaining_topics = list(topic_ids)
    remaining_total = total
    allocation: Dict[str, int] = {t: 0 for t in topic_question_counts}

    # Loop to redistribute any slots freed by availability caps - at the
    # current 1-2-topics-per-subject content scale this converges in at
    # most one extra pass, but the loop handles more topics correctly too.
    while remaining_topics and remaining_total > 0:
        weaknesses = {t: 1 - masteries.get(t, DEFAULT_PRIOR) for t in remaining_topics}
        weakness_sum = sum(weaknesses.values())
        if weakness_sum <= 0:
            weaknesses = {t: 1 for t in remaining_topics}
            weakness_sum = len(remaining_topics)

        exact_shares = {t: weaknesses[t] / weakness_sum * remaining_total for t in remaining_topics}
        floors = {t: int(exact_shares[t]) for t in remaining_topics}
        remainders = sorted(remaining_topics, key=lambda t: exact_shares[t] - floors[t], reverse=True)

        leftover = remaining_total - sum(floors.values())
        for t in remainders[:leftover]:
            floors[t] += 1

        capped_out = []
        for t in remaining_topics:
            available_here = topic_question_counts[t] - allocation[t]
            slots = min(floors[t], available_here)
            allocation[t] += slots
            if slots < floors[t] or available_here == slots:
                # This topic is now fully saturated (or was capped this
                # round) - remove it and redistribute next pass.
                if allocation[t] >= topic_question_counts[t]:
                    capped_out.append(t)

        remaining_total = total - sum(allocation.values())
        remaining_topics = [t for t in remaining_topics if t not in capped_out]

    return allocation
