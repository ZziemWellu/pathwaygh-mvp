"""The Nigeria JSS draft courses in the app (issue #116): their migration, the
assignment importer, what Learn shows a demo user and a real Nigerian pupil,
and Demo Academy Abuja (scripts/seed_demo_school.py)."""

import importlib.util
import json
from pathlib import Path

import pytest

from core.security import create_access_token, verify_password
from models.assignment import AssignmentAttempt, AssignmentQuestion, AssignmentTemplate, LessonUnlock, UnitOpening
from models.course import Course, Lesson
from models.enrollment import Enrollment
from models.school import School
from models.user import User
from modules.assignments.importer import DATA_DIR, import_all
from tests.conftest import register_user

BACKEND = Path(__file__).resolve().parents[1]
NG_COURSES = {"ng-jss-mathematics": 10, "ng-jss-english": 6, "ng-jss-basic-science": 6}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _migration():
    return _load("ng_drafts", next((BACKEND / "alembic" / "versions").glob("e3f4a5b6c7d8_*.py")))


def _seed_module():
    return _load("seed_demo_school", BACKEND / "scripts" / "seed_demo_school.py")


def _headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.token_version or 0)}"}


@pytest.fixture()
def ng_content(db_session):
    """A live Ghana JHS course, then the Nigeria drafts loaded as on a deploy:
    the migration, then the assignment importer."""
    ghana = Course(slug="jhs-maths", title="JHS Core Mathematics", level="jhs", country="GH")
    db_session.add(ghana)
    db_session.flush()
    db_session.add(Lesson(course_id=ghana.id, slug="jhs-maths-1", title="Numbers", lesson_type="text", content="x", order_index=0))
    db_session.commit()
    _migration().load(db_session.connection())
    db_session.commit()
    summary = import_all(db_session)
    return summary


def test_the_migration_loads_three_draft_nigerian_courses(db_session, ng_content):
    for slug, count in NG_COURSES.items():
        course = db_session.query(Course).filter(Course.slug == slug).one()
        assert course.country == "NG" and course.level == "jhs" and course.review_status == "pending_review"
        assert len(course.lessons) == count
        assert all(lesson.review_status == "pending_review" and lesson.syllabus_topic.startswith("ng.") for lesson in course.lessons)
    titles = {c.slug: c.title for c in db_session.query(Course).filter(Course.country == "NG")}
    assert titles == {"ng-jss-mathematics": "JSS Mathematics", "ng-jss-english": "JSS English Studies", "ng-jss-basic-science": "JSS Basic Science"}


def test_the_migration_is_additive_and_skips_existing_slugs(db_session):
    edited = Course(slug="ng-jss-english", title="English (edited by a teacher)", level="jhs", country="NG", review_status="approved")
    db_session.add(edited)
    db_session.commit()
    migration = _migration()
    migration.load(db_session.connection())
    migration.load(db_session.connection())
    db_session.commit()
    db_session.refresh(edited)
    assert edited.title == "English (edited by a teacher)" and edited.review_status == "approved" and edited.lessons == []
    assert db_session.query(Course).filter(Course.country == "NG").count() == 3
    assert db_session.query(Lesson).count() == NG_COURSES["ng-jss-mathematics"] + NG_COURSES["ng-jss-basic-science"]


def test_the_importer_loads_the_ng_pools_and_templates_as_drafts(db_session, ng_content):
    assert not any(slug.startswith("ng-") for slug in ng_content["missing_lessons"])
    ng_questions = db_session.query(AssignmentQuestion).filter(AssignmentQuestion.question_id.startswith("ng-jss-"))
    assert ng_questions.count() == sum(
        len(json.loads(p.read_text(encoding="utf-8"))["questions"]) for p in (DATA_DIR / "ng").glob("*/*.json")
    )
    assert {q.review_status for q in ng_questions} == {"pending_review"}
    ng_templates = db_session.query(AssignmentTemplate).filter(AssignmentTemplate.template_id.startswith("ng-jss-")).all()
    assert len(ng_templates) >= 40 and {t.review_status for t in ng_templates} == {"pending_review"}

    # A lesson whose topic was cleared gets it back on the next import.
    lesson = db_session.query(Lesson).filter(Lesson.slug == "ng-jss-english-vocabulary").one()
    lesson.syllabus_topic = None
    db_session.commit()
    again = import_all(db_session)
    assert again["added"] == 0 and again["templates_added"] == 0
    db_session.refresh(lesson)
    assert lesson.syllabus_topic == "ng.jss2.english.reading.word-meanings"


