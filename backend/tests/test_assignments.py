"""Lesson assignments and the unlock rule (issue #102).

A pupil opens lesson N+1 only once lesson N is passed at 70% or more, or a
teacher at their school unlocked it. The server serves the questions, marks
the answers and decides what is open; the client never sees an answer before
handing in, and never sends a score.
"""

from datetime import timedelta

import pytest

from models.assignment import AssignmentAttempt, AssignmentQuestion, LessonUnlock
from models.course import Course, Lesson
from models.progress import LessonProgress
from models.user import User
from modules.assignments import service
from modules.assignments.marking import numeric_correct, parse_number
from tests.conftest import register_user

# --- helpers ----------------------------------------------------------------


def seed_course(db, lessons=3, slug="maths", with_questions=(0, 1, 2), status="approved", per_lesson=36, test_out=False):
    course = Course(slug=slug, title="Maths", level="jhs", country="GH", test_out_enabled=test_out)
    db.add(course)
    db.flush()
    rows = []
    for i in range(lessons):
        lesson = Lesson(course_id=course.id, slug=f"{slug}-{i + 1}", title=f"Lesson {i + 1}", lesson_type="video", order_index=i)
        db.add(lesson)
        db.flush()
        rows.append(lesson)
        if i in with_questions:
            add_questions(db, lesson, per_lesson, status=status)
    db.commit()
    return course, rows


def add_questions(db, lesson, count, status="approved"):
    # A quarter easy, half medium, a quarter hard. Every third is multiple choice.
    for n in range(count):
        difficulty = "easy" if n % 4 == 0 else "hard" if n % 4 == 3 else "medium"
        qid = f"{lesson.slug}-q{n:03d}"
        if n % 3 == 0:
            db.add(AssignmentQuestion(
                question_id=qid, lesson_id=lesson.id, type="mcq", question=f"Pick {n}",
                options=[str(n), str(n + 1), str(n + 2), str(n + 3)], correct_index=0,
                explanation=f"It is {n}.", difficulty=difficulty, order_index=n, review_status=status,
            ))
        else:
            db.add(AssignmentQuestion(
                question_id=qid, lesson_id=lesson.id, type="numeric", question=f"Type {n}",
                answer=float(n), tolerance=0.0, unit="cedis" if n % 2 else None,
                explanation=f"It is {n}.", difficulty=difficulty, order_index=n, review_status=status,
            ))
    db.flush()


def pupil(client, email="pupil@test.com"):
    data = register_user(client, email=email)
    return {"Authorization": f"Bearer {data['token']}"}, data["user"]


def watch(client, headers, slug):
    response = client.post(f"/api/learn/lessons/{slug}/progress", json={"watched": True}, headers=headers)
    assert response.status_code == 200, response.text


