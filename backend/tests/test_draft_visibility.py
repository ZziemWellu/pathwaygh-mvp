"""Who sees a whole draft course or lesson (core/drafts.py): admins and
contributors only. Signed-out visitors and pupils never do, whatever
SERVE_DRAFT_QUESTIONS says; the switch only serves draft questions and
templates inside live courses."""

import pytest

from models.assignment import AssignmentQuestion
from models.course import Course, Lesson
from models.user import User
from tests.conftest import register_user


def _headers(data):
    return {"Authorization": f"Bearer {data['token']}"}


def _user(client, db_session, email, **flags):
    data = register_user(client, email=email)
    if flags:
        db_session.query(User).filter(User.email == email).update(flags)
        db_session.commit()
    return _headers(data)


@pytest.fixture()
def courses(db_session):
    """A live course with one draft lesson and one draft question, and a
    whole draft course titled the way the imported ones are."""
    live = Course(slug="live-maths", title="JHS Core Mathematics", level="jhs", country="GH")
    draft = Course(slug="jhs3-maths", title="JHS 3 Mathematics (draft)", level="jhs", country="GH", review_status="pending_review")
    db_session.add_all([live, draft])
    db_session.flush()
    first = Lesson(course_id=live.id, slug="live-1", title="Ratio", lesson_type="text", content="x", order_index=0)
    db_session.add(first)
    db_session.add(Lesson(course_id=live.id, slug="live-2", title="Draft lesson", lesson_type="text", content="x", order_index=1, review_status="pending_review"))
    db_session.add(Lesson(course_id=draft.id, slug="jhs3-1", title="Sets", lesson_type="text", content="x", order_index=0, review_status="pending_review"))
    db_session.flush()
    db_session.add(AssignmentQuestion(
        question_id="live-q1", lesson_id=first.id, type="mcq", question="Pick yes.", options=["yes", "no"],
        correct_index=0, explanation="yes", difficulty="easy", order_index=0, review_status="pending_review",
    ))
    db_session.commit()


def _viewers(client, db_session):
    return {
        "visitor": {},
        "pupil": _user(client, db_session, "pupil@test.com"),
        "admin": _user(client, db_session, "admin@test.com", is_admin=True),
        "contributor": _user(client, db_session, "teacher@test.com", is_contributor=True),
    }


SEES_DRAFTS = {"visitor": False, "pupil": False, "admin": True, "contributor": True}


@pytest.mark.parametrize("switch", ["0", "1"])
def test_only_reviewers_see_draft_courses_and_lessons(client, db_session, courses, monkeypatch, switch):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    for who, headers in _viewers(client, db_session).items():
        expected = SEES_DRAFTS[who]
        listed = client.get("/api/learn/courses", headers=headers).json()
        titles = [c["title"] for c in listed]
        assert ("JHS 3 Mathematics (draft)" in titles) is expected, (who, switch, titles)
        assert not any("(draft)" in t for t in titles) or expected
        assert (client.get("/api/learn/courses/jhs3-maths", headers=headers).status_code == 200) is expected, (who, switch)

        live = client.get("/api/learn/courses/live-maths", headers=headers).json()
        lesson_ids = [lesson["id"] for lesson in live["lessons"]]
        assert ("live-2" in lesson_ids) is expected, (who, switch, lesson_ids)
        assert live["lesson_count"] == (2 if expected else 1)


@pytest.mark.parametrize("switch", ["0", "1"])
def test_the_switch_still_serves_draft_questions_inside_live_courses(db_session, courses, monkeypatch, switch):
    from modules.assignments import service

    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    lesson = db_session.query(Lesson).filter(Lesson.slug == "live-1").one()
    served = [q.question_id for q in service.available_questions(db_session, lesson.id)]
    assert served == (["live-q1"] if switch == "1" else [])
