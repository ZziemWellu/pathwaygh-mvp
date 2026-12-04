"""Demo schools (schools.is_demo) and scripts/seed_demo_school.py: demo users
see drafts, every country's content and the strip; real schools' pupils see
none of it; demo pupils never reach real data; the seed is idempotent."""

import importlib.util
from pathlib import Path

import pytest

from core.security import create_access_token
from models.assignment import AssignmentAttempt, AssignmentQuestion, LessonUnlock, UnitOpening
from models.course import Course, Lesson
from models.enrollment import Enrollment
from models.school import School
from models.user import User
from tests.conftest import register_user

BACKEND = Path(__file__).resolve().parents[1]


def _seed_module():
    spec = importlib.util.spec_from_file_location("seed_demo_school", BACKEND / "scripts" / "seed_demo_school.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.token_version or 0)}"}


@pytest.fixture()
def content(db_session):
    """A live JHS course with assignments on every lesson (syllabus topics
    from two units), a draft course, and a Nigerian course."""
    live = Course(slug="jhs-maths", title="JHS Core Mathematics", level="jhs", country="GH")
    draft = Course(slug="jhs3-maths", title="JHS 3 Mathematics (draft)", level="jhs", country="GH", review_status="pending_review")
    nigeria = Course(slug="ng-maths", title="Nigeria Mathematics", level="jhs", country="NG")
    db_session.add_all([live, draft, nigeria])
    db_session.flush()
    topics = ["jhs3.maths.number.number-numeration", "jhs3.maths.number.number-numeration", "jhs3.maths.data.averages", "jhs3.maths.data.averages"] + [None] * 4
    for i, topic in enumerate(topics):
        lesson = Lesson(course_id=live.id, slug=f"jhs-maths-{i + 1}", title=f"Lesson {i + 1}", lesson_type="text", content="x", order_index=i, syllabus_topic=topic)
        db_session.add(lesson)
        db_session.flush()
        db_session.add(AssignmentQuestion(
            question_id=f"q{i}", lesson_id=lesson.id, type="mcq", question="Pick yes.", options=["yes", "no", "a", "b"],
            correct_index=0, explanation="yes", difficulty="easy", order_index=0, review_status="approved",
        ))
    db_session.add(Lesson(course_id=draft.id, slug="jhs3-1", title="Sets", lesson_type="text", content="x", review_status="pending_review"))
    db_session.add(Lesson(course_id=nigeria.id, slug="ng-1", title="Ratio", lesson_type="text", content="x"))
    db_session.commit()
    return live


@pytest.fixture()
def demo(db_session, content):
    return _seed_module().seed(db_session, "demo-pass-123")


@pytest.mark.parametrize("switch", ["0", "1"])
def test_demo_users_see_drafts_every_country_and_the_strip(client, db_session, demo, monkeypatch, switch):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    for user in (demo["accounts"][0], demo["accounts"][1], demo["pupils"][0]):
        headers = _headers(user)
        assert client.get("/api/auth/me", headers=headers).json()["user"]["in_demo_school"] is True
        titles = [c["title"] for c in client.get("/api/learn/courses", headers=headers).json()]
        assert "JHS 3 Mathematics (draft)" in titles, (user.username, titles)
        assert "Nigeria Mathematics" in titles
        assert client.get("/api/learn/courses/jhs3-maths", headers=headers).status_code == 200
        assert client.get("/api/learn/courses/ng-maths", headers=headers).status_code == 200


@pytest.mark.parametrize("switch", ["0", "1"])
def test_a_real_schools_pupil_sees_no_drafts_and_no_strip(client, db_session, demo, monkeypatch, switch):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    head = register_user(client, email="head@real.com")
    client.post("/api/school/create", json={"name": "Real JHS"}, headers={"Authorization": f"Bearer {head['token']}"})
    pupil = register_user(client, email="pupil@real.com")
    pupil_headers = {"Authorization": f"Bearer {pupil['token']}"}
    real = db_session.query(School).filter(School.name == "Real JHS").one()
    db_session.query(User).filter(User.email == "pupil@real.com").update({User.school_id: real.id})
    db_session.commit()

    me = client.get("/api/auth/me", headers=pupil_headers).json()["user"]
    assert me["school_id"] == real.id and me["in_demo_school"] is False
    titles = [c["title"] for c in client.get("/api/learn/courses", headers=pupil_headers).json()]
    assert titles == ["JHS Core Mathematics"]
    assert client.get("/api/learn/courses/jhs3-maths", headers=pupil_headers).status_code == 404
    assert client.get("/api/learn/courses/ng-maths", headers=pupil_headers).status_code == 403


