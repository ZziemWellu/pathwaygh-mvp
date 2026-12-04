"""GET /api/public/status: what is live, for the landing page's tags, and the
Ghana courses a pupil uses while their own country has none."""

import pytest

from models.course import Course, Lesson
from tests.conftest import register_user


@pytest.fixture(autouse=True)
def no_providers(monkeypatch):
    for name in ("AI_PROVIDER", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_FROM"):
        monkeypatch.delenv(name, raising=False)


def _course(db_session, slug, country="GH", status="published", lesson_status="published"):
    course = Course(slug=slug, title=slug, level="jhs", country=country, review_status=status)
    db_session.add(course)
    db_session.flush()
    db_session.add(Lesson(course_id=course.id, slug=f"{slug}-1", title="One", lesson_type="text", content="x", review_status=lesson_status))
    db_session.commit()


def _status(client):
    response = client.get("/api/public/status")
    assert response.status_code == 200
    return response.json()


def test_signed_out_visitors_get_the_status(client):
    body = _status(client)
    assert set(body) >= {"tutor_for_pupils", "whatsapp_summaries", "countries", "lesson_languages"}
    assert [c["code"] for c in body["countries"]] == ["GH", "NG", "SL", "LR", "GM"]


@pytest.mark.parametrize(
    "env, expected",
    [
        ({}, False),
        ({"GEMINI_API_KEY": "k"}, False),  # Gemini is never for pupils
        ({"AI_PROVIDER": "gemini", "GEMINI_API_KEY": "k"}, False),
        ({"AI_PROVIDER": "anthropic"}, False),  # no key
        ({"AI_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k"}, True),
    ],
)
def test_the_tutor_is_live_for_pupils_only_off_gemini_and_with_a_key(client, monkeypatch, env, expected):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert _status(client)["tutor_for_pupils"] is expected


def test_whatsapp_summaries_follow_the_sender(client, monkeypatch):
    assert _status(client)["whatsapp_summaries"] is False
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC1")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "t")
    assert _status(client)["whatsapp_summaries"] is False
    monkeypatch.setenv("TWILIO_WHATSAPP_FROM", "+233200000000")
    assert _status(client)["whatsapp_summaries"] is True


@pytest.mark.parametrize("switch", ["0", "1"])
def test_countries_count_only_what_pupils_can_see(client, db_session, monkeypatch, switch):
    monkeypatch.setenv("SERVE_DRAFT_QUESTIONS", switch)
    _course(db_session, "gh-live")
    _course(db_session, "gh-draft", status="pending_review", lesson_status="pending_review")
    _course(db_session, "ng-draft", country="NG", status="pending_review", lesson_status="pending_review")
    _course(db_session, "sl-empty", country="SL", lesson_status="pending_review")  # no lesson a pupil can open
    countries = {c["code"]: c for c in _status(client)["countries"]}
    assert countries["GH"]["courses"] == 1
    assert countries["NG"]["courses"] == 0
    assert countries["SL"]["courses"] == 0
    for code in ("NG", "SL", "LR", "GM"):
        assert countries[code]["practice_questions"] == 64
    assert countries["GH"]["practice_questions"] > 64


def test_lessons_are_in_english_for_now(client):
    assert _status(client)["lesson_languages"] == ["en"]


def test_a_pupil_in_a_country_without_courses_uses_the_ghana_courses(client, db_session):
    _course(db_session, "gh-live")
    pupil = register_user(client, email="ng@test.com", country="NG")
    headers = {"Authorization": f"Bearer {pupil['token']}"}
    assert [c["id"] for c in client.get("/api/learn/courses", headers=headers).json()] == ["gh-live"]
    assert client.get("/api/learn/courses/gh-live", headers=headers).status_code == 200
    assert client.get("/api/dashboard/summary", headers=headers).json()["next_step"]["course_id"] == "gh-live"

    # Once Nigeria has a course of its own, Nigerian pupils get that one.
    _course(db_session, "ng-live", country="NG")
    assert [c["id"] for c in client.get("/api/learn/courses", headers=headers).json()] == ["ng-live"]
    assert client.get("/api/learn/courses/gh-live", headers=headers).status_code == 403