def start(client, headers, slug):
    response = client.post(f"/api/learn/lessons/{slug}/assignment/attempts", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["attempt"]


def answers_for(db, attempt_id, correct):
    """Right answers for the first `correct` questions, wrong for the rest."""
    db.expire_all()
    attempt = db.get(AssignmentAttempt, attempt_id)
    out = {}
    for index, qid in enumerate(attempt.question_ids):
        q = db.query(AssignmentQuestion).filter(AssignmentQuestion.question_id == qid).one()
        right = index < correct
        if q.type == "mcq":
            order = attempt.option_orders[qid]
            position = order.index(q.correct_index)
            out[qid] = position if right else (position + 1) % 4
        else:
            out[qid] = str(int(q.answer)) if right else "999999"
    return out


def submit(client, headers, db, attempt_id, correct):
    response = client.post(f"/api/learn/assignment-attempts/{attempt_id}/submit", json={"answers": answers_for(db, attempt_id, correct)}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def fail_once(client, headers, db, slug):
    attempt = start(client, headers, slug)
    result = submit(client, headers, db, attempt["id"], correct=2)
    client.post(f"/api/learn/assignment-attempts/{attempt['id']}/solutions-seen", headers=headers)
    return result


def statuses(client, headers, slug="maths"):
    return [lesson["status"] for lesson in client.get(f"/api/learn/courses/{slug}", headers=headers).json()["lessons"]]


# --- the gate ---------------------------------------------------------------


def test_next_lesson_stays_locked_until_the_assignment_is_passed(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    client.post("/api/learn/courses/maths/enroll", headers=headers)

    assert statuses(client, headers) == ["open", "locked", "locked"]
    locked = client.get("/api/learn/lessons/maths-2", headers=headers)
    assert locked.status_code == 403
    assert locked.json()["detail"] == {"code": "lesson_locked", "message": "Pass the assignment for Lesson 1 to open this."}
    # Nor can it be marked watched, or its assignment started.
    assert client.post("/api/learn/lessons/maths-2/progress", json={"watched": True}, headers=headers).status_code == 403
    assert client.post("/api/learn/lessons/maths-2/assignment/attempts", headers=headers).status_code == 403

    # Watching alone isn't enough.
    watch(client, headers, "maths-1")
    assert statuses(client, headers) == ["assignment_due", "locked", "locked"]
    assert client.get("/api/learn/lessons/maths-2", headers=headers).status_code == 403

    # 60% fails.
    attempt = start(client, headers, "maths-1")
    result = submit(client, headers, db_session, attempt["id"], correct=6)
    assert (result["score"], result["passed"]) == (60, False)
    assert client.get("/api/learn/lessons/maths-2", headers=headers).status_code == 403

    # 70% passes and opens the next lesson only.
    client.post(f"/api/learn/assignment-attempts/{attempt['id']}/solutions-seen", headers=headers)
    attempt = start(client, headers, "maths-1")
    result = submit(client, headers, db_session, attempt["id"], correct=7)
    assert (result["score"], result["passed"]) == (70, True)
    assert result["next_lesson"] == {"id": "maths-2", "title": "Lesson 2", "open": True, "number": 2}
    assert statuses(client, headers) == ["passed", "open", "locked"]
    assert client.get("/api/learn/lessons/maths-2", headers=headers).status_code == 200
    lesson_one = client.get("/api/learn/courses/maths", headers=headers).json()["lessons"][0]
    assert lesson_one["best_score"] == 70


def test_assignment_needs_the_lesson_watched_first(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    response = client.post("/api/learn/lessons/maths-1/assignment/attempts", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "not_watched"


def test_a_lesson_without_questions_does_not_block(client, db_session):
    seed_course(db_session, with_questions=(1,))
    headers, _ = pupil(client)
    lessons = client.get("/api/learn/courses/maths", headers=headers).json()["lessons"]
    # Lesson 1 has none, so lesson 2 is open; lesson 3 waits for lesson 2's.
    assert [lesson["status"] for lesson in lessons] == ["open", "open", "locked"]
    assert lessons[0]["no_assignment"] is True
    assert lessons[1]["no_assignment"] is False
    overview = client.get("/api/learn/lessons/maths-1/assignment", headers=headers).json()
    assert overview["blocked"] == {"code": "no_assignment", "message": "No assignment yet."}


def test_a_no_assignment_lesson_cannot_skip_a_locked_one(client, db_session):
    seed_course(db_session, lessons=4, with_questions=(0, 2))
    headers, _ = pupil(client)
    # Lesson 2 has no assignment, but it is behind lesson 1's.
    assert statuses(client, headers) == ["open", "locked", "locked", "locked"]


@pytest.mark.parametrize("serving, expected", [("1", ["open", "locked"]), ("0", ["open", "open"])])
def test_draft_questions_count_only_while_drafts_are_served(client, db_session, monkeypatch, serving, expected):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", serving)
    seed_course(db_session, lessons=2, with_questions=(0,), status="pending_review")
    headers, _ = pupil(client)
    assert statuses(client, headers) == expected


def test_rejected_questions_never_count(client, db_session):
    seed_course(db_session, lessons=2, with_questions=(0,), status="rejected")
    headers, _ = pupil(client)
    assert statuses(client, headers) == ["open", "open"]


def test_staff_and_reviewers_open_every_lesson(client, db_session):
    seed_course(db_session)
    headers, user = pupil(client, "teacher@test.com")
    db_session.get(User, user["id"]).is_contributor = True
    db_session.commit()
    assert client.get("/api/learn/lessons/maths-3", headers=headers).status_code == 200


def test_signed_out_visitors_see_the_first_lesson_and_free_previews_only(client, db_session):
    _, lessons = seed_course(db_session)
    lessons[2].is_free_preview = True
    db_session.commit()
    assert client.get("/api/learn/lessons/maths-1").status_code == 200
    assert client.get("/api/learn/lessons/maths-2").status_code == 403
    assert client.get("/api/learn/lessons/maths-3").status_code == 200


def test_lessons_watched_before_the_release_count_as_passed(client, db_session):
    _, lessons = seed_course(db_session)
    headers, user = pupil(client)
    db_session.add(LessonProgress(user_id=user["id"], lesson_id=lessons[0].id, watched=True, grandfathered_pass=True))
    db_session.commit()
    assert statuses(client, headers) == ["passed", "open", "locked"]
    assert client.get("/api/learn/lessons/maths-2", headers=headers).status_code == 200


def test_a_passed_lesson_stays_open(client, db_session):
    _, lessons = seed_course(db_session)
    headers, user = pupil(client)
    # Grandfathered out of order: lesson 2 was watched, lesson 1 wasn't.
    db_session.add(LessonProgress(user_id=user["id"], lesson_id=lessons[1].id, watched=True, grandfathered_pass=True))
    db_session.commit()
    assert statuses(client, headers) == ["open", "passed", "open"]


# --- attempts: serving, secrecy and marking ------------------------------------


def test_answers_are_never_sent_before_hand_in(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    overview = client.get("/api/learn/lessons/maths-1/assignment", headers=headers).json()
    for payload in (attempt, overview["in_progress"]):
        text = str(payload)
        for secret in ("correct_index", "answer", "explanation", "It is "):
            assert secret not in text, secret


def test_each_attempt_serves_ten_shuffled_questions_with_the_difficulty_mix(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    assert len(attempt["questions"]) == attempt["total_questions"] == 10

    stored = db_session.get(AssignmentAttempt, attempt["id"])
    by_id = {q.question_id: q for q in db_session.query(AssignmentQuestion).all()}
    levels = sorted(by_id[qid].difficulty for qid in stored.question_ids)
    assert levels.count("easy") == 3 and levels.count("medium") == 5 and levels.count("hard") == 2
    for served in attempt["questions"]:
        if served["type"] == "mcq":
            original = by_id[served["id"]].options
            order = stored.option_orders[served["id"]]
            assert sorted(order) == [0, 1, 2, 3]
            assert served["options"] == [original[i] for i in order]


def test_options_are_shuffled_on_every_attempt():
    q = AssignmentQuestion(question_id="x", type="mcq", options=["a", "b", "c", "d"], correct_index=0)
    orders = {tuple(service.option_order(q)) for _ in range(50)}
    assert len(orders) > 5


def test_a_retry_gets_different_questions_where_the_pool_allows(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    first = start(client, headers, "maths-1")
    submit(client, headers, db_session, first["id"], correct=1)
    client.post(f"/api/learn/assignment-attempts/{first['id']}/solutions-seen", headers=headers)
    second = start(client, headers, "maths-1")
    assert not {q["id"] for q in first["questions"]} & {q["id"] for q in second["questions"]}


def test_a_small_pool_serves_what_it_has():
    pool = [AssignmentQuestion(question_id=f"q{i}", difficulty="medium") for i in range(6)]
    assert len(service.draw_questions(pool, [])) == 6
    pool = [AssignmentQuestion(question_id=f"q{i}", difficulty="hard") for i in range(12)]
    drawn = service.draw_questions(pool, [f"q{i}" for i in range(5)])
    # Short of easy and medium questions, it fills with hard ones, fresh first.
    assert len(drawn) == 10
    assert {f"q{i}" for i in range(5, 12)} <= {q.question_id for q in drawn}


def test_starting_twice_resumes_the_same_attempt(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    first = start(client, headers, "maths-1")
    again = start(client, headers, "maths-1")
    assert again["id"] == first["id"] and again["questions"] == first["questions"]


def test_submit_rejects_questions_that_were_not_served(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    served = {q["id"] for q in attempt["questions"]}
    other = next(q.question_id for q in db_session.query(AssignmentQuestion).all() if q.question_id not in served)
    answers = answers_for(db_session, attempt["id"], correct=10)
    response = client.post(f"/api/learn/assignment-attempts/{attempt['id']}/submit", json={"answers": {**answers, other: "1"}}, headers=headers)
    assert response.status_code == 400
    assert db_session.get(AssignmentAttempt, attempt["id"]).submitted_at is None


def test_the_server_marks_and_ignores_a_claimed_score(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    response = client.post(
        f"/api/learn/assignment-attempts/{attempt['id']}/submit",
        json={"answers": {}, "score": 100, "passed": True},
        headers=headers,
    )
    body = response.json()
    assert (body["score"], body["passed"], body["correct_count"]) == (0, False, 0)
    # Wrong answers come back with the right answer and the worked solution.
    assert all(r["explanation"] and r["correct_answer"] for r in body["results"])
    assert client.post(f"/api/learn/assignment-attempts/{attempt['id']}/submit", json={"answers": {}}, headers=headers).status_code == 409


def test_another_pupils_attempt_is_not_found(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    other, _ = pupil(client, "other@test.com")
    response = client.post(f"/api/learn/assignment-attempts/{attempt['id']}/submit", json={"answers": {}}, headers=other)
    assert response.status_code == 404


@pytest.mark.parametrize(
    "typed, answer, tolerance",
    [
        ("−5", -5, 0),
        ("-5", -5, 0),
        ("- 5", -5, 0),
        ("5.50", 5.5, 0),
        ("5,5", 5.5, 0),
        ("5,50", 5.5, 0),
        ("96°", 96, 0),
        ("96 °", 96, 0),
        ("21 cedis", 21, 0),
        ("GH₵21", 21, 0),
        (" 7 ", 7, 0),
        ("4.14", 4.1429, 0.005),
        ("4,14", 4.1429, 0.005),
        ("1,500", 1500, 0),
        ("1 500", 1500, 0),
        ("45%", 45, 0),
    ],
)
def test_numeric_answers_accepted(typed, answer, tolerance):
    assert numeric_correct(typed, answer, tolerance)


@pytest.mark.parametrize(
    "typed, answer, tolerance",
    [
        ("4.15", 4.1429, 0.005),
        ("5", -5, 0),
        ("5 6", 56, 0),
        ("1/2", 0.5, 0),
        ("five", 5, 0),
        ("", 0, 0),
        (None, 0, 0),
        ("5,5,5", 555, 0),
        ("x2", 2, 0),
    ],
)
def test_numeric_answers_rejected(typed, answer, tolerance):
    assert not numeric_correct(typed, answer, tolerance)


def test_parse_number_reads_a_decimal_comma_and_a_thousands_comma():
    assert parse_number("0,125") == 0.125
    assert parse_number("12,5 cm") == 12.5
    assert parse_number("1,500.25") == 1500.25


# --- after handing in -----------------------------------------------------------


def test_worked_solutions_must_be_opened_before_a_retry(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    submit(client, headers, db_session, attempt["id"], correct=3)

    blocked = client.post("/api/learn/lessons/maths-1/assignment/attempts", headers=headers)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "read_solutions"
    overview = client.get("/api/learn/lessons/maths-1/assignment", headers=headers).json()
    assert overview["can_start"] is False and overview["last_result"]["wrong_count"] == 7

    assert client.post(f"/api/learn/assignment-attempts/{attempt['id']}/solutions-seen", headers=headers).status_code == 200
    start(client, headers, "maths-1")


def test_from_the_fourth_failure_the_next_attempt_waits_or_needs_the_lesson(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    for _ in range(3):
        fail_once(client, headers, db_session, "maths-1")
    # After three failures there is still no wait.
    attempt = start(client, headers, "maths-1")
    submit(client, headers, db_session, attempt["id"], correct=0)
    client.post(f"/api/learn/assignment-attempts/{attempt['id']}/solutions-seen", headers=headers)

    # The 4th failure: wait 2 minutes...
    waiting = client.post("/api/learn/lessons/maths-1/assignment/attempts", headers=headers)
    assert waiting.status_code == 429
    assert waiting.json()["detail"]["code"] == "wait"
    assert 0 < waiting.json()["detail"]["seconds"] <= 120

    # ...or go back to the lesson.
    assert client.post("/api/learn/lessons/maths-1/opened", headers=headers).status_code == 200
    attempt = start(client, headers, "maths-1")
    submit(client, headers, db_session, attempt["id"], correct=0)
    client.post(f"/api/learn/assignment-attempts/{attempt['id']}/solutions-seen", headers=headers)
    assert client.post("/api/learn/lessons/maths-1/assignment/attempts", headers=headers).status_code == 429

    # Once 2 minutes have passed, it opens again. No daily cap.
    last = db_session.query(AssignmentAttempt).order_by(AssignmentAttempt.id.desc()).first()
    last.submitted_at = service.utcnow() - timedelta(minutes=2, seconds=1)
    db_session.commit()
    start(client, headers, "maths-1")


def test_stuck_after_three_failures(client, db_session):
    seed_course(db_session)
    headers, _ = pupil(client)
    watch(client, headers, "maths-1")
    for expected in (False, False, True):
        result = fail_once(client, headers, db_session, "maths-1")
        assert result["stuck"] is expected


def test_test_out_lets_a_pupil_pass_without_watching(client, db_session):
    seed_course(db_session, test_out=True)
    headers, user = pupil(client)
    overview = client.get("/api/learn/lessons/maths-1/assignment", headers=headers).json()
    assert overview["test_out"] is True and overview["can_start"] is True
    attempt = start(client, headers, "maths-1")
    assert attempt["test_out"] is True
    result = submit(client, headers, db_session, attempt["id"], correct=8)
    assert result["passed"] is True
    assert statuses(client, headers) == ["passed", "open", "locked"]
    # Test out still needs the lesson to be open.
    assert client.post("/api/learn/lessons/maths-3/assignment/attempts", headers=headers).status_code == 403


# --- school staff: class view and unlocks -------------------------------------------


def school_with_pupil(client, db_session, head_email="head@test.com", pupil_email="pupil@test.com"):
    head = register_user(client, email=head_email, level="shs")
    head_headers = {"Authorization": f"Bearer {head['token']}"}
    school = client.post("/api/school/create", json={"name": f"School {head_email}"}, headers=head_headers).json()["school"]
    pupil_headers, pupil_user = pupil(client, pupil_email)
    db_session.get(User, pupil_user["id"]).school_id = school["id"]
    db_session.commit()
    return head_headers, pupil_headers, pupil_user


def test_school_staff_see_stuck_pupils_and_unlock_the_next_lesson(client, db_session):
    seed_course(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)
    watch(client, pupil_headers, "maths-1")
    for _ in range(3):
        fail_once(client, pupil_headers, db_session, "maths-1")

    view = client.get("/api/school/class-progress", headers=head).json()
    row = next(p for p in view["pupils"] if p["id"] == pupil_user["id"])
    course = row["courses"][0]
    assert row["stuck_count"] == 1
    assert course["stuck"] == [
        {
            "id": "maths-1",
            "title": "Lesson 1",
            "failed_attempts": 3,
            "next": {"id": "maths-2", "title": "Lesson 2", "open": False, "unlock": None},
            "helped": False,
        }
    ]
    assert course["furthest_lesson"]["id"] == "maths-1"
    assert course["next_locked"] == {"id": "maths-2", "title": "Lesson 2"}
    assert course["lessons"][0]["best_score"] == 20

    # A reason is required.
    assert client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-2", "reason": ""}, headers=head).status_code == 422
    # Only the next locked lesson.
    assert client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-3", "reason": "Ready"}, headers=head).status_code == 400

    response = client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-2", "reason": "Knows this from class"}, headers=head)
    assert response.status_code == 200, response.text
    stored = db_session.query(LessonUnlock).one()
    assert (stored.user_id, stored.reason) == (pupil_user["id"], "Knows this from class")
    assert stored.unlocked_by_id is not None and stored.created_at is not None

    # Open, not passed: lesson 3 still waits for lesson 2.
    lessons = client.get("/api/learn/courses/maths", headers=pupil_headers).json()["lessons"]
    assert [lesson["status"] for lesson in lessons] == ["assignment_due", "unlocked", "locked"]
    assert lessons[1]["unlock"]["reason"] == "Knows this from class"
    assert client.get("/api/learn/lessons/maths-2", headers=pupil_headers).status_code == 200
    assert client.get("/api/learn/lessons/maths-3", headers=pupil_headers).status_code == 403
    assert client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-2", "reason": "Again"}, headers=head).status_code == 400

    # Still in the stuck list, now marked helped with the unlock, and not counted.
    view = client.get("/api/school/class-progress", headers=head).json()
    row = next(p for p in view["pupils"] if p["id"] == pupil_user["id"])
    stuck = row["courses"][0]["stuck"][0]
    assert row["stuck_count"] == 0
    assert stuck["helped"] is True and stuck["next"]["open"] is True
    assert stuck["next"]["unlock"]["reason"] == "Knows this from class"
    assert row["courses"][0]["next_locked"] == {"id": "maths-3", "title": "Lesson 3"}
    # One unlock at a time: lesson 3 can't be unlocked until lesson 2 is passed.
    response = client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-3", "reason": "Ready"}, headers=head)
    assert response.status_code == 400
    assert "pass it" in response.json()["detail"]

    history = client.get(f"/api/school/students/{pupil_user['id']}/assignment-history", headers=head).json()
    assert len(history["attempts"]) == 3
    assert history["unlocks"][0]["reason"] == "Knows this from class"
    assert history["unlocks"][0]["lesson"] == {"id": "maths-2", "title": "Lesson 2"}


def test_staff_from_another_school_cannot_unlock(client, db_session):
    seed_course(db_session)
    _, _, pupil_user = school_with_pupil(client, db_session)
    other_head, _, _ = school_with_pupil(client, db_session, head_email="other@test.com", pupil_email="p2@test.com")
    response = client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-2", "reason": "Ready for it"}, headers=other_head)
    assert response.status_code == 403
    assert client.get(f"/api/school/students/{pupil_user['id']}/assignment-history", headers=other_head).status_code == 403
    assert db_session.query(LessonUnlock).count() == 0
    view = client.get("/api/school/class-progress", headers=other_head).json()
    assert pupil_user["id"] not in [p["id"] for p in view["pupils"]]


def test_pupils_cannot_unlock(client, db_session):
    seed_course(db_session)
    headers, user = pupil(client)
    response = client.post(f"/api/school/students/{user['id']}/unlock", json={"lesson_id": "maths-2", "reason": "Please"}, headers=headers)
    assert response.status_code == 403


def test_a_platform_admin_can_unlock_any_pupil(client, db_session):
    seed_course(db_session)
    _, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    admin_headers, admin = pupil(client, "admin@test.com")
    db_session.get(User, admin["id"]).is_admin = True
    db_session.commit()
    response = client.post(f"/api/school/students/{pupil_user['id']}/unlock", json={"lesson_id": "maths-2", "reason": "Support ticket"}, headers=admin_headers)
    assert response.status_code == 200
    assert client.get("/api/learn/lessons/maths-2", headers=pupil_headers).status_code == 200


# --- the import ---------------------------------------------------------------------


def test_the_jhs_maths_pools_import_idempotently(db_session):
    from modules.assignments.importer import import_all

    course = Course(slug="jhs-mathematics", title="JHS Maths", level="jhs", country="GH")
    db_session.add(course)
    db_session.flush()
    db_session.add(Lesson(course_id=course.id, slug="jhs_math_stats_mean", title="Finding the Mean", order_index=0))
    db_session.commit()

    first = import_all(db_session)
    # The multiple choice questions; typed numbers come from 5 templates.
    assert first["added"] == 7 and first["lessons"] == ["jhs_math_stats_mean"]
    assert first["templates_added"] == 5
    assert "jhs_math_stats_mode" in first["missing_lessons"]
    row = db_session.query(AssignmentQuestion).filter(AssignmentQuestion.question_id == "jhs-math-mean-007").one()
    assert (row.type, row.review_status) == ("mcq", "pending_review")
    assert row.question == "What is the mean of 6, 1, 6, 6, 6?"

    second = import_all(db_session)
    assert (second["added"], second["updated"], second["unchanged"], second["templates_added"]) == (0, 0, 7, 0)


def test_the_import_never_overwrites_a_reviewed_question(db_session, tmp_path):
    import json

    from modules.assignments.importer import import_all

    course = Course(slug="c", title="C", level="jhs", country="GH")
    db_session.add(course)
    db_session.flush()
    db_session.add(Lesson(course_id=course.id, slug="l1", title="L1", order_index=0))
    db_session.commit()
    folder = tmp_path / "gh" / "c"
    folder.mkdir(parents=True)
    questions = [
        {"id": f"q{i}", "type": "numeric", "question": f"Type {i}", "answer": i, "tolerance": 0, "explanation": "e", "difficulty": "easy"}
        for i in range(3)
    ]
    path = folder / "l1.json"
    path.write_text(json.dumps({"lesson_slug": "l1", "review_status": "pending_review", "questions": questions}), encoding="utf-8")
    import_all(db_session, tmp_path)

    reviewed = db_session.query(AssignmentQuestion).filter(AssignmentQuestion.question_id == "q0").one()
    reviewed.question, reviewed.review_status, reviewed.reviewed_at = "Fixed by a teacher", "approved", service.utcnow()
    db_session.commit()

    questions[0]["question"] = questions[1]["question"] = "Changed in the file"
    path.write_text(json.dumps({"lesson_slug": "l1", "questions": questions[:2]}), encoding="utf-8")
    summary = import_all(db_session, tmp_path)
    assert (summary["kept_reviewed"], summary["updated"], summary["retired"]) == (1, 1, 1)
    by_id = {q.question_id: q for q in db_session.query(AssignmentQuestion).all()}
    assert by_id["q0"].question == "Fixed by a teacher" and by_id["q0"].review_status == "approved"
    assert by_id["q1"].question == "Changed in the file"
    assert by_id["q2"].review_status == "rejected"


# --- content tools ----------------------------------------------------------------


def reviewer(client, db_session, email, admin=False):
    headers, user = pupil(client, email)
    row = db_session.get(User, user["id"])
    row.is_contributor = True
    row.is_admin = admin
    db_session.commit()
    return headers


def test_coverage_lists_lessons_without_an_assignment(client, db_session):
    seed_course(db_session, with_questions=(0,))
    headers = reviewer(client, db_session, "t@test.com")
    report = client.get("/api/content/assignments/coverage", headers=headers).json()
    assert [row["slug"] for row in report["lessons_without_assignment"]] == ["maths-2", "maths-3"]
    assert report["courses"][0]["lessons"][0]["questions"]["approved"] == 36


def test_teachers_review_assignment_questions(client, db_session):
    _, lessons = seed_course(db_session, lessons=1, with_questions=(0,), status="pending_review", per_lesson=3)
    writer = reviewer(client, db_session, "w@test.com")
    checker = reviewer(client, db_session, "c@test.com")
    listing = client.get(f"/api/content/assignments/lessons/{lessons[0].id}/questions", headers=writer).json()
    assert len(listing["questions"]) == 3 and listing["questions"][0]["correct_index"] == 0

    edit = {"type": "numeric", "question": "Type 1, please", "answer": 1, "tolerance": 0, "explanation": "It is 1.", "difficulty": "easy"}
    assert client.put("/api/content/assignments/questions/maths-1-q001", json=edit, headers=writer).status_code == 200
    # Nobody approves their own work.
    own = client.post("/api/content/assignments/questions/maths-1-q001/review", json={"decision": "approve"}, headers=writer)
    assert own.status_code == 403
    approved = client.post("/api/content/assignments/questions/maths-1-q001/review", json={"decision": "approve"}, headers=checker)
    assert approved.json()["question"]["review_status"] == "approved"
    removed = client.post("/api/content/assignments/questions/maths-1-q002/review", json={"decision": "reject", "note": "Wrong"}, headers=checker)
    assert removed.json()["question"]["review_status"] == "rejected"

    bad = {**edit, "type": "mcq", "options": ["a", "a", "b", "c"], "correct_index": 0}
    assert client.put("/api/content/assignments/questions/maths-1-q000", json=bad, headers=writer).status_code == 400


def test_only_admins_turn_on_test_out_and_run_the_import(client, db_session):
    course, _ = seed_course(db_session)
    contributor = reviewer(client, db_session, "w@test.com")
    admin = reviewer(client, db_session, "a@test.com", admin=True)
    assert client.patch(f"/api/content/assignments/courses/{course.id}/test-out", json={"enabled": True}, headers=contributor).status_code == 403
    assert client.post("/api/content/assignments/import", headers=contributor).status_code == 403
    assert client.patch(f"/api/content/assignments/courses/{course.id}/test-out", json={"enabled": True}, headers=admin).json()["test_out_enabled"] is True
    assert client.post("/api/content/assignments/import", headers=admin).status_code == 200


# --- the AI tutor gets hints-only material ---------------------------------------


def test_tutor_grounding_for_an_assignment_question_has_no_answer(db_session):
    from modules.tutor.grounding import question_grounding

    seed_course(db_session, lessons=1, with_questions=(0,), per_lesson=3)
    text = question_grounding(db_session, "maths-1-q001", include_answer=True)
    assert "Type 1" in text and "Lesson 1" in text
    assert "It is 1" not in text and "Correct answer" not in text


# --- the migration ------------------------------------------------------------------


def test_the_migration_grandfathers_watched_lessons_and_rolls_back():
    """Runs this revision's upgrade and downgrade on a database shaped as it
    was before (CI also runs the whole chain on Postgres)."""
    import importlib.util
    from pathlib import Path

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, inspect, text

    path = next((Path(__file__).resolve().parents[1] / "alembic" / "versions").glob("b0c1d2e3f4a5_*.py"))
    spec = importlib.util.spec_from_file_location("migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE courses (id INTEGER PRIMARY KEY, slug VARCHAR(255))"))
        conn.execute(text("CREATE TABLE lessons (id INTEGER PRIMARY KEY, course_id INTEGER)"))
        conn.execute(text("CREATE TABLE lesson_progress (id INTEGER PRIMARY KEY, user_id INTEGER, lesson_id INTEGER, watched BOOLEAN NOT NULL, watched_at DATETIME)"))
        conn.execute(text("INSERT INTO lesson_progress (id, user_id, lesson_id, watched) VALUES (1, 1, 1, 1), (2, 1, 2, 0)"))

        migration.op = Operations(MigrationContext.configure(conn))
        migration.upgrade()
        rows = dict(conn.execute(text("SELECT id, grandfathered_pass FROM lesson_progress")).all())
        assert rows == {1: 1, 2: 0}
        assert {"assignment_questions", "assignment_attempts", "lesson_unlocks"} <= set(inspect(conn).get_table_names())

        migration.downgrade()
        assert "assignment_questions" not in inspect(conn).get_table_names()
        assert "grandfathered_pass" not in {c["name"] for c in inspect(conn).get_columns("lesson_progress")}


def test_class_progress_shows_last_active_and_downloads_the_score_table(client, db_session):
    seed_course(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)
    watch(client, pupil_headers, "maths-1")
    fail_once(client, pupil_headers, db_session, "maths-1")

    view = client.get("/api/school/class-progress", headers=head).json()
    row = next(p for p in view["pupils"] if p["id"] == pupil_user["id"])
    assert row["last_active"]

    response = client.get("/api/school/class-progress/export.csv?course=maths", headers=head)
    assert response.status_code == 200, response.text
    lines = response.text.strip().splitlines()
    assert lines[0].startswith("Pupil,Class,L1 Lesson 1,L2 Lesson 2,L3 Lesson 3")
    assert ",20,," in lines[1]
    # Pupils can't download it.
    assert client.get("/api/school/class-progress/export.csv?course=maths", headers=pupil_headers).status_code == 403


# --- issue #109, section 4: done before assignments is not a pass ---------------


def test_lessons_done_before_assignments_stay_open_but_are_counted_apart(client, db_session):
    _, lessons = seed_course(db_session)
    headers, user = pupil(client)
    client.post("/api/learn/courses/maths/enroll", headers=headers)
    db_session.add(LessonProgress(user_id=user["id"], lesson_id=lessons[0].id, watched=True, grandfathered_pass=True))
    db_session.commit()

    course = client.get("/api/learn/courses/maths", headers=headers).json()
    first = course["lessons"][0]
    assert (first["status"], first["counts_as_passed"], first["opened_before_assignments"]) == ("passed", False, True)
    assert course["lessons"][1]["open"] is True  # the access stays
    home = client.get("/api/dashboard/summary", headers=headers).json()["current_courses"][0]
    assert (home["lessons_passed"], home["lessons_opened_before_assignments"]) == (0, 1)

    # The assignment is still there to take; passing it counts the lesson.
    overview = client.get("/api/learn/lessons/maths-1/assignment", headers=headers).json()
    assert overview["opened_before_assignments"] is True and overview["can_start"] is True
    attempt = start(client, headers, "maths-1")
    submit(client, headers, db_session, attempt["id"], correct=9)
    home = client.get("/api/dashboard/summary", headers=headers).json()["current_courses"][0]
    assert (home["lessons_passed"], home["lessons_opened_before_assignments"]) == (1, 0)


def test_class_progress_and_the_spreadsheet_count_done_before_assignments_apart(client, db_session):
    _, lessons = seed_course(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)
    db_session.add(LessonProgress(user_id=pupil_user["id"], lesson_id=lessons[0].id, watched=True, grandfathered_pass=True))
    db_session.commit()

    view = client.get("/api/school/class-progress", headers=head).json()
    course = next(p for p in view["pupils"] if p["id"] == pupil_user["id"])["courses"][0]
    assert (course["lessons_passed"], course["lessons_opened_before_assignments"]) == (0, 1)
    assert course["lessons"][0]["opened_before_assignments"] is True

    lines = client.get("/api/school/class-progress/export.csv?course=maths", headers=head).text.strip().splitlines()
    assert lines[0].endswith("Lessons passed,Opened before assignments,Last active")
    assert ",done,,,0 of 3,1," in lines[1]
