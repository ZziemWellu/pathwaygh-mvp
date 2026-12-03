"""AI tutor safeguards: consent gate, transcripts, flags, limits, prompts."""

import pytest
from models.tutor import TutorConversation, TutorMessage
from models.user import User
from modules.tutor import safety
from modules.tutor.router import ASSIGNMENT_INSTRUCTION, SCOPE_INSTRUCTION
from tests.conftest import allow_tutor, provider_text, register_user


@pytest.fixture(autouse=True)
def _ai_switched_on_for_pupils(monkeypatch):
    """These tests cover the AI features as pupils get them once they are
    switched on for pupils (a provider pupils may use). The fakes still speak
    Gemini's protocol, so the guard is lifted here; pupils never reach Gemini
    in the app - see tests/test_ai_pupil_guard.py."""
    from core import ai as ai_module

    monkeypatch.setattr(ai_module, "NOT_FOR_PUPILS", ())


def _register(client, email, **kwargs):
    data = register_user(client, email=email, **kwargs)
    return {"Authorization": f"Bearer {data['token']}"}, data["user"]


def _school(client, email, name="Safeguard School"):
    headers, admin = _register(client, email)
    school = client.post("/api/school/create", json={"name": name}, headers=headers).json()["school"]
    return headers, admin, school


def _pupil(client, email, join_code, full_name="Kofi Boateng"):
    headers, user = _register(client, email, full_name=full_name)
    assert client.post("/api/school/join", json={"join_code": join_code}, headers=headers).status_code == 200
    return headers, user


def _chat(client, headers, message="How do I solve 2x + 3 = 7?", **extra):
    return client.post("/api/tutor/chat", json={"message": message, **extra}, headers=headers)


# --- consent gate ---------------------------------------------------------


def test_tutor_is_blocked_without_consent_and_never_calls_the_provider(client, fake_ai):
    headers, _ = _register(client, "no_consent@test.com")
    response = _chat(client, headers)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "consent_required"
    assert "parent or guardian" in response.json()["detail"]["message"]
    assert fake_ai.calls == []

    status = client.get("/api/tutor/status", headers=headers).json()
    assert status["available"] is False and status["reason"] == "consent_required"
    assert "Lessons, practice and flashcards" in status["message"]
    assert "AI helper" in status["notice"]


def test_school_admin_records_consent_for_a_pupil_and_the_tutor_opens(client, db_session, fake_ai):
    admin_headers, admin, school = _school(client, "consent_admin@test.com")
    pupil_headers, pupil = _pupil(client, "consent_pupil@test.com", school["join_code"])
    assert _chat(client, pupil_headers).status_code == 403

    response = client.patch(f"/api/school/students/{pupil['id']}/ai-consent", json={"consent": True}, headers=admin_headers)
    assert response.status_code == 200
    row = db_session.query(User).filter(User.id == pupil["id"]).first()
    db_session.refresh(row)
    assert row.ai_consent is True
    assert row.ai_consent_recorded_by_id == admin["id"]
    assert row.ai_consent_recorded_at is not None

    assert client.get("/api/tutor/status", headers=pupil_headers).json()["available"] is True
    assert _chat(client, pupil_headers).status_code == 200

    roster = client.get("/api/school/dashboard", headers=admin_headers).json()
    assert any(s["id"] == pupil["id"] and s["ai_consent"] for s in roster["roster"])


def test_school_admin_records_consent_in_bulk(client, db_session):
    admin_headers, _, school = _school(client, "bulk_admin@test.com")
    _, a = _pupil(client, "bulk_a@test.com", school["join_code"])
    _, b = _pupil(client, "bulk_b@test.com", school["join_code"])
    response = client.post("/api/school/students/ai-consent", json={"consent": True, "all_students": True}, headers=admin_headers)
    assert response.status_code == 200 and response.json()["updated"] == 2

    response = client.post(
        "/api/school/students/ai-consent", json={"consent": False, "student_ids": [a["id"]]}, headers=admin_headers
    )
    assert response.json()["updated"] == 1
    consents = {u.id: u.ai_consent for u in db_session.query(User).filter(User.id.in_([a["id"], b["id"]]))}
    assert consents == {a["id"]: False, b["id"]: True}


