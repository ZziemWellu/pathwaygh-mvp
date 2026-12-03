"""Creates the schema and demo courses for the end-to-end test. Refuses anything
but a SQLite database, so it can never touch a real one.

    DATABASE_URL=sqlite:///./e2e.db python scripts/e2e_seed.py
"""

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
from models.assignment import AssignmentQuestion  # noqa: E402
from models.course import Course, Lesson  # noqa: E402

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
    # Lesson One's assignment: 9 typed numbers and one multiple choice, all
    # approved, so the smoke test can fail it and then pass it.
    for n in range(1, 10):
        level = "easy" if n <= 3 else "medium" if n <= 8 else "hard"
        db.add(AssignmentQuestion(
            question_id=f"{slug}-q{n}", lesson_id=first.id, type="numeric", question=f"Type the number {n}.",
            answer=n, tolerance=0, explanation=f"The answer is {n}.", difficulty=level, order_index=n, review_status="approved",
        ))
    db.add(AssignmentQuestion(
        question_id=f"{slug}-q10", lesson_id=first.id, type="mcq", question="Pick the word yes.",
        options=["yes", "no", "maybe", "never"], correct_index=0, explanation="The word is yes.",
        difficulty="hard", order_index=10, review_status="approved",
    ))
# One video lesson, first in its course so it is open: the smoke test checks
# the player only loads when the pupil taps play.
video_course = Course(slug="jhs-video-demo", title="JHS Video Demo", description="Demo", level="jhs", country="GH")
db.add(video_course)
db.flush()
db.add(Lesson(
    course_id=video_course.id, slug="jhs-video-demo-1", title="Watch this", lesson_type="video", order_index=0,
    content="Notes under the video.", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", duration_minutes=4,
))
db.commit()
print("seeded")
