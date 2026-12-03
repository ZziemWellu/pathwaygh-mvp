"""Question templates (issue #109, section 1).

Typed-number questions are made fresh for every attempt from a seed stored
on the attempt, so a retry can't be passed by memorising the worked
solutions. Multiple choice questions still come from the stored pool, and
none repeats until every unseen one is used.
"""

import importlib.util
from pathlib import Path

import pytest

from models.assignment import AssignmentAttempt, AssignmentQuestion, AssignmentTemplate
from models.course import Course, Lesson
from modules.assignments import service, templates
from modules.assignments.importer import import_all
from modules.assignments.marking import numeric_correct
from tests.test_assignments import pupil, reviewer, watch


def seed_jhs_maths(db, slugs=("jhs_math_stats_mean", "jhs_math_stats_mode"), approve=True):
    """The first lesson is open; tests start attempts on it."""
    course = Course(slug="jhs-mathematics", title="JHS Maths", level="jhs", country="GH")
    db.add(course)
    db.flush()
    for i, slug in enumerate(slugs):
        db.add(Lesson(course_id=course.id, slug=slug, title=f"Lesson {i + 1}", lesson_type="video", order_index=i))
    db.commit()
    summary = import_all(db)
    if approve:
        for row in db.query(AssignmentQuestion).all():
            row.review_status = "approved"
        for row in db.query(AssignmentTemplate).all():
            row.review_status = "approved"
        db.commit()
    return summary