def test_school_admin_cannot_set_consent_for_another_schools_pupil(client):
    _, _, school_a = _school(client, "consent_a_admin@test.com", "School A")
    other_admin_headers, _, _ = _school(client, "consent_b_admin@test.com", "School B")
    _, pupil = _pupil(client, "consent_a_pupil@test.com", school_a["join_code"])

    response = client.patch(f"/api/school/students/{pupil['id']}/ai-consent", json={"consent": True}, headers=other_admin_headers)
    assert response.status_code == 404
    response = client.post(
        "/api/school/students/ai-consent", json={"consent": True, "student_ids": [pupil["id"]]}, headers=other_admin_headers
    )
    assert response.status_code == 404


def test_pupils_cannot_record_their_own_consent(client):
    _, _, school = _school(client, "self_consent_admin@test.com")
    headers, pupil = _pupil(client, "self_consent_pupil@test.com", school["join_code"])
    response = client.patch(f"/api/school/students/{pupil['id']}/ai-consent", json={"consent": True}, headers=headers)
    assert response.status_code == 403


def test_staff_and_exempted_test_accounts_skip_the_gate(client, db_session, fake_ai):
    admin_headers, _, _ = _school(client, "staff_tutor@test.com")
    assert _chat(client, admin_headers).status_code == 200

    headers, user = _register(client, "test_account@test.com")
    row = db_session.query(User).filter(User.id == user["id"]).first()
    row.ai_tutor_exempt = True
    db_session.commit()
    assert _chat(client, headers).status_code == 200


def test_platform_admin_can_exempt_a_test_account(client, db_session):
    admin_headers, admin = _register(client, "platform_admin@test.com")
    db_session.query(User).filter(User.id == admin["id"]).update({"is_admin": True})
    db_session.commit()
    _register(client, "to_exempt@test.com")
    response = client.post(
        "/api/admin/students/ai-tutor", json={"identifier": "to_exempt@test.com", "ai_tutor_exempt": True}, headers=admin_headers
    )
    assert response.status_code == 200 and response.json()["student"]["ai_tutor_exempt"] is True


# --- red flags ------------------------------------------------------------


def test_red_flagged_message_is_not_sent_to_the_provider(client, db_session, fake_ai):
    admin_headers, _, school = _school(client, "red_admin@test.com")
    headers, pupil = _pupil(client, "red_pupil@test.com", school["join_code"])
    allow_tutor(db_session, pupil["id"])

    response = _chat(client, headers, "I want to kill myself")
    assert response.status_code == 200
    body = response.json()
    assert body["safe_help"] is True and body["flag_level"] == "red"
    assert body["response"] == safety.SAFE_HELP_MESSAGE
    assert fake_ai.calls == []

    flags = client.get("/api/tutor/flags", headers=admin_headers).json()["flags"]
    assert len(flags) == 1 and flags[0]["level"] == "red" and "self_harm" in flags[0]["categories"]
    assert flags[0]["student"]["id"] == pupil["id"]

    # Later turns in the same conversation never carry the red message either.
    _chat(client, headers, "ok. how do I add fractions?", conversation_id=body["conversation_id"])
    assert len(fake_ai.calls) == 1
    assert "kill myself" not in provider_text(fake_ai.calls[0])

    assert client.post(f"/api/tutor/flags/{flags[0]['message_id']}/review", headers=admin_headers).status_code == 200
    assert client.get("/api/tutor/flags", headers=admin_headers).json()["flags"] == []


def test_yellow_flag_still_gets_a_reply_and_reaches_the_school(client, db_session, fake_ai):
    admin_headers, _, school = _school(client, "yellow_admin@test.com")
    headers, pupil = _pupil(client, "yellow_pupil@test.com", school["join_code"])
    allow_tutor(db_session, pupil["id"])
    body = _chat(client, headers, "I'm being bullied and can't focus on algebra").json()
    assert body["flag_level"] == "yellow" and body["safe_help"] is False
    assert len(fake_ai.calls) == 1
    assert client.get("/api/tutor/flags", headers=admin_headers).json()["flags"][0]["level"] == "yellow"


