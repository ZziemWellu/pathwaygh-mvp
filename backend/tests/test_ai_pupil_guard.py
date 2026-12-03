"""Pupils never reach the AI tutor while the provider is Gemini (issue #109,
section 3). Google's Gemini API terms don't allow services aimed at under-18s,
and free-tier inputs can be used by Google, so Gemini is for staff testing.
"""

import pytest

from models.user import User
from tests.conftest import allow_tutor, register_user, use_fake_ai

OFF = {"code": "tutor_off", "message": "The tutor isn't switched on yet."}


def account(client, db_session, email, **flags):
    data = register_user(client, email=email)
    user = db_session.get(User, data["user"]["id"])
    for name, value in flags.items():
        setattr(user, name, value)
    user.ai_consent = True
    db_session.commit()
    return {"Authorization": f"Bearer {data['token']}"}, data["user"]


def test_a_pupil_gets_403_and_gemini_is_never_called(client, db_session, monkeypatch):
    fake = use_fake_ai(monkeypatch, "gemini")
    headers, user = account(client, db_session, "pupil@test.com")
    allow_tutor(db_session, user["id"])

    status = client.get("/api/tutor/status", headers=headers).json()
    assert (status["available"], status["reason"], status["message"]) == (False, "tutor_off", OFF["message"])
    response = client.post("/api/tutor/chat", json={"message": "How do I find the mean?"}, headers=headers)
    assert response.status_code == 403
    assert response.json()["detail"] == OFF
    bonus = client.post("/api/ai-questions/generate", json={"difficulty": "easy"}, headers=headers)
    assert bonus.status_code == 403
    assert client.get("/api/ai-questions/status", headers=headers).json()["available"] is False
    assert fake.calls == []


@pytest.mark.parametrize("flag", ["is_admin", "is_school_admin", "is_contributor"])
def test_staff_can_still_test_it_on_gemini(client, db_session, monkeypatch, flag):
    fake = use_fake_ai(monkeypatch, "gemini")
    headers, _ = account(client, db_session, f"{flag}@test.com", **{flag: True})
    assert client.get("/api/tutor/status", headers=headers).json()["available"] is True
    response = client.post("/api/tutor/chat", json={"message": "How do I find the mean?"}, headers=headers)
    assert response.status_code == 200, response.text
    assert len(fake.calls) == 1


def test_pupils_get_the_tutor_on_another_provider(client, db_session, monkeypatch):
    use_fake_ai(monkeypatch, "anthropic")
    headers, user = account(client, db_session, "pupil@test.com")
    allow_tutor(db_session, user["id"])
    assert client.get("/api/tutor/status", headers=headers).json()["available"] is True
    assert client.post("/api/tutor/chat", json={"message": "How do I find the mean?"}, headers=headers).status_code == 200


def test_gemini_is_the_default_so_pupils_are_closed_by_default(client, db_session, monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    headers, _ = account(client, db_session, "pupil@test.com")
    assert client.get("/api/tutor/status", headers=headers).json()["reason"] == "tutor_off"
