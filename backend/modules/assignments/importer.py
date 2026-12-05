"""Loads the assignment pools in data/assignments/ into assignment_questions.

Idempotent, and safe to run on every deploy (scripts/import_assignments.py):

- Questions are matched by their `id`.
- A new question is added with the file's review_status (drafts as
  "pending_review").
- An existing question is brought up to date with the file, unless a person
  has edited or reviewed it in the app since: a teacher's work is never
  overwritten.
- A question that has disappeared from its file, and that nobody has touched
  in the app, is set to "rejected" so pupils stop getting it.
- A pool whose lesson isn't in the database yet is skipped and reported; the
  next run picks it up once the lesson exists.

It also keeps assignment_templates in step with the question templates in
code (modules/assignments/templates): a new template is added as a draft for
review, and a template that has left the code is retired. A template's review
status is only ever changed by a reviewer.

Finally it tags the live JHS Core Mathematics lessons, and the Nigeria JSS
draft lessons, with a syllabus topic (LESSON_TOPICS), so their units can be
opened for a class. Only a lesson
with no topic yet is tagged: one set in the lesson editor is kept.
"""

import json
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from core.drafts import DRAFT, REJECTED
from models.assignment import AssignmentQuestion, AssignmentTemplate
from models.course import Lesson
from modules.assignments import templates

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "assignments"

# Syllabus topics for lessons that went live untagged: an exact slug, or a
# slug prefix ending in "*". The topic's strand is the lesson's unit.
LESSON_TOPICS = (
    ("jhs_math_numbers_numerals", "jhs3.maths.number.number-numeration"),
    ("jhs_math_algebra_add_subtract", "jhs3.maths.algebra.expressions"),
    ("jhs_math_stats_*", "jhs3.maths.data.averages"),
    # Nigeria JSS drafts (issue #116). Their migration sets these topics
    # already; listed here too so a lesson whose topic was cleared, or one
    # loaded without it, gets its unit back.
    ("ng-jss-maths-whole-numbers", "ng.jss1.maths.number.whole-numbers"),
    ("ng-jss-maths-fractions", "ng.jss1.maths.number.fractions"),
    ("ng-jss-maths-profit-interest", "ng.jss2.maths.basic-operations.transactions"),
    ("ng-jss-maths-approximation", "ng.jss2.maths.basic-operations.approximation"),
    ("ng-jss-maths-simplifying-expressions", "ng.jss1.maths.algebra.simplifying-expressions"),
    ("ng-jss-maths-simple-equations", "ng.jss1.maths.algebra.simple-equations"),
    ("ng-jss-maths-perimeter-area", "ng.jss1.maths.mensuration-geometry.plane-shapes"),
    ("ng-jss-maths-angles", "ng.jss1.maths.mensuration-geometry.angles"),
    ("ng-jss-maths-averages", "ng.jss3.maths.statistics.central-tendency"),
    ("ng-jss-maths-pie-charts", "ng.jss3.maths.statistics.data-presentation"),
    ("ng-jss-english-parts-of-speech", "ng.jss1.english.grammar.parts-of-speech"),
    ("ng-jss-english-tenses-concord", "ng.jss1.english.grammar.adverbials-tenses"),
    ("ng-jss-english-vocabulary", "ng.jss2.english.reading.word-meanings"),
    ("ng-jss-english-comprehension", "ng.jss2.english.reading.critical-reading"),
    ("ng-jss-english-letter-writing", "ng.jss1.english.writing.letter-writing"),
    ("ng-jss-english-figures-of-speech", "ng.jss1.english.literature.figures-of-speech"),
    ("ng-jss-science-living-non-living", "ng.jss1.science.environment.living-non-living"),
    ("ng-jss-science-pollution", "ng.jss1.science.environment.pollution"),
    ("ng-jss-science-drug-abuse", "ng.jss1.science.environment.family-health"),
    ("ng-jss-science-energy", "ng.jss1.science.energy.energy"),
    ("ng-jss-science-renewable-energy", "ng.jss1.science.energy.renewable-energy"),
    ("ng-jss-science-gravitation", "ng.jss1.science.development.gravitation-space"),
)

FIELDS = ("type", "question", "options", "correct_index", "answer", "tolerance", "unit", "explanation", "difficulty")


