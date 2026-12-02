"""core/ai.py: one switch between Gemini and Claude, with personal details
stripped before anything reaches either provider. Both providers are mocked."""

import pytest
from pydantic import BaseModel

from core import ai
from tests.conftest import FakeAnthropicClient, FakeGeminiClient, FakeGeminiResponse, provider_text, use_fake_ai


class _Answer(BaseModel):
    value: str


def _conversation():
    return [ai.ChatMessage("user", "What is 2 + 2?"), ai.ChatMessage("assistant", "What do you think?"), ai.ChatMessage("user", "4?")]


def test_gemini_is_the_default_provider(monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.delenv("AI_MODEL", raising=False)
    assert ai.provider_name() == "gemini"
    assert ai.model_name() == ai.DEFAULT_MODELS["gemini"]


def test_ai_model_overrides_the_default(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    monkeypatch.setenv("AI_MODEL", "claude-haiku-5-5")
    assert ai.model_name() == "claude-haiku-5-5"


def test_not_configured_without_the_providers_key(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert ai.is_configured() is False
    with pytest.raises(ai.AINotConfigured):
        ai.chat("system", _conversation())


def test_unknown_provider_is_not_configured(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "somebody-else")
    assert ai.is_configured() is False


def test_gemini_chat(monkeypatch):
    fake = use_fake_ai(monkeypatch, "gemini")
    result = ai.chat("Be a tutor.", _conversation())
    assert result.text == "A helpful, hint-first reply." and not result.blocked
    call = fake.calls[0]
    assert call["model"] == ai.DEFAULT_MODELS["gemini"]
    assert call["config"]["system_instruction"] == "Be a tutor."
    assert [c["role"] for c in call["contents"]] == ["user", "model", "user"]


def test_anthropic_chat_is_a_settings_change_only(monkeypatch):
    fake = use_fake_ai(monkeypatch, "anthropic")
    result = ai.chat("Be a tutor.", _conversation())
    assert result.text == "A helpful, hint-first reply." and not result.blocked
    call = fake.calls[0]
    assert call["model"] == ai.DEFAULT_MODELS["anthropic"]
    assert call["system"] == "Be a tutor."
    assert [m["role"] for m in call["messages"]] == ["user", "assistant", "user"]
    assert call["messages"][-1]["content"] == "4?"


def test_anthropic_refusal_is_reported_as_blocked(monkeypatch):
    use_fake_ai(monkeypatch, "anthropic", FakeAnthropicClient(text="", stop_reason="refusal"))
    assert ai.chat("system", _conversation()).blocked is True


def test_gemini_safety_block_is_reported_as_blocked(monkeypatch):
    use_fake_ai(monkeypatch, "gemini", FakeGeminiClient(FakeGeminiResponse(text=None, blocked=True)))
    assert ai.chat("system", _conversation()).blocked is True


def test_provider_errors_become_ai_request_failed(monkeypatch):
    fake = use_fake_ai(monkeypatch, "gemini")

    def boom(**kwargs):
        raise RuntimeError("network down")

    fake.models.generate_content = boom
    with pytest.raises(ai.AIRequestFailed):
        ai.chat("system", _conversation())


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_generate_json_on_both_providers(monkeypatch, provider):
    fake = FakeAnthropicClient(parsed=_Answer(value="13")) if provider == "anthropic" else FakeGeminiClient(
        FakeGeminiResponse(parsed=_Answer(value="13"))
    )
    use_fake_ai(monkeypatch, provider, fake)
    assert ai.generate_json("Make a question", _Answer).value == "13"


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_personal_details_never_reach_the_provider(monkeypatch, provider):
    fake = use_fake_ai(monkeypatch, provider)
    user = type("U", (), {"full_name": "Ama Serwaa Mensah", "username": "ama.m", "email": "ama.mensah@example.com", "school": "Achimota"})()
    terms = ai.private_terms_for(user, "Wesley Girls High School")
    ai.chat(
        "Be a tutor.",
        [
            ai.ChatMessage("user", "Hi I'm Ama from Achimota, my email is ama.mensah@example.com"),
            ai.ChatMessage("assistant", "Hello Ama!"),
            ai.ChatMessage("user", "Call me on 024 123 4567, username ama.m. What is 1234567 x 3?"),
        ],
        private_terms=terms,
    )
    sent = provider_text(fake.calls[0])
    for secret in ("Ama", "Serwaa", "Mensah", "ama.m", "example.com", "Achimota", "Wesley", "024 123 4567"):
        assert secret not in sent, secret
    assert "1234567 x 3" in sent  # maths survives


def test_anthropic_gets_room_for_thinking(monkeypatch):
    fake = use_fake_ai(monkeypatch, "anthropic", FakeAnthropicClient(parsed=_Answer(value="1")))
    ai.chat("system", _conversation())
    ai.generate_json("Make a question", _Answer)
    assert fake.calls[0]["max_tokens"] == ai.CHAT_MAX_TOKENS == 8000
    assert fake.calls[1]["max_tokens"] == ai.JSON_MAX_TOKENS == 4000


def test_anthropic_reply_cut_off_at_max_tokens_is_a_failure(monkeypatch):
    use_fake_ai(monkeypatch, "anthropic", FakeAnthropicClient(text="First, think about", stop_reason="max_tokens"))
    with pytest.raises(ai.AITruncated):
        ai.chat("system", _conversation())


def test_anthropic_structured_reply_cut_off_is_a_failure(monkeypatch):
    use_fake_ai(monkeypatch, "anthropic", FakeAnthropicClient(stop_reason="max_tokens"))
    with pytest.raises(ai.AITruncated):
        ai.generate_json("Make a question", _Answer)
