"""The live JHS Core Mathematics lessons went live without a syllabus topic,
so unit gating did nothing for them (issue #109, section 2). The importer tags
them, and the admin lesson editor can set a topic."""

from models.course import Course, Lesson
from models.user import User
from modules.assignments.importer import import_all
from tests.test_admin import _admin_headers
from tests.test_assignments import school_with_pupil

LIVE_SLUGS = [
    "jhs_math_numbers_numerals",
    "jhs_math_algebra_add_subtract",
    "jhs_math_stats_intro",
    "jhs_math_stats_mode",
    "jhs_math_stats_mean",
    "jhs_math_stats_bar_graph",
]


def seed_live_course(db):
    course = Course(slug="jhs-mathematics", title="JHS Core Mathematics", level="jhs", country="GH")
    db.add(course)
    db.flush()
    for i, slug in enumerate(LIVE_SLUGS):
        db.add(Lesson(course_id=course.id, slug=slug, title=slug, lesson_type="video", order_index=i))
    # Not a stats lesson, even though "_" is a wildcard in SQL LIKE.
    db.add(Lesson(course_id=course.id, slug="jhs_math_statsXextra", title="x", lesson_type="video", order_index=99))
    db.commit()
    return course


def topics(db):
    return {slug: topic for slug, topic in db.query(Lesson.slug, Lesson.syllabus_topic).all()}


def test_the_importer_tags_untagged_live_lessons(db_session, tmp_path):
    seed_live_course(db_session)
    # A topic someone already set is kept.
    db_session.query(Lesson).filter(Lesson.slug == "jhs_math_stats_mode").one().syllabus_topic = "jhs3.maths.data.probability"
    db_session.commit()

    summary = import_all(db_session, data_dir=tmp_path)

    assert summary["topics_tagged"] == 5
    assert topics(db_session) == {
        "jhs_math_numbers_numerals": "jhs3.maths.number.number-numeration",
        "jhs_math_algebra_add_subtract": "jhs3.maths.algebra.expressions",
        "jhs_math_stats_intro": "jhs3.maths.data.averages",
        "jhs_math_stats_mode": "jhs3.maths.data.probability",
        "jhs_math_stats_mean": "jhs3.maths.data.averages",
        "jhs_math_stats_bar_graph": "jhs3.maths.data.averages",
        "jhs_math_statsXextra": None,
    }
    # Running it again changes nothing.
    assert import_all(db_session, data_dir=tmp_path)["topics_tagged"] == 0


def test_class_progress_then_offers_number_algebra_and_data_units(client, db_session, tmp_path):
    seed_live_course(db_session)
    import_all(db_session, data_dir=tmp_path)
    head, pupil_headers, pupil_user = school_with_pupil(client, db_session)
    db_session.get(User, pupil_user["id"]).grade = "JHS 2"
    db_session.commit()
    client.post("/api/learn/courses/jhs-mathematics/enroll", headers=pupil_headers)

    units = client.get("/api/school/class-progress", headers=head).json()["units"]["jhs-mathematics"]
    assert units == [
        {"id": "jhs3.maths.number", "name": "Number"},
        {"id": "jhs3.maths.algebra", "name": "Algebra"},
        {"id": "jhs3.maths.data", "name": "Handling Data"},
    ]
    # And each can be opened for a class.
    for unit in units:
        response = client.post(
            "/api/school/unit-openings",
            json={"grade": "JHS 2", "course_id": "jhs-mathematics", "unit_id": unit["id"]},
            headers=head,
        )
        assert response.status_code == 200, response.text


def test_the_admin_lesson_editor_sets_and_clears_a_syllabus_topic(client, db_session):
    headers = _admin_headers(client, db_session)
    course = seed_live_course(db_session)
    lesson = db_session.query(Lesson).filter(Lesson.slug == "jhs_math_stats_mean").one()
    url = f"/api/admin/lessons/{lesson.id}"
    base = {"course_id": course.id, "slug": lesson.slug, "title": "Finding the Mean"}

    response = client.put(url, json={**base, "syllabus_topic": "jhs3.maths.data.averages"}, headers=headers)
    assert response.status_code == 200 and response.json()["syllabus_topic"] == "jhs3.maths.data.averages"
    assert client.get(url, headers=headers).json()["syllabus_topic"] == "jhs3.maths.data.averages"

    # Saving without the field leaves it alone; an unknown topic is refused.
    assert client.put(url, json=base, headers=headers).json()["syllabus_topic"] == "jhs3.maths.data.averages"
    assert client.put(url, json={**base, "syllabus_topic": "jhs3.maths.made-up"}, headers=headers).status_code == 400

    response = client.put(url, json={**base, "syllabus_topic": ""}, headers=headers)
    assert response.json()["syllabus_topic"] is None
