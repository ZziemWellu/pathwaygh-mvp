"""Issue #109, section 5: teachers find stuck pupils from the School tab and
their Home page."""

from tests.test_assignments import fail_once, school_with_pupil, seed_course, watch


def test_stuck_pupils_are_counted_for_the_tab_and_home(client, db_session):
    seed_course(db_session)
    head, pupil_headers, _ = school_with_pupil(client, db_session)
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)
    watch(client, pupil_headers, "maths-1")

    assert client.get("/api/school/stuck-count", headers=head).json()["stuck_pupils"] == 0
    assert client.get("/api/dashboard/summary", headers=head).json()["stuck_pupils"] == 0

    for _ in range(3):
        fail_once(client, pupil_headers, db_session, "maths-1")

    assert client.get("/api/school/stuck-count", headers=head).json()["stuck_pupils"] == 1
    assert client.get("/api/dashboard/summary", headers=head).json()["stuck_pupils"] == 1


def test_pupils_get_no_stuck_count(client, db_session):
    seed_course(db_session)
    _, pupil_headers, _ = school_with_pupil(client, db_session)
    assert client.get("/api/school/stuck-count", headers=pupil_headers).status_code == 403
    assert client.get("/api/dashboard/summary", headers=pupil_headers).json()["stuck_pupils"] is None
