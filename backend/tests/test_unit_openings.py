"""Units, and opening a unit for a whole class (issue #109, section 2).

Schemes of work in Ghana don't follow the course's lesson order: a class may
be on Statistics this week without having passed Algebra. A school admin can
open a unit for a class. Its first lesson then opens for those pupils; inside
the unit each lesson still needs the one before it passed. By default nothing
changes.
"""

from models.assignment import UnitOpening
from models.course import Lesson
from models.user import User
from tests.test_assignments import pupil, school_with_pupil, seed_course, start, statuses, submit, watch

NUMBER = "jhs3.maths.number.ratio-proportion"
DATA = "jhs3.maths.data.averages"
DATA_UNIT = "jhs3.maths.data"


def seed_units(db):
    _, lessons = seed_course(db, lessons=4, with_questions=(0, 1, 2, 3))
    for lesson, topic in zip(lessons, (NUMBER, NUMBER, DATA, DATA), strict=True):
        lesson.syllabus_topic = topic
    db.commit()
    return lessons


def in_class(db, user, grade):
    db.get(User, user["id"]).grade = grade
    db.commit()


def test_by_default_the_course_order_still_gates(client, db_session):
    seed_units(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    in_class(db_session, pupil_user, "JHS 2")
    assert statuses(client, pupil_headers) == ["open", "locked", "locked", "locked"]
    lessons = client.get("/api/learn/courses/maths", headers=pupil_headers).json()["lessons"]
    assert [lesson["unit"]["name"] for lesson in lessons] == ["Number", "Number", "Handling Data", "Handling Data"]


def test_opening_a_unit_opens_its_first_lesson_for_that_class_only(client, db_session):
    seed_units(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    in_class(db_session, pupil_user, "JHS 2")
    other_headers, other_user = pupil(client, "jhs3@test.com")
    in_class(db_session, other_user, "JHS 3")
    db_session.get(User, other_user["id"]).school_id = db_session.get(User, pupil_user["id"]).school_id
    db_session.commit()
    # Same class name at another school: not affected.
    _, far_headers, far_user = school_with_pupil(client, db_session, head_email="h2@test.com", pupil_email="far@test.com")
    in_class(db_session, far_user, "JHS 2")

    response = client.post("/api/school/unit-openings", json={"grade": "JHS 2", "course_id": "maths", "unit_id": DATA_UNIT}, headers=head)
    assert response.status_code == 200, response.text
    opening = response.json()["opening"]
    assert opening["unit"] == {"id": DATA_UNIT, "name": "Handling Data"} and opening["grade"] == "JHS 2"
    stored = db_session.query(UnitOpening).one()
    assert stored.opened_by_id is not None and stored.created_at is not None

    # Inside the unit, the gate still runs: lesson 4 waits for lesson 3.
    assert statuses(client, pupil_headers) == ["open", "locked", "open", "locked"]
    lessons = client.get("/api/learn/courses/maths", headers=pupil_headers).json()["lessons"]
    assert lessons[2]["unit_opening"]["by"] == "Test Student"
    assert lessons[3]["blocked_by"] == {"id": "maths-3", "title": "Lesson 3"}
    assert client.get("/api/learn/lessons/maths-3", headers=pupil_headers).status_code == 200
    assert client.get("/api/learn/lessons/maths-4", headers=pupil_headers).status_code == 403
    assert statuses(client, other_headers) == ["open", "locked", "locked", "locked"]
    assert statuses(client, far_headers) == ["open", "locked", "locked", "locked"]

    # Passing lesson 3 opens lesson 4.
    watch(client, pupil_headers, "maths-3")
    attempt = start(client, pupil_headers, "maths-3")
    submit(client, pupil_headers, db_session, attempt["id"], correct=8)
    assert statuses(client, pupil_headers) == ["open", "locked", "passed", "open"]


def test_class_progress_lists_the_open_units(client, db_session):
    seed_units(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    in_class(db_session, pupil_user, "JHS 2")
    client.post("/api/learn/courses/maths/enroll", headers=pupil_headers)
    client.post("/api/school/unit-openings", json={"grade": "JHS 2", "course_id": "maths", "unit_id": DATA_UNIT}, headers=head)
    view = client.get("/api/school/class-progress", headers=head).json()
    assert view["units"]["maths"] == [{"id": "jhs3.maths.number", "name": "Number"}, {"id": DATA_UNIT, "name": "Handling Data"}]
    [opening] = view["unit_openings"]
    assert (opening["grade"], opening["unit"]["name"], opening["course"]["id"]) == ("JHS 2", "Handling Data", "maths")
    assert opening["by"] and opening["at"]
    row = next(p for p in view["pupils"] if p["id"] == pupil_user["id"])
    assert [lesson["status"] for lesson in row["courses"][0]["lessons"]] == ["open", "locked", "open", "locked"]


def test_opening_a_unit_is_checked(client, db_session):
    seed_units(db_session)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    in_class(db_session, pupil_user, "JHS 2")
    body = {"grade": "JHS 2", "course_id": "maths", "unit_id": DATA_UNIT}
    assert client.post("/api/school/unit-openings", json={**body, "unit_id": "jhs3.maths.algebra"}, headers=head).status_code == 404
    assert client.post("/api/school/unit-openings", json={**body, "course_id": "nope"}, headers=head).status_code == 404
    assert client.post("/api/school/unit-openings", json={**body, "grade": "JHS 1"}, headers=head).status_code == 400
    assert client.post("/api/school/unit-openings", json=body, headers=pupil_headers).status_code == 403
    first = client.post("/api/school/unit-openings", json=body, headers=head)
    assert first.status_code == 200
    assert client.post("/api/school/unit-openings", json=body, headers=head).status_code == 400

    # Another school can't close it; this school can, and the record stays.
    other_head, _, _ = school_with_pupil(client, db_session, head_email="h2@test.com", pupil_email="p2@test.com")
    opening_id = first.json()["opening"]["id"]
    assert client.delete(f"/api/school/unit-openings/{opening_id}", headers=other_head).status_code == 404
    assert client.delete(f"/api/school/unit-openings/{opening_id}", headers=head).status_code == 200
    assert statuses(client, pupil_headers) == ["open", "locked", "locked", "locked"]
    assert db_session.query(UnitOpening).one().closed_at is not None


def test_lessons_without_a_unit_gate_as_before(client, db_session):
    _, lessons = seed_course(db_session, lessons=3)
    assert all(lesson.syllabus_topic is None for lesson in db_session.query(Lesson).all())
    headers, _ = pupil(client)
    assert statuses(client, headers) == ["open", "locked", "locked"]
