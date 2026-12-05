"""
Build the multiple choice assignment pools for the Nigeria JSS Mathematics
reading lessons (issue #116), the same way build_assignments_jhs_maths.py
does for Ghana.

The question makers live in modules/assignments/templates/ng_jss_maths.py.
Makers that write typed-number questions are templates: every attempt gets
fresh numbers from them. The multiple choice makers run round-robin from a
fixed seed, and the multiple choice questions they write are the stored pool
this script writes to data/assignments/ng/ng-jss-mathematics/. Every answer
is computed, not typed by hand, and tests/test_nigeria_courses.py rebuilds
the pools and fails if the committed files differ.

Everything is a draft (pending_review) until a Nigerian teacher approves it.

Usage:
    python scripts/build_assignments_ng_jss_maths.py            # writes the files
    python scripts/build_assignments_ng_jss_maths.py --check    # rebuild and compare, no writes
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.assignments import templates  # noqa: E402
from modules.assignments.templates.base import Pool, fill, fmt  # noqa: E402
from modules.assignments.templates.ng_jss_maths import COURSE, LESSONS, pool_prefix  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "assignments" / "ng" / COURSE
SEED = 20261205
SOURCE = "Drafted by AI (Claude) to match the reading lesson. Not yet checked by a teacher."


def build() -> dict[str, str]:
    """Return {filename: content} for every output file."""
    files: dict[str, str] = {}
    review_rows = []
    for i, (slug, prefix, title, makers) in enumerate(LESSONS):
        pool = Pool(slug, pool_prefix(prefix), random.Random(SEED + i))
        fill(pool, makers, target=48)
        concept = [q for q in pool.questions if q["type"] == "mcq"]
        doc = {
            "course": COURSE,
            "lesson_slug": slug,
            "lesson_title": title,
            "review_status": "pending_review",
            "source": SOURCE,
            "questions_per_attempt": 10,
            "pass_mark_percent": 70,
            "questions": concept,
        }
        files[f"{slug}.json"] = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        for q in concept:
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
    files["teacher_review.csv"] = "﻿" + buf.getvalue()  # BOM so Excel opens ₦ and ² correctly
    return files


def verify(files: dict[str, str], instances: int = 200) -> None:
    """Checks every pool question and many instances of every template."""
    for name, content in files.items():
        if not name.endswith(".json"):
            continue
        qs = json.loads(content)["questions"]
        assert qs and len({q["id"] for q in qs}) == len(qs), name
        for q in qs:
            assert q["type"] == "mcq" and q["explanation"].strip(), q["id"]
            assert len(q["options"]) == 4 and len(set(q["options"])) == 4, q["id"]
            assert 0 <= q["correct_index"] < 4, q["id"]
    for slug, *_ in LESSONS:
        for template in templates.for_lesson(slug):
            for n in range(instances):
                q = templates.generate(template.id, f"verify:{n}")
                assert q is not None and q.explanation.strip(), template.id


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the files on disk")
    args = ap.parse_args()
    files = build()
    verify(files)
    if args.check:
        stale = [n for n, c in files.items() if not (OUT_DIR / n).exists() or (OUT_DIR / n).read_bytes().decode("utf-8") != c]
        if stale:
            print("Out of date:", ", ".join(stale))
            return 1
        print("Assignment pools are up to date.")
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for n, c in files.items():
        (OUT_DIR / n).write_text(c, encoding="utf-8", newline="\n")
    total = sum(len(json.loads(c)["questions"]) for n, c in files.items() if n.endswith(".json"))
    count = sum(len(templates.for_lesson(slug)) for slug, *_ in LESSONS)
    print(f"Wrote {len(files)} files to {OUT_DIR} ({total} multiple choice questions; {count} templates in code).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