def _values(q: dict, default_status: str) -> dict:
    is_mcq = q["type"] == "mcq"
    return {
        "type": q["type"],
        "question": q["question"],
        "options": list(q["options"]) if is_mcq else None,
        "correct_index": int(q["correct_index"]) if is_mcq else None,
        "answer": None if is_mcq else float(q["answer"]),
        "tolerance": 0.0 if is_mcq else float(q.get("tolerance") or 0),
        "unit": q.get("unit") or None,
        "explanation": q["explanation"],
        "difficulty": q.get("difficulty") or "medium",
        "review_status": q.get("review_status") or default_status,
    }


def _touched(row: AssignmentQuestion) -> bool:
    return row.edited_by_id is not None or row.reviewed_by_id is not None or row.reviewed_at is not None


def import_pool(db: Session, path: Path, summary: dict, data_dir: Path = DATA_DIR) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    source = path.relative_to(data_dir).as_posix()
    lesson = db.query(Lesson).filter(Lesson.slug == doc["lesson_slug"]).first()
    if lesson is None:
        summary["missing_lessons"].append(doc["lesson_slug"])
        return

    default_status = doc.get("review_status") or DRAFT
    in_file = set()
    for index, q in enumerate(doc["questions"]):
        in_file.add(q["id"])
        values = _values(q, default_status)
        row = db.query(AssignmentQuestion).filter(AssignmentQuestion.question_id == q["id"]).first()
        if row is None:
            db.add(AssignmentQuestion(question_id=q["id"], lesson_id=lesson.id, order_index=index, source=source, **values))
            summary["added"] += 1
            continue
        if _touched(row):
            summary["kept_reviewed"] += 1
            continue
        changed = False
        for name, value in {**values, "lesson_id": lesson.id, "order_index": index, "source": source}.items():
            if getattr(row, name) != value:
                setattr(row, name, value)
                changed = True
        summary["updated" if changed else "unchanged"] += 1

    for row in db.query(AssignmentQuestion).filter(AssignmentQuestion.source == source).all():
        if row.question_id not in in_file and not _touched(row) and row.review_status != REJECTED:
            row.review_status = REJECTED
            summary["retired"] += 1
    summary["lessons"].append(lesson.slug)


def sync_templates(db: Session, summary: dict) -> None:
    for template in templates.TEMPLATES.values():
        lesson = db.query(Lesson).filter(Lesson.slug == template.lesson_slug).first()
        if lesson is None:
            continue
        row = db.query(AssignmentTemplate).filter(AssignmentTemplate.template_id == template.id).first()
        if row is None:
            db.add(AssignmentTemplate(template_id=template.id, lesson_id=lesson.id, title=template.title,
                                      difficulty=template.difficulty, review_status=DRAFT))
            summary["templates_added"] += 1
            continue
        for name, value in {"lesson_id": lesson.id, "title": template.title, "difficulty": template.difficulty}.items():
            if getattr(row, name) != value:
                setattr(row, name, value)
    for row in db.query(AssignmentTemplate).all():
        # Gone from the code: it can't make questions any more.
        if row.template_id not in templates.TEMPLATES and row.review_status != REJECTED:
            row.review_status = REJECTED
            summary["templates_retired"] += 1


def tag_syllabus_topics(db: Session, summary: dict) -> None:
    for pattern, topic in LESSON_TOPICS:
        query = db.query(Lesson).filter((Lesson.syllabus_topic.is_(None)) | (Lesson.syllabus_topic == ""))
        if pattern.endswith("*"):
            query = query.filter(Lesson.slug.startswith(pattern[:-1], autoescape=True))
        else:
            query = query.filter(Lesson.slug == pattern)
        for lesson in query.all():
            lesson.syllabus_topic = topic
            summary["topics_tagged"] += 1


def import_all(db: Session, data_dir: Optional[Path] = None) -> dict:
    data_dir = data_dir or DATA_DIR
    summary = {"added": 0, "updated": 0, "unchanged": 0, "kept_reviewed": 0, "retired": 0, "lessons": [], "missing_lessons": [],
               "templates_added": 0, "templates_retired": 0, "topics_tagged": 0}
    for path in sorted(data_dir.glob("*/*/*.json")):
        import_pool(db, path, summary, data_dir)
        db.flush()
    sync_templates(db, summary)
    tag_syllabus_topics(db, summary)
    db.commit()
    return summary