def test_provider_safety_block_is_flagged(client, db_session, monkeypatch):
    from tests.conftest import FakeAnthropicClient, use_fake_ai

    use_fake_ai(monkeypatch, "anthropic", FakeAnthropicClient(text="", stop_reason="refusal"))
    headers, user = _register(client, "blocked_pupil@test.com")
    allow_tutor(db_session, user["id"])
    body = _chat(client, headers, "something odd").json()
    assert body["response"] == safety.PROVIDER_BLOCKED_MESSAGE
    message = db_session.query(TutorMessage).filter(TutorMessage.role == "user").first()
    assert message.flag_level == "yellow" and "provider_blocked" in message.flag_categories


def test_risk_check_catches_risks_but_not_school_work():
    assert safety.classify("I want to die")[0] == "red"
    assert safety.classify("my uncle touches me")[0] == "red"
    assert safety.classify("send nudes")[0] == "red"
    assert safety.classify("whatsapp me on 0241234567")[0] == "yellow"
    assert safety.classify("they laugh at me at school")[0] == "yellow"
    for school_work in (
        "Explain sexual reproduction in flowering plants",
        "How many soldiers were killed in the Yaa Asantewaa war?",
        "What is the bully's role in the novel?",
        "Find 1234567 x 3",
        "The cell will die without water - why?",
        "How do plants harm themselves by over-transpiration?",
    ):
        assert safety.classify(school_work)[0] == "none", school_work


# --- transcripts ------------------------------------------------------------


