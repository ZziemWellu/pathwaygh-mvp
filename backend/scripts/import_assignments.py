"""
Loads the lesson assignment pools (data/assignments/) into the database.

Runs on every deploy, after `alembic upgrade head`, and is safe to re-run: it
matches questions by id and never changes a question a teacher has edited or
reviewed in the app. See modules/assignments/importer.py.

Usage (from backend/):
    python scripts/import_assignments.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

import models  # noqa: E402,F401  (registers every model)
from core.database import SessionLocal  # noqa: E402
from modules.assignments.importer import import_all  # noqa: E402


def main() -> None:
    db = SessionLocal()
    try:
        summary = import_all(db)
    finally:
        db.close()
    print(
        f"Assignments: {summary['added']} added, {summary['updated']} updated, {summary['unchanged']} unchanged, "
        f"{summary['kept_reviewed']} kept as a teacher left them, {summary['retired']} retired."
    )
    print(
        f"Templates: {summary['templates_added']} added, {summary['templates_retired']} retired. "
        f"Lessons tagged with a syllabus topic: {summary['topics_tagged']}."
    )
    if summary["missing_lessons"]:
        print("Skipped (no lesson with this slug yet): " + ", ".join(summary["missing_lessons"]))


if __name__ == "__main__":
    main()
