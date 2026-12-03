"""Read-only fields the redesigned screens show (issue #106): where to carry
on, how many lessons are passed, a lesson's place in its course, and this
week's real counts. None of them change what a pupil may do."""

from tests.test_assignments import fail_once, pupil, seed_course, start, submit, watch


def test_home_resumes_at_the_first_open_lesson_not_passed(client, db_session):
    headers, _ = pupil(client)
    seed_course(db_session)
    client.post("/api/learn/courses/maths/enroll", headers=headers)
    watch(client, headers, "maths-1")
    fail_once(client, headers, db_session, "maths-1")

    data = client.get("/api/dashboard/summary", headers=headers).json()
    resume = data["resume"]
    assert resume["lesson_id"] == "maths-1"
    assert resume["lesson_number"] == 1 and resume["lessons_total"] == 3
    assert resume["status"] == "assignment_due"
    assert resume["best_score"] == 20
    assert data["current_courses"][0]["lessons_passed"] == 0
    assert data["this_week"]["assignments_passed"] == 0


def test_passing_moves_home_on_and_counts_this_week(client, db_session):
    headers, _ = pupil(client)
    seed_course(db_session)
    client.post("/api/learn/courses/maths/enroll", headers=headers)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    result = submit(client, headers, db_session, attempt["id"], correct=10)
    assert result["next_lesson"]["number"] == 2

    data = client.get("/api/dashboard/summary", headers=headers).json()
    assert data["resume"]["lesson_id"] == "maths-2"
    assert data["current_courses"][0]["lessons_passed"] == 1
    assert data["this_week"]["assignments_passed"] == 1
    assert data["this_week"]["practice_questions"] == 0

    course = client.get("/api/learn/courses/maths", headers=headers).json()
    assert course["lessons_passed"] == 1
    assert course["pass_mark"] == 70


def test_lesson_says_where_it_sits_in_the_course(client, db_session):
    headers, _ = pupil(client)
    seed_course(db_session)
    client.post("/api/learn/courses/maths/enroll", headers=headers)
    lesson = client.get("/api/learn/lessons/maths-1", headers=headers).json()
    assert lesson["lesson_number"] == 1
    assert lesson["lessons_total"] == 3
    assert lesson["course_title"] == "Maths"


def test_no_enrolment_means_nothing_to_resume(client, auth_headers):
    headers, _ = auth_headers
    data = client.get("/api/dashboard/summary", headers=headers).json()
    assert data["resume"] is None
    assert data["this_week"] == {"since": data["this_week"]["since"], "assignments_passed": 0, "practice_questions": 0}