def test_nobody_joins_a_demo_school_with_its_code(client, demo):
    pupil = register_user(client, email="pupil@real.com")
    response = client.post("/api/school/join", json={"join_code": demo["school"].join_code}, headers={"Authorization": f"Bearer {pupil['token']}"})
    assert response.status_code == 404


def test_demo_pupils_stay_out_of_real_schools_and_digests(client, db_session, demo):
    from core.demo import real_users
    from modules.parent.digest import eligible_users_for_digest
    from modules.school.digest import eligible_admins_for_digest

    head = register_user(client, email="head@real.com")
    head_headers = {"Authorization": f"Bearer {head['token']}"}
    client.post("/api/school/create", json={"name": "Real JHS"}, headers=head_headers)
    roster = client.get("/api/school/dashboard", headers=head_headers).json()["roster"]
    assert [r["full_name"] for r in roster] == ["Test Student"]
    assert client.get("/api/school/class-progress", headers=head_headers).json()["pupils"] == []

    # Even with digests switched on, no demo account is ever messaged.
    for user in [*demo["pupils"], *demo["accounts"]]:
        user.guardian_phone = "+233240000000"
        user.guardian_whatsapp_opt_in = True
        user.phone = "+233240000001"
        user.school_digest_whatsapp_opt_in = True
    db_session.commit()
    demo_ids = {u.id for u in [*demo["pupils"], *demo["accounts"]]}
    assert not demo_ids & {u.id for u in eligible_users_for_digest(db_session)}
    assert not demo_ids & {u.id for u in eligible_admins_for_digest(db_session)}
    real = {u.id for u in db_session.query(User).filter(real_users()).all()}
    assert not demo_ids & real and real


def test_the_demo_school_looks_like_a_school_in_use(client, db_session, demo):
    school = demo["school"]
    assert school.is_demo and school.name == "Demo Academy"
    assert len(demo["accounts"]) == 3 and len(demo["pupils"]) == 25
    assert {p.grade for p in demo["pupils"]} == {"JHS 1", "JHS 2", "JHS 3"}
    assert all(("Sample" in p.full_name or "Example" in p.full_name or "Demo" in p.full_name) for p in demo["pupils"])
    assert demo["unlock"] is not None and demo["unit"] is not None

    admin_headers = _headers(demo["accounts"][0])
    progress = client.get("/api/school/class-progress", headers=admin_headers).json()
    assert len(progress["pupils"]) == 25
    assert sum(1 for p in progress["pupils"] if p["stuck_count"]) >= 3
    assert sum(c["lessons_passed"] for p in progress["pupils"] for c in p["courses"]) > 40
    assert len(progress["unit_openings"]) == 1
    home = client.get("/api/dashboard/summary", headers=admin_headers).json()
    assert home["stuck_pupils"] >= 3

    pupil_headers = _headers(demo["pupils"][0])
    pupil_home = client.get("/api/dashboard/summary", headers=pupil_headers).json()
    assert pupil_home["next_step"]["kind"] == "continue"
    assert client.get("/api/gamification/profile", headers=pupil_headers).json()["xp_points"] > 0
    login = client.post("/api/auth/login", json={"identifier": "demo.head", "password": "demo-pass-123"})
    assert login.status_code == 200 and login.json()["user"]["in_demo_school"] is True


def test_the_seed_runs_twice_without_duplicates(db_session, content):
    module = _seed_module()
    module.seed(db_session, "first-pass-1")

    def counts():
        return {
            "schools": db_session.query(School).count(),
            "users": db_session.query(User).count(),
            "enrolments": db_session.query(Enrollment).count(),
            "attempts": db_session.query(AssignmentAttempt).count(),
            "unlocks": db_session.query(LessonUnlock).count(),
            "openings": db_session.query(UnitOpening).count(),
        }

    first = counts()
    again = module.seed(db_session, "second-pass-2")
    assert counts() == first
    assert first["schools"] == 1 and first["users"] == 28 and first["unlocks"] == 1 and first["openings"] == 1
    # A second run sets the new password, so the printed logins work.
    from core.security import verify_password

    assert verify_password("second-pass-2", again["accounts"][0].password_hash)


