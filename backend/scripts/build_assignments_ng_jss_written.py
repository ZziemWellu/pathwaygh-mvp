"""
Build the multiple choice assignment pools for the Nigeria JSS English Studies
and Basic Science draft lessons (issue #116) from the hand-written questions
in scripts/ng_jss_english_questions.py and scripts/ng_jss_science_questions.py.

Options are shuffled from a seed made of the question id, so a rebuild gives
the same files. tests/test_nigeria_courses.py rebuilds them and fails if the
committed files differ, so change the question files, not the JSON, and run:

    python scripts/build_assignments_ng_jss_written.py            # writes the files
    python scripts/build_assignments_ng_jss_written.py --check    # rebuild and compare, no writes

Everything is a draft (pending_review) until a Nigerian teacher approves it.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

import ng_jss_english_questions as english  # noqa: E402
import ng_jss_science_questions as science  # noqa: E402

from modules.assignments import templates  # noqa: E402
from modules.assignments.templates.base import fmt  # noqa: E402

OUT_ROOT = BACKEND / "data" / "assignments" / "ng"
SOURCE = "Drafted by AI (Claude) to match the reading lesson. Not yet checked by a teacher."
DIFFICULTIES = ("easy", "medium", "hard")

COURSES = [
    ("ng-jss-english", "ng-jss-eng", english.LESSONS),
    ("ng-jss-basic-science", "ng-jss-sci", science.LESSONS),
]


def _question(qid: str, row: tuple) -> dict:
    question, correct, wrong, explanation, difficulty = row
    if len(wrong) != 3 or len({correct, *wrong}) != 4:
        raise ValueError(f"{qid}: needs one right answer and three different wrong ones")
    if difficulty not in DIFFICULTIES or not explanation.strip():
        raise ValueError(f"{qid}: bad difficulty or missing explanation")
    options = [correct, *wrong]
    random.Random(qid).shuffle(options)
    return {"id": qid, "type": "mcq", "question": question, "options": options,
            "correct_index": options.index(correct), "explanation": explanation, "difficulty": difficulty}


def build() -> dict[str, str]:
    """Return {relative path: content} for every output file."""
    files: dict[str, str] = {}
    for course, id_prefix, lessons in COURSES:
        review_rows = []
        for slug, prefix, title, rows in lessons:
            questions = [_question(f"{id_prefix}-{prefix}-{n:03d}", row) for n, row in enumerate(rows, start=1)]
            doc = {
                "course": course,
                "lesson_slug": slug,
                "lesson_title": title,
                "review_status": "pending_review",
                "source": SOURCE,
                "questions_per_attempt": 10,
                "pass_mark_percent": 70,
                "questions": questions,
            }
            files[f"{course}/{slug}.json"] = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
            for q in questions:
                options = " | ".join(f"{chr(65 + k)}) {o}" for k, o in enumerate(q["options"]))
                answer = f"{chr(65 + q['correct_index'])}) {q['options'][q['correct_index']]}"
                review_rows.append([title, q["id"], q["type"], q["difficulty"], q["question"], options, answer, q["explanation"], "", ""])
            for template in templates.for_lesson(slug):
                for n, sample in enumerate(templates.samples(template.id), start=1):
                    answer = fmt(sample.answer) + (f" {sample.unit}" if sample.unit else "")
                    review_rows.append([title, f"{template.id} (sample {n})", "template", sample.difficulty, sample.question,
                                        "(pupil types a number; new numbers on every attempt)", answer, sample.explanation, "", ""])
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["lesson", "id", "type", "difficulty", "question", "options", "correct_answer",
                    "worked_solution", "teacher_decision (approve / fix / remove)", "teacher_note"])
        w.writerows(review_rows)
        files[f"{course}/teacher_review.csv"] = "﻿" + buf.getvalue()
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the files on disk")
    args = ap.parse_args()
    files = build()
    if args.check:
        stale = [n for n, c in files.items() if not (OUT_ROOT / n).exists() or (OUT_ROOT / n).read_bytes().decode("utf-8") != c]
        if stale:
            print("Out of date:", ", ".join(stale))
            return 1
        print("Assignment pools are up to date.")
        return 0
    for name, content in files.items():
        (OUT_ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT_ROOT / name).write_text(content, encoding="utf-8", newline="\n")
    total = sum(len(json.loads(c)["questions"]) for n, c in files.items() if n.endswith(".json"))
    print(f"Wrote {len(files)} files under {OUT_ROOT} ({total} multiple choice questions).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
