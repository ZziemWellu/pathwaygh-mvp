"""Issue #109, section 6: small fixes."""

from datetime import datetime, timedelta, timezone

from models.assignment import AssignmentAttempt
from models.quiz_attempt import QuizAttempt
from tests.test_assignments import pupil, school_with_pupil, seed_course, start, submit, watch


def test_class_progress_export_is_404_for_a_course_no_pupil_is_on(client, db_session):
    seed_course(db_session)
    head, pupil_headers, _ = school_with_pupil(client, db_session)
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)

    response = client.get("/api/school/class-progress/export.csv?course=no-such-course", headers=head)
    assert response.status_code == 404
    # A header-breaking value never reaches the filename: it finds no course.
    response = client.get('/api/school/class-progress/export.csv?course=maths"%0d%0aX-Evil:1', headers=head)
    assert response.status_code == 404


def test_class_progress_export_names_the_file_from_the_stored_slug(client, db_session):
    seed_course(db_session)
    head, pupil_headers, _ = school_with_pupil(client, db_session)
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)
    response = client.get("/api/school/class-progress/export.csv?course=maths&grade=Nobody", headers=head)
    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert '-maths-' in disposition and disposition.endswith('.csv"')
    # The class filter can leave no rows; the lesson columns are still there.
    assert response.text.splitlines()[0].startswith("Pupil,Class,L1 Lesson 1")


def test_this_week_counts_only_this_weeks_rows(client, db_session):
    headers, user = pupil(client)
    seed_course(db_session)
    client.post("/api/learn/courses/maths/enroll", headers=headers)
    watch(client, headers, "maths-1")
    attempt = start(client, headers, "maths-1")
    submit(client, headers, db_session, attempt["id"], correct=10)

    # A pass and a quiz from more than a week ago don't count.
    long_ago = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=8)
    old = db_session.get(AssignmentAttempt, attempt["id"])
    db_session.add(
        AssignmentAttempt(
            user_id=user["id"], lesson_id=old.lesson_id, question_ids=[], total_questions=10,
            score=100, passed=True, started_at=long_ago, submitted_at=long_ago,
        )
    )
    db_session.add(QuizAttempt(user_id=user["id"], quiz_id="old", score=80, total_questions=5, completed_at=long_ago))
    db_session.add(QuizAttempt(user_id=user["id"], quiz_id="new", score=60, total_questions=7))
    db_session.commit()

    week = client.get("/api/dashboard/summary", headers=headers).json()["this_week"]
    assert week["assignments_passed"] == 1
    assert week["practice_questions"] == 7