def start(client, headers, slug):
    response = client.post(f"/api/learn/lessons/{slug}/assignment/attempts", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["attempt"]


def right_answers(db, attempt_id, wrong=0):
    db.expire_all()
    attempt = db.get(AssignmentAttempt, attempt_id)
    items = service.attempt_items(db, attempt)
    out = {}
    for index, qid in enumerate(attempt.question_ids):
        q = items[qid]
        right = index >= wrong
        if q.type == "mcq":
            position = attempt.option_orders[qid].index(q.correct_index)
            out[qid] = position if right else (position + 1) % 4
        else:
            out[qid] = str(q.answer) if right else "999999"
    return out


def hand_in(client, headers, attempt_id, answers):
    response = client.post(f"/api/learn/assignment-attempts/{attempt_id}/submit", json={"answers": answers}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def fail_and_read(client, headers, db, slug):
    attempt = start(client, headers, slug)
    hand_in(client, headers, attempt["id"], right_answers(db, attempt["id"], wrong=10))
    client.post(f"/api/learn/assignment-attempts/{attempt['id']}/solutions-seen", headers=headers)
    return attempt


# --- the templates themselves ---------------------------------------------------


def test_every_numeric_maker_is_a_template_and_every_template_makes_questions():
    jhs = [t for t in templates.TEMPLATES.values() if t.lesson_slug.startswith("jhs_math_")]
    assert len(jhs) >= 30
    for template in jhs:
        for n in range(20):
            q = templates.generate(template.id, f"t:{n}")
            assert q is not None and q.type == "numeric", template.id
            assert q.question.strip() and q.explanation.strip(), template.id
            assert numeric_correct(str(q.answer), q.answer, q.tolerance)


def test_the_same_seed_gives_the_same_question_and_another_seed_new_numbers():
    item = templates.item_id("jhs-math-mean:mean_basic", 0)
    first, again, other = templates.instance(42, item), templates.instance(42, item), templates.instance(43, item)
    assert first == again
    assert first.question != other.question
    assert templates.parse_item_id(item) == ("jhs-math-mean:mean_basic", 0)
    assert templates.parse_item_id("jhs-math-mean-007") is None


def test_the_same_seed_gives_the_same_paper_and_the_same_marking(client, db_session):
    seed_jhs_maths(db_session, slugs=("jhs_math_stats_mode", "jhs_math_stats_mean"))
    headers, _ = pupil(client)
    watch(client, headers, "jhs_math_stats_mode")
    served = start(client, headers, "jhs_math_stats_mode")
    attempt = db_session.get(AssignmentAttempt, served["id"])
    assert attempt.seed is not None
    assert any(templates.parse_item_id(qid) for qid in attempt.question_ids)

    # Rebuilt from the stored seed, the paper is the one that was served.
    rebuilt = service.attempt_items(db_session, attempt)
    for q in served["questions"]:
        assert rebuilt[q["id"]].question == q["question"]
    again = client.post("/api/learn/lessons/jhs_math_stats_mode/assignment/attempts", headers=headers).json()["attempt"]
    assert again["questions"] == served["questions"]

    answers = right_answers(db_session, served["id"], wrong=2)
    result = hand_in(client, headers, served["id"], answers)
    assert (result["correct_count"], result["score"], result["passed"]) == (8, 80, True)
    # The results page rebuilds the same questions and the same marking.
    overview = client.get("/api/learn/lessons/jhs_math_stats_mode/assignment", headers=headers).json()
    assert overview["last_result"]["results"] == result["results"]
    for row in result["results"]:
        if row["type"] == "numeric" and row["is_correct"]:
            assert numeric_correct(row["your_answer"], rebuilt[row["id"]].answer, rebuilt[row["id"]].tolerance)


def test_answers_never_appear_in_the_served_payload(client, db_session):
    seed_jhs_maths(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "jhs_math_stats_mean")
    served = start(client, headers, "jhs_math_stats_mean")
    overview = client.get("/api/learn/lessons/jhs_math_stats_mean/assignment", headers=headers).json()
    attempt = db_session.get(AssignmentAttempt, served["id"])
    items = service.attempt_items(db_session, attempt)
    for payload in (served, overview["in_progress"]):
        text = str(payload)
        for key in ("correct_index", "'answer'", "explanation", "tolerance", "seed"):
            assert key not in text, key
        for q in items.values():
            assert q.explanation not in text
        for q in payload["questions"]:
            assert set(q) <= {"id", "type", "question", "unit", "is_draft", "options"}
    assert str(attempt.seed) not in str(served)


def test_a_retry_gets_different_numbers(client, db_session):
    seed_jhs_maths(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "jhs_math_stats_mean")
    first = fail_and_read(client, headers, db_session, "jhs_math_stats_mean")
    second = start(client, headers, "jhs_math_stats_mean")
    numeric_texts = lambda a: {q["question"] for q in a["questions"] if q["type"] == "numeric"}  # noqa: E731
    assert numeric_texts(first) and numeric_texts(second)
    assert not numeric_texts(first) & numeric_texts(second)
    # The worked solutions of the first attempt don't answer the second.
    seen = client.get("/api/learn/lessons/jhs_math_stats_mean/assignment", headers=headers).json()
    assert seen["in_progress"]["id"] == second["id"]


def test_no_multiple_choice_repeats_until_the_unseen_ones_run_out(client, db_session):
    seed_jhs_maths(db_session, slugs=("jhs_math_stats_mode", "jhs_math_stats_mean"))
    pool = service.available_questions(db_session, db_session.query(Lesson).filter_by(slug="jhs_math_stats_mode").one().id)
    per_attempt = service.pool_share(len(pool), len(templates.for_lesson("jhs_math_stats_mode")))
    assert len(pool) == 22 and per_attempt == 6

    headers, _ = pupil(client)
    watch(client, headers, "jhs_math_stats_mode")
    seen = []
    for _ in range(3):
        attempt = fail_and_read(client, headers, db_session, "jhs_math_stats_mode")
        seen += [q["id"] for q in attempt["questions"] if q["type"] == "mcq"]
    assert len(seen) == 18 and len(set(seen)) == 18

    db_session.query(AssignmentAttempt).update({"submitted_at": service.utcnow()})  # no waiting in this test
    db_session.commit()
    client.post("/api/learn/lessons/jhs_math_stats_mode/opened", headers=headers)
    fourth = [q["id"] for q in start(client, headers, "jhs_math_stats_mode")["questions"] if q["type"] == "mcq"]
    unseen = {q.question_id for q in pool} - set(seen)
    # The four never seen come first; only then two repeats.
    assert unseen <= set(fourth) and len(fourth) == 6


def test_draw_prefers_unseen_then_repeats():
    pool = [AssignmentQuestion(question_id=f"q{i}", difficulty="medium", type="mcq") for i in range(12)]
    drawn = service.draw_questions(pool, [f"q{i}" for i in range(8)])
    assert {f"q{i}" for i in range(8, 12)} <= {q.question_id for q in drawn}


def test_attempts_from_before_templates_still_show_their_results(client, db_session):
    """An attempt made before this release served stored typed-number
    questions. They are retired from the pool now, but stay in the table, so
    the attempt reads exactly as it did."""
    seed_jhs_maths(db_session, approve=False)
    lesson = db_session.query(Lesson).filter_by(slug="jhs_math_stats_mean").one()
    db_session.add(AssignmentQuestion(
        question_id="jhs-math-mean-003", lesson_id=lesson.id, type="numeric", question="Kofi sold oranges...",
        answer=21, tolerance=0, unit="cedis", explanation="Total = 84. Mean = 21.", difficulty="medium",
        order_index=2, review_status="rejected", source="gh/jhs-mathematics/jhs_math_stats_mean.json",
    ))
    headers, user = pupil(client)
    db_session.add(AssignmentAttempt(
        user_id=user["id"], lesson_id=lesson.id, question_ids=["jhs-math-mean-003"], option_orders={},
        answers={"jhs-math-mean-003": "21"}, results={"jhs-math-mean-003": True}, correct_count=1, total_questions=1,
        score=100, passed=True, started_at=service.utcnow(), submitted_at=service.utcnow(),
    ))
    db_session.commit()
    overview = client.get("/api/learn/lessons/jhs_math_stats_mean/assignment", headers=headers).json()
    row = overview["last_result"]["results"][0]
    assert (row["question"], row["correct_answer"], row["is_correct"]) == ("Kofi sold oranges...", "21 cedis", True)


# --- review and the draft switch -------------------------------------------------


@pytest.mark.parametrize("serving, opens", [("1", False), ("0", True)])
def test_draft_templates_count_only_while_drafts_are_served(client, db_session, monkeypatch, serving, opens):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", serving)
    seed_jhs_maths(db_session, approve=False)
    # Only templates: no stored questions.
    db_session.query(AssignmentQuestion).delete()
    db_session.commit()
    headers, _ = pupil(client)
    lessons = client.get("/api/learn/courses/jhs-mathematics", headers=headers).json()["lessons"]
    assert lessons[1]["open"] is opens
    assert lessons[0]["no_assignment"] is opens


def test_a_template_only_lesson_serves_ten_questions(client, db_session):
    seed_jhs_maths(db_session)
    db_session.query(AssignmentQuestion).delete()
    db_session.commit()
    headers, _ = pupil(client)
    watch(client, headers, "jhs_math_stats_mean")
    overview = client.get("/api/learn/lessons/jhs_math_stats_mean/assignment", headers=headers).json()
    assert overview["questions_per_attempt"] == 10
    attempt = start(client, headers, "jhs_math_stats_mean")
    assert len(attempt["questions"]) == 10 and len({q["question"] for q in attempt["questions"]}) == 10


def test_reviewers_approve_a_template_from_three_samples(client, db_session):
    seed_jhs_maths(db_session, slugs=("jhs_math_stats_mean",), approve=False)
    lesson = db_session.query(Lesson).one()
    headers = reviewer(client, db_session, "r@test.com")
    listing = client.get(f"/api/content/assignments/lessons/{lesson.id}/templates", headers=headers).json()
    assert len(listing["templates"]) == 5
    basic = next(t for t in listing["templates"] if t["id"] == "jhs-math-mean:mean_basic")
    assert basic["review_status"] == "pending_review" and len(basic["samples"]) == 3
    assert len({s["question"] for s in basic["samples"]}) == 3
    assert all(s["explanation"] and s["answer"] is not None for s in basic["samples"])

    approved = client.post("/api/content/assignments/templates/jhs-math-mean:mean_basic/review", json={"decision": "approve"}, headers=headers)
    assert approved.json()["template"]["review_status"] == "approved"
    assert approved.json()["history"][0]["action"] == "approved"
    coverage = client.get("/api/content/assignments/coverage", headers=headers).json()
    assert coverage["courses"][0]["lessons"][0]["templates"]["approved"] == 1
    assert client.post("/api/content/assignments/templates/nope/review", json={"decision": "approve"}, headers=headers).status_code == 404
    pupil_headers, _ = pupil(client, "kid@test.com")
    assert client.get(f"/api/content/assignments/lessons/{lesson.id}/templates", headers=pupil_headers).status_code == 403


def test_the_importer_adds_templates_once_and_retires_ones_gone_from_the_code(db_session):
    summary = seed_jhs_maths(db_session, slugs=("jhs_math_stats_mean",), approve=False)
    assert summary["templates_added"] == 5
    assert summary["added"] == 7  # the multiple choice questions
    db_session.add(AssignmentTemplate(template_id="jhs-math-mean:old_one", lesson_id=db_session.query(Lesson).one().id,
                                      title="old", difficulty="easy", review_status="approved"))
    db_session.commit()
    again = import_all(db_session)
    assert (again["templates_added"], again["templates_retired"]) == (0, 1)
    assert db_session.query(AssignmentTemplate).filter_by(template_id="jhs-math-mean:old_one").one().review_status == "rejected"


def test_tutor_grounding_for_a_template_question_has_no_answer(client, db_session):
    from models.user import User
    from modules.tutor.grounding import question_grounding

    seed_jhs_maths(db_session)
    headers, user = pupil(client)
    watch(client, headers, "jhs_math_stats_mean")
    served = start(client, headers, "jhs_math_stats_mean")
    item = next(q for q in served["questions"] if q["type"] == "numeric")
    made = service.attempt_items(db_session, db_session.get(AssignmentAttempt, served["id"]))[item["id"]]
    text = question_grounding(db_session, item["id"], include_answer=True, user=db_session.get(User, user["id"]))
    assert made.question in text and "Lesson 1" in text
    assert made.explanation not in text
    # Someone else's item can't be looked up.
    assert question_grounding(db_session, item["id"], user=None) is None


# --- the migration -------------------------------------------------------------------


def test_the_migration_is_additive_and_rolls_back():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, inspect, text

    path = next((Path(__file__).resolve().parents[1] / "alembic" / "versions").glob("c1d2e3f4a5b6_*.py"))
    spec = importlib.util.spec_from_file_location("migration_c1", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.down_revision == "b0c1d2e3f4a5"

    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE lessons (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE assignment_attempts (id INTEGER PRIMARY KEY, question_ids JSON NOT NULL)"))
        conn.execute(text("INSERT INTO assignment_attempts (id, question_ids) VALUES (1, '[\"q1\"]')"))

        migration.op = Operations(MigrationContext.configure(conn))
        migration.upgrade()
        assert conn.execute(text("SELECT seed, question_ids FROM assignment_attempts")).one() == (None, '["q1"]')
        assert {"assignment_templates", "unit_openings"} <= set(inspect(conn).get_table_names())

        migration.downgrade()
        assert not {"assignment_templates", "unit_openings"} & set(inspect(conn).get_table_names())
        assert "seed" not in {c["name"] for c in inspect(conn).get_columns("assignment_attempts")}
        assert conn.execute(text("SELECT count(*) FROM assignment_attempts")).scalar() == 1