def test_demo_pupils_get_draft_questions_with_the_switch_off(client, db_session, demo, monkeypatch):
    """Drafts switched off for the real pilot must not empty the demo's
    assignments: demo users always get draft questions and templates inside
    live courses; a real pupil gets none."""
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", "0")
    course = Course(slug="jhs-science", title="JHS Integrated Science", level="jhs", country="GH")
    db_session.add(course)
    db_session.flush()
    lesson = Lesson(course_id=course.id, slug="jhs-science-1", title="Cells", lesson_type="text", content="x", order_index=0)
    db_session.add(lesson)
    db_session.flush()
    db_session.add(AssignmentQuestion(
        question_id="science-draft-1", lesson_id=lesson.id, type="mcq", question="Which is a cell part?",
        options=["nucleus", "wheel", "roof", "pen"], correct_index=0, explanation="The nucleus.",
        difficulty="easy", order_index=0, review_status="pending_review",
    ))
    db_session.commit()

    demo_pupil = _headers(demo["pupils"][1])
    overview = client.get("/api/learn/lessons/jhs-science-1/assignment", headers=demo_pupil).json()
    assert overview["question_count"] == 1 and overview["has_assignment"] is True
    assert client.post("/api/learn/lessons/jhs-science-1/progress", json={"watched": True}, headers=demo_pupil).status_code == 200
    started = client.post("/api/learn/lessons/jhs-science-1/assignment/attempts", headers=demo_pupil)
    assert started.status_code == 200, started.text
    assert [q["question"] for q in started.json()["attempt"]["questions"]] == ["Which is a cell part?"]

    real = register_user(client, email="pupil@real.com")
    real_headers = {"Authorization": f"Bearer {real['token']}"}
    assert client.get("/api/learn/lessons/jhs-science-1/assignment", headers=real_headers).json()["question_count"] == 0


def test_demo_pupils_get_draft_practice_questions_with_the_switch_off(client, db_session, demo, monkeypatch):
    """The same rule for the practice bank: demo users always get draft
    practice questions; a real pupil gets them only with the switch on."""
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", "0")
    contributor = register_user(client, email="teacher@test.com")
    db_session.query(User).filter(User.email == "teacher@test.com").update({User.is_contributor: True})
    db_session.commit()
    created = client.post(
        "/api/content/questions",
        json={
            "subject_id": "english", "topic_id": "jhs_letters", "topic_name": "Letter writing",
            "syllabus_topic": "jhs3.english.writing.letter-writing",
            "question": "Which ending suits a letter to a friend?", "correct": "Your friend, Ama",
            "wrong": ["Yours faithfully, Ama", "To whom it may concern", "Dear Sir"],
            "explanation": "A letter to a friend has an informal ending.", "difficulty": "easy",
        },
        headers={"Authorization": f"Bearer {contributor['token']}"},
    )
    assert created.status_code == 200, created.text

    def topics(headers):
        subjects = client.get("/api/practice/subjects", headers=headers).json()["subjects"]
        return {t["id"] for s in subjects for t in s["topics"]}

    demo_pupil = _headers(demo["pupils"][2])
    assert "jhs_letters" in topics(demo_pupil)
    quiz = client.post("/api/practice/quiz/start", json={"subject_id": "english", "topic": "jhs_letters", "question_count": 5}, headers=demo_pupil)
    assert quiz.status_code == 200, quiz.text
    assert [q["question"] for q in quiz.json()["questions"]] == ["Which ending suits a letter to a friend?"]
    assert quiz.json()["questions"][0]["review_status"] == "pending_review"  # the page says no teacher has checked it

    real = register_user(client, email="pupil@real.com")
    real_headers = {"Authorization": f"Bearer {real['token']}"}
    assert "jhs_letters" not in topics(real_headers)
    assert client.post("/api/practice/quiz/start", json={"subject_id": "english", "topic": "jhs_letters"}, headers=real_headers).status_code == 404
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", "1")
    assert "jhs_letters" in topics(real_headers)