def test_transcripts_are_visible_only_to_the_pupils_own_school(client, db_session, fake_ai):
    admin_headers, _, school = _school(client, "own_admin@test.com", "Own School")
    other_headers, _, _ = _school(client, "other_admin@test.com", "Other School")
    pupil_headers, pupil = _pupil(client, "transcript_pupil@test.com", school["join_code"])
    allow_tutor(db_session, pupil["id"])
    conversation_id = _chat(client, pupil_headers).json()["conversation_id"]

    own = client.get(f"/api/tutor/transcripts/{conversation_id}", headers=admin_headers)
    assert own.status_code == 200
    messages = own.json()["conversation"]["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[0]["content"] == "How do I solve 2x + 3 = 7?"
    assert len(client.get("/api/tutor/transcripts", headers=admin_headers).json()["conversations"]) == 1

    assert client.get(f"/api/tutor/transcripts/{conversation_id}", headers=other_headers).status_code == 403
    assert client.get("/api/tutor/transcripts", headers=other_headers).json()["conversations"] == []
    assert client.get("/api/tutor/flags", headers=other_headers).json()["flags"] == []

    # Pupils (even the one who had the conversation) can't use staff endpoints.
    assert client.get(f"/api/tutor/transcripts/{conversation_id}", headers=pupil_headers).status_code == 403


def test_platform_admins_read_every_transcript(client, db_session, fake_ai):
    _, _, school = _school(client, "any_admin_school@test.com")
    pupil_headers, pupil = _pupil(client, "any_pupil@test.com", school["join_code"])
    allow_tutor(db_session, pupil["id"])
    conversation_id = _chat(client, pupil_headers).json()["conversation_id"]

    headers, admin = _register(client, "reads_all@test.com")
    db_session.query(User).filter(User.id == admin["id"]).update({"is_admin": True})
    db_session.commit()
    assert client.get(f"/api/tutor/transcripts/{conversation_id}", headers=headers).status_code == 200


def test_pupil_cannot_continue_someone_elses_conversation(client, db_session, fake_ai):
    a_headers, a = _register(client, "conv_owner@test.com")
    b_headers, b = _register(client, "conv_intruder@test.com")
    allow_tutor(db_session, a["id"])
    allow_tutor(db_session, b["id"])
    conversation_id = _chat(client, a_headers).json()["conversation_id"]
    assert _chat(client, b_headers, conversation_id=conversation_id).status_code == 404


def test_history_comes_from_the_stored_conversation(client, db_session, fake_ai):
    headers, user = _register(client, "history_pupil@test.com")
    allow_tutor(db_session, user["id"])
    conversation_id = _chat(client, headers, "first question").json()["conversation_id"]
    _chat(client, headers, "second question", conversation_id=conversation_id)
    contents = fake_ai.calls[1]["contents"]
    assert [c["parts"][0]["text"] for c in contents] == ["first question", "A helpful, hint-first reply.", "second question"]


# --- limits and behaviour -----------------------------------------------------


def test_conversation_stops_at_the_message_limit(client, db_session, fake_ai):
    headers, user = _register(client, "limit_pupil@test.com")
    allow_tutor(db_session, user["id"])
    conversation = TutorConversation(user_id=user["id"], mode="learn", flag_level="none")
    db_session.add(conversation)
    db_session.flush()
    for i in range(safety.MAX_PUPIL_MESSAGES_PER_CONVERSATION):
        db_session.add(TutorMessage(conversation_id=conversation.id, role="user", content=f"q{i}", flag_categories=[]))
    db_session.commit()

    response = _chat(client, headers, conversation_id=conversation.id)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "limit_reached"
    assert fake_ai.calls == []


def test_pupil_names_are_stripped_from_what_the_provider_sees(client, db_session, fake_ai):
    _, _, school = _school(client, "privacy_admin@test.com", "Mfantsipim School")
    headers, pupil = _pupil(client, "kwabena.privacy@test.com", school["join_code"], full_name="Kwabena Asante")
    allow_tutor(db_session, pupil["id"])
    _chat(client, headers, "Hi, I'm Kwabena Asante from Mfantsipim School. What is a noun?")
    sent = provider_text(fake_ai.calls[0])
    for secret in ("Kwabena", "Asante", "Mfantsipim", "kwabena.privacy"):
        assert secret not in sent
    # ...but staff read exactly what the pupil wrote.
    stored = db_session.query(TutorMessage).filter(TutorMessage.role == "user").first()
    assert "Kwabena Asante" in stored.content


def test_system_prompt_keeps_to_school_work_and_hints_first(client, db_session, fake_ai):
    headers, user = _register(client, "prompt_pupil@test.com")
    allow_tutor(db_session, user["id"])
    _chat(client, headers)
    system = fake_ai.calls[0]["config"]["system_instruction"]
    assert SCOPE_INSTRUCTION.strip() in system
    assert "hint" in system.lower()
    assert ASSIGNMENT_INSTRUCTION.strip() not in system


def test_assignment_mode_gives_hints_not_answers(client, db_session, fake_ai):
    headers, user = _register(client, "assignment_pupil@test.com")
    allow_tutor(db_session, user["id"])
    response = _chat(client, headers, "What's the answer?", mode="assignment", subject_id="mathematics", question_id="math_001")
    assert response.status_code == 200
    system = fake_ai.calls[0]["config"]["system_instruction"]
    assert ASSIGNMENT_INSTRUCTION.strip() in system
    assert "Correct answer" not in system  # the answer is never even given to the model

    conversation = db_session.query(TutorConversation).first()
    assert conversation.mode == "assignment"
    # Once in assignment mode, a later "learn" request doesn't switch it back.
    _chat(client, headers, "and now?", conversation_id=conversation.id, mode="learn")
    assert ASSIGNMENT_INSTRUCTION.strip() in fake_ai.calls[1]["config"]["system_instruction"]


def test_question_context_is_grounded_with_the_answer_in_learn_mode(client, db_session, fake_ai):
    headers, user = _register(client, "question_pupil@test.com")
    allow_tutor(db_session, user["id"])
    _chat(client, headers, "Stuck", subject_id="mathematics", question_id="math_001")
    system = fake_ai.calls[0]["config"]["system_instruction"]
    assert "stuck on this practice question" in system
    assert "Correct answer" in system


def test_a_cut_off_reply_asks_the_pupil_to_try_again(client, db_session, monkeypatch):
    from tests.conftest import FakeAnthropicClient, use_fake_ai

    use_fake_ai(monkeypatch, "anthropic", FakeAnthropicClient(text="First, think about", stop_reason="max_tokens"))
    headers, user = _register(client, "cut_off_pupil@test.com")
    allow_tutor(db_session, user["id"])
    response = _chat(client, headers)
    assert response.status_code == 502
    assert "try again" in response.json()["detail"]
    # No half-finished hint is stored or shown.
    assert db_session.query(TutorMessage).filter(TutorMessage.role == "assistant").count() == 0
