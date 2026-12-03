# Lesson assignments

Every lesson ends with an assignment. A pupil must score at least the pass mark
(70%) to unlock the next lesson. This folder holds the question pools for
those assignments, one JSON file per lesson:

```
data/assignments/<country>/<course-slug>/<lesson-slug>.json
```

`scripts/import_assignments.py` loads them into the `assignment_questions`
table on every deploy (after `alembic upgrade head`). It matches questions by
`id`, never changes a question a teacher has edited or reviewed in Content
tools → Assignments, and skips a pool whose lesson slug isn't in the database
yet. The gating rules are in `modules/assignments/service.py`.

## File format

```json
{
  "course": "jhs-mathematics",
  "lesson_slug": "jhs_math_stats_mean",
  "lesson_title": "Finding the Mean",
  "review_status": "pending_review",
  "source": "Drafted by AI (Claude) to match the lesson video. Not yet checked by a teacher.",
  "questions_per_attempt": 10,
  "pass_mark_percent": 70,
  "questions": [ ... ]
}
```

Each question is one of two types.

**Multiple choice** has four options. `correct_index` points into `options`.

```json
{ "id": "jhs-math-mean-007", "type": "mcq", "question": "What is the mean of 6, 1, 6, 6, 6?",
  "options": ["5", "6.25", "25", "12.5"], "correct_index": 0,
  "explanation": "Count the numbers carefully: there are 5 of them. ...", "difficulty": "medium" }
```

**Numeric**: the pupil types a number. An answer is accepted if it is within
`tolerance` of `answer`. Tolerance is 0 for whole-number answers and 0.005
where the question asks for 2 decimal places, so 4.14 is accepted for 4.1429
but 4.15 is not. `unit` is optional and is shown next to the answer box.

```json
{ "id": "jhs-math-mean-003", "type": "numeric", "question": "Kofi sold oranges ...",
  "answer": 21, "tolerance": 0, "unit": "cedis",
  "explanation": "Total = 12 + 16 + 36 + 20 = GH₵84. ...", "difficulty": "medium" }
```

`explanation` is the worked solution. Pupils see it for every question they
got wrong before they are allowed to retry.

## How an attempt should draw questions

- 10 questions per attempt, drawn at random from the pool of 36. Options are
  shuffled again on every attempt.
- Mix the difficulties: roughly 3 easy, 5 medium and 2 hard where the pool
  allows it.
- Try not to repeat questions from the pupil's previous attempt.

## Review

All pools start as `pending_review`. A teacher works through
`teacher_review.csv` in each course folder. For each row they mark
approve / fix / remove and add a note if needed. Only approved questions
should ever reach pupils once the draft switch (`SERVE_DRAFT_QUESTIONS`) is
off.

## JHS Core Mathematics

`scripts/build_assignments_jhs_maths.py` generates the JHS maths pools. The
numbers come from a fixed seed, and every answer is computed by the script, not
typed by hand. `tests/test_assignment_pools.py` rebuilds the pools and fails if
the committed files differ, so do not edit the JSON by hand. Change the
script and run:

```
python scripts/build_assignments_jhs_maths.py
```

Teacher corrections should go into the script as well, so they survive a
rebuild.
