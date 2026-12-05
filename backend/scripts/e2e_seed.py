"""Creates the schema and demo courses for the end-to-end test. Refuses anything
but a SQLite database, so it can never touch a real one.

    DATABASE_URL=sqlite:///./e2e.db python scripts/e2e_seed.py
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

if not os.environ.get("DATABASE_URL", "").startswith("sqlite:"):
    sys.exit("Refusing to run: DATABASE_URL must be a sqlite: URL")

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from main import app  # noqa: E402,F401  (registers every model)
from core.database import Base, SessionLocal, engine  # noqa: E402
from models.assignment import AssignmentQuestion, AssignmentTemplate  # noqa: E402
from models.course import Course, Lesson  # noqa: E402
from modules.assignments.importer import DATA_DIR as ASSIGNMENTS_DIR, import_pool, sync_templates  # noqa: E402

Base.metadata.create_all(engine)
db = SessionLocal()
for path in sorted((BACKEND / "data/courses/primary").glob("*.json")):
    data = json.loads(path.read_text(encoding="utf-8"))
    course = Course(slug=data["slug"], title=data["title"], description=data["description"], level=data["level"], country=data["country"])
    db.add(course)
    db.flush()
    for index, lesson in enumerate(data["lessons"]):
        db.add(Lesson(course_id=course.id, slug=lesson["id"], title=lesson["title"], lesson_type="text", order_index=index, content=lesson["content"]))
for slug, level in (("jhs-demo", "jhs"), ("shs-demo", "shs")):
    course = Course(slug=slug, title=f"{level.upper()} Core Mathematics", description="Demo", level=level, country="GH")
    db.add(course)
    db.flush()
    first = Lesson(course_id=course.id, slug=f"{slug}-1", title="One", lesson_type="text", order_index=0, content="Hello")
    db.add(first)
    db.add(Lesson(course_id=course.id, slug=f"{slug}-2", title="Two", lesson_type="text", order_index=1, content="Hello again"))
    # Later lessons, so the class score table has more than two columns.
    for n, title in enumerate(("Three", "Four", "Five", "Six"), start=3):
        db.add(Lesson(course_id=course.id, slug=f"{slug}-{n}", title=title, lesson_type="text", order_index=n - 1, content="More"))
    db.flush()
    if slug == "jhs-demo":
        # Lessons Two to Six get an assignment question each, and the course
        # two syllabus units, so the demo school (scripts/seed_demo_school.py)
        # has stuck pupils, a logged unlock and a unit opened.
        for n, lesson in enumerate(db.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.order_index), start=1):
            lesson.syllabus_topic = "jhs3.maths.number.number-numeration" if n <= 3 else "jhs3.maths.data.averages"
            if n > 1:
                db.add(AssignmentQuestion(
                    question_id=f"{slug}-l{n}-q1", lesson_id=lesson.id, type="mcq", question="Pick the word yes.",
                    options=["yes", "no", "maybe", "never"], correct_index=0, explanation="The word is yes.",
                    difficulty="easy", order_index=0, review_status="approved",
                ))
    # Lesson One's assignment: typed-number questions made fresh on every
    # attempt from the demo template (modules/assignments/templates/demo.py),
    # approved below, so the smoke test can fail it, see new numbers on the
    # retry, and pass it. Plus one stored multiple choice question.
    db.add(AssignmentQuestion(
        question_id=f"{slug}-q10", lesson_id=first.id, type="mcq", question="Pick the word yes.",
        options=["yes", "no", "maybe", "never"], correct_index=0, explanation="The word is yes.",
        difficulty="hard", order_index=10, review_status="approved",
    ))
# A draft course, titled as the imported ones are: visitors and pupils must
# never see it; the demo school does.
draft = Course(slug="jhs3-draft", title="JHS 3 Mathematics (draft)", description="Draft", level="jhs", country="GH", review_status="pending_review")
db.add(draft)
db.flush()
db.add(Lesson(course_id=draft.id, slug="jhs3-draft-1", title="Sets", lesson_type="text", order_index=0, content="Draft", review_status="pending_review"))
# One video lesson, first in its course so it is open: the smoke test checks
# the player only loads when the pupil taps play.
video_course = Course(slug="jhs-video-demo", title="JHS Video Demo", description="Demo", level="jhs", country="GH")
db.add(video_course)
db.flush()
db.add(Lesson(
    course_id=video_course.id, slug="jhs-video-demo-1", title="Watch this", lesson_type="video", order_index=0,
    content="Notes under the video.", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", duration_minutes=4,
))
db.flush()
# The Nigeria JSS draft courses and their draft pools (issue #116), loaded as
# on a real deploy: by their migration, then the assignment importer. They
# stay drafts, so only the demo schools see them.
_spec = importlib.util.spec_from_file_location("ng_drafts", next((BACKEND / "alembic/versions").glob("e3f4a5b6c7d8_*.py")))
_ng_drafts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ng_drafts)
_ng_drafts.load(db.connection())
_summary = {"added": 0, "updated": 0, "unchanged": 0, "kept_reviewed": 0, "retired": 0, "lessons": [], "missing_lessons": []}
for path in sorted((ASSIGNMENTS_DIR / "ng").glob("*/*.json")):
    import_pool(db, path, _summary)
db.flush()
sync_templates(db, {"templates_added": 0, "templates_retired": 0})
db.flush()
for template in db.query(AssignmentTemplate).all():
    # The demo template only: Nigeria's stay drafts, as in production.
    if not template.template_id.startswith("ng-"):
        template.review_status = "approved"
db.commit()
print("seeded")