@pytest.mark.parametrize("switch", ["0", "1"])
def test_a_real_nigerian_pupil_still_gets_the_ghana_courses(client, db_session, ng_content, monkeypatch, switch):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    pupil = register_user(client, email="pupil@ngschool.com", country="NG")
    headers = {"Authorization": f"Bearer {pupil['token']}"}
    titles = [c["title"] for c in client.get("/api/learn/courses", headers=headers).json()]
    assert titles == ["JHS Core Mathematics"]
    for slug in NG_COURSES:
        assert client.get(f"/api/learn/courses/{slug}", headers=headers).status_code == 404
    assert client.get("/api/learn/lessons/ng-jss-maths-fractions/assignment", headers=headers).status_code == 404


@pytest.fixture()
def abuja(db_session, ng_content):
    return _seed_module().seed_abuja(db_session, "abuja-pass-123")


@pytest.mark.parametrize("switch", ["0", "1"])
def test_a_demo_user_sees_the_nigeria_courses_and_takes_an_assignment(client, db_session, abuja, monkeypatch, switch):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    new_pupil = next(p for p in abuja["pupils"] if p.full_name == "Ifeoma Demo")
    headers = _headers(new_pupil)
    titles = {c["title"] for c in client.get("/api/learn/courses", headers=headers).json()}
    assert {"JSS Mathematics", "JSS English Studies", "JSS Basic Science"} <= titles
    course = client.get("/api/learn/courses/ng-jss-mathematics", headers=headers)
    assert course.status_code == 200 and len(course.json()["lessons"]) == 10

    overview = client.get("/api/learn/lessons/ng-jss-maths-whole-numbers/assignment", headers=headers).json()
    assert overview["has_assignment"] is True and overview["question_count"] >= 12
    assert client.post("/api/learn/lessons/ng-jss-maths-whole-numbers/progress", json={"watched": True}, headers=headers).status_code == 200
    started = client.post("/api/learn/lessons/ng-jss-maths-whole-numbers/assignment/attempts", headers=headers)
    assert started.status_code == 200, started.text
    assert len(started.json()["attempt"]["questions"]) == 10


def test_demo_academy_abuja_looks_like_a_school_in_use(client, db_session, abuja):
    school = abuja["school"]
    assert school.is_demo and school.name == "Demo Academy Abuja" and school.country == "NG"
    assert abuja["course"].slug == "ng-jss-mathematics"
    assert len(abuja["accounts"]) == 2 and len(abuja["pupils"]) == 10
    assert {p.grade for p in abuja["pupils"]} == {"JSS 1", "JSS 2", "JSS 3"}
    assert {p.country for p in [*abuja["pupils"], *abuja["accounts"]]} == {"NG"}
    names = [p.full_name for p in abuja["pupils"]]
    assert {"Chidi Sample", "Aisha Example", "Tunde Demo", "Ngozi Sample"} <= set(names)
    assert all(n.endswith((" Sample", " Example", " Demo")) for n in names)
    assert abuja["unlock"] is not None
    assert abuja["unit"] is not None and abuja["unit"].grade == "JSS 2" and abuja["unit"].unit_id.startswith("ng.jss2.")

    admin_headers = _headers(abuja["accounts"][0])
    progress = client.get("/api/school/class-progress", headers=admin_headers).json()
    assert len(progress["pupils"]) == 10
    assert sum(1 for p in progress["pupils"] if p["stuck_count"]) >= 1
    assert sum(c["lessons_passed"] for p in progress["pupils"] for c in p["courses"]) >= 20
    assert len(progress["unit_openings"]) == 1
    login = client.post("/api/auth/login", json={"identifier": "demo.abuja.head", "password": "abuja-pass-123"})
    assert login.status_code == 200 and login.json()["user"]["in_demo_school"] is True


def test_both_demo_schools_seed_twice_without_duplicates(db_session, ng_content):
    module = _seed_module()
    module.seed(db_session, "first-pass-1")
    module.seed_abuja(db_session, "first-pass-1")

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
    module.seed(db_session, "second-pass-2")
    again = module.seed_abuja(db_session, "second-pass-2")
    assert counts() == first
    abuja_school = db_session.query(School).filter(School.name == "Demo Academy Abuja").one()
    assert db_session.query(User).filter(User.school_id == abuja_school.id).count() == 12
    assert db_session.query(UnitOpening).filter(UnitOpening.school_id == abuja_school.id).count() == 1
    assert verify_password("second-pass-2", again["accounts"][0].password_hash)


def test_abuja_without_the_course_makes_accounts_and_no_activity(db_session):
    made = _seed_module().seed_abuja(db_session, "pass-123")
    assert made["course"] is None and len(made["pupils"]) == 10
    assert db_session.query(AssignmentAttempt).count() == 0
