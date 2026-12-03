"""
Build the multiple choice assignment pools for the JHS Core Mathematics video
lessons.

The question makers live in modules/assignments/templates/jhs_maths.py, so
they can run at runtime (issue #109). Makers that write typed-number
questions are templates: every assignment attempt gets fresh numbers from
them, and they are reviewed in Content tools from three sample instances.
Makers that write multiple choice ("concept") questions feed the stored pool
this script writes.

The pool is built exactly as before - every maker runs round-robin from a
fixed seed - and then only the multiple choice questions are kept, so each
one keeps the id and wording it always had and past attempts still read
correctly. Every answer is computed, not typed by hand, so the answer key can
be re-checked by running this file again (the tests do exactly that).

All questions and templates are drafts until a teacher approves them.

Usage:
    python scripts/build_assignments_jhs_maths.py            # writes the files
    python scripts/build_assignments_jhs_maths.py --check    # rebuild and compare, no writes
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.assignments import templates  # noqa: E402
from modules.assignments.templates.base import Pool, fill, fmt  # noqa: E402
from modules.assignments.templates.jhs_maths import COURSE, LESSONS, pool_prefix  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "assignments" / "gh" / COURSE
SEED = 20261202
SOURCE = "Drafted by AI (Claude) to match the lesson video. Not yet checked by a teacher."



def build() -> dict[str, str]:
    """Return {filename: content} for every output file."""
    files: dict[str, str] = {}
    review_rows = []
    for i, (slug, prefix, title, makers) in enumerate(LESSONS):
        rng = random.Random(SEED + i)
        pool = Pool(slug, pool_prefix(prefix), rng)
        fill(pool, makers)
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
            review_rows.append([title, q["id"], q["type"], q["difficulty"], q["question"], options, answer,
                                q["explanation"], "", ""])
        for template in templates.for_lesson(slug):
            for n, sample in enumerate(templates.samples(template.id), start=1):
                answer = fmt(sample.answer) + (f" {sample.unit}" if sample.unit else "")
                review_rows.append([title, f"{template.id} (sample {n})", "template", sample.difficulty, sample.question,
                                    "(pupil types a number; new numbers on every attempt)", answer, sample.explanation,
                                    "", ""])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["lesson", "id", "type", "difficulty", "question", "options", "correct_answer",
                "worked_solution", "teacher_decision (approve / fix / remove)", "teacher_note"])
    w.writerows(review_rows)
    files["teacher_review.csv"] = "\ufeff" + buf.getvalue()  # BOM so Excel opens ₵ and ² correctly
    return files


def _check_answer(q: dict, label: str) -> None:
    if q["question"].startswith("Find the median of: ") and q["type"] == "numeric":
        nums = [float(x) for x in q["question"].split(": ", 1)[1].split(", ")]
        assert abs(median(nums) - q["answer"]) < 1e-9, label
    if q["question"].startswith("Find the mean of: ") and q["type"] == "numeric":
        nums = [float(x) for x in q["question"].split(": ", 1)[1].split(".")[0].split(", ")]
        assert abs(sum(nums) / len(nums) - q["answer"]) < 0.01, label


def verify(files: dict[str, str], instances: int = 200) -> None:
    """Independent re-checks of answer keys that are easy to get wrong, for
    the stored pools and for many instances of every template."""
    for name, content in files.items():
        if not name.endswith(".json"):
            continue
        doc = json.loads(content)
        qs = doc["questions"]
        assert qs, name
        assert len({q["id"] for q in qs}) == len(qs)
        for q in qs:
            assert q["explanation"].strip(), q["id"]
            assert q["type"] == "mcq", q["id"]
            assert len(q["options"]) == 4 and len(set(q["options"])) == 4, q["id"]
            assert 0 <= q["correct_index"] < 4
            _check_answer(q, q["id"])
    for slug, *_ in LESSONS:
        for template in templates.for_lesson(slug):
            for n in range(instances):
                q = templates.generate(template.id, f"verify:{n}")
                assert q is not None and q.explanation.strip(), template.id
                _check_answer({"question": q.question, "type": q.type, "answer": q.answer}, template.id)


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
