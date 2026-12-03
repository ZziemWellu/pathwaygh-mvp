"""
The one place the app talks to a large language model.

Every LLM call (the AI tutor, AI-drafted practice questions, anything added
later) goes through chat() or generate_json() here, so the provider is a
setting rather than a code change:

    AI_PROVIDER=gemini      (default) - needs GEMINI_API_KEY
    AI_PROVIDER=anthropic   - needs ANTHROPIC_API_KEY
    AI_MODEL=<model id>     optional; defaults per provider below

Pupils never reach Gemini (issue #109): Google's Gemini API terms don't allow
services aimed at under-18s, and free-tier inputs can be used by Google. While
AI_PROVIDER=gemini the tutor, its hints and AI practice questions are for
staff testing only; see closed_to_pupil().

Pupils' names, emails, usernames and school names must never reach the
provider. Callers pass them as `private_terms`; they are stripped from the
system prompt and every message here, together with any email address or
phone number, before anything leaves the server.
"""

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Iterable, List, Literal, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

Provider = Literal["gemini", "anthropic"]
PROVIDERS = ("gemini", "anthropic")

DEFAULT_MODELS = {
    "gemini": "gemini-3.6-flash",
    "anthropic": "claude-opus-5-5",
}

API_KEY_ENV = {"gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}

REDACTED = "[removed]"

T = TypeVar("T", bound=BaseModel)


class AINotConfigured(Exception):
    """No API key (or an unknown AI_PROVIDER) - callers answer 503."""


class AIRequestFailed(Exception):
    """The provider call itself failed - callers answer 502."""


class AITruncated(AIRequestFailed):
    """The reply hit max_tokens and was cut off. Callers treat it as a failed
    request ("please try again") rather than show a half-finished answer."""


# Output caps. On Claude, thinking is always on and its tokens count against
# max_tokens, so these are generous; replies are kept short by the prompt,
# not by the cap. On Gemini they are simply a ceiling.
CHAT_MAX_TOKENS = 8000
JSON_MAX_TOKENS = 4000


@dataclass
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass
class ChatResult:
    text: str
    # The provider's own safety system declined the request (Gemini's
    # prompt/candidate safety block, Claude's `refusal` stop reason). The
    # tutor treats this as a moderation signal, not an error.
    blocked: bool = False


# Providers pupils may not use, whatever else is set.
NOT_FOR_PUPILS = ("gemini",)
TUTOR_OFF_MESSAGE = "The tutor isn't switched on yet."


def is_staff(user) -> bool:
    """Platform admins, school staff and content reviewers: they may use any
    provider to test the AI features."""
    return bool(user is not None and (user.is_admin or user.is_school_admin or getattr(user, "is_contributor", False)))


def closed_to_pupil(user) -> bool:
    """True when this account is a pupil and the provider is one pupils may
    not use. Read on every request, so changing AI_PROVIDER takes effect at
    once."""
    name = (os.getenv("AI_PROVIDER") or "gemini").strip().lower()
    return name in NOT_FOR_PUPILS and not is_staff(user)


def tutor_open_to_pupils() -> bool:
    """Whether pupils can use the tutor at all: a provider pupils may use,
    with its key set. What the landing page's "Coming soon" tag follows."""
    name = (os.getenv("AI_PROVIDER") or "gemini").strip().lower()
    return name not in NOT_FOR_PUPILS and is_configured()


def provider_name() -> str:
    name = (os.getenv("AI_PROVIDER") or "gemini").strip().lower()
    if name not in PROVIDERS:
        raise AINotConfigured(f"Unknown AI_PROVIDER '{name}' - use one of: {', '.join(PROVIDERS)}")
    return name


def model_name() -> str:
    return (os.getenv("AI_MODEL") or "").strip() or DEFAULT_MODELS[provider_name()]


def is_configured() -> bool:
    try:
        return bool(os.getenv(API_KEY_ENV[provider_name()]))
    except AINotConfigured:
        return False


def not_configured_detail() -> str:
    try:
        return f"AI is not configured (missing {API_KEY_ENV[provider_name()]})"
    except AINotConfigured as e:
        return str(e)


# ---------------------------------------------------------------------------
# Personal details
# ---------------------------------------------------------------------------

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A run of digits and phone-like separators, counted as a phone number only
# with 9+ digits (a Ghanaian mobile is 10), so maths like "1234567 x 3" or a
# range like "1990-2026" survives.
_PHONE_CANDIDATE = re.compile(r"\+?\d[\d\s().-]{6,}\d")
MIN_PHONE_DIGITS = 9


def _redact_phone(match: re.Match) -> str:
    return REDACTED if sum(ch.isdigit() for ch in match.group()) >= MIN_PHONE_DIGITS else match.group()


def _term_pattern(term: str) -> Optional[re.Pattern]:
    term = term.strip()
    # Two-letter fragments ("Jo", "Ab") would mangle ordinary words.
    if len(term) < 3:
        return None
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)


def private_terms_for(user, school_name: Optional[str] = None) -> List[str]:
    """The identifying strings for one account: each part of the full name,
    the username, the email (and its local part), and the school's name -
    both the linked school and the self-reported profile text."""
    terms: List[str] = []
    full_name = (getattr(user, "full_name", None) or "").strip()
    if full_name:
        terms.append(full_name)
        terms.extend(full_name.split())
    for value in (getattr(user, "username", None), getattr(user, "email", None)):
        if value:
            terms.append(value)
            if "@" in value:
                terms.append(value.split("@", 1)[0])
    for value in (school_name, getattr(user, "school", None)):
        if value and value.strip():
            terms.append(value.strip())
    return terms


def redact(text: str, private_terms: Iterable[str] = ()) -> str:
    """Strips emails, phone numbers and the given private terms (longest
    first, so a full name goes before its parts)."""
    if not text:
        return text
    text = _EMAIL.sub(REDACTED, text)
    text = _PHONE_CANDIDATE.sub(_redact_phone, text)
    for term in sorted({t for t in private_terms if t}, key=len, reverse=True):
        pattern = _term_pattern(term)
        if pattern:
            text = pattern.sub(REDACTED, text)
    return text


# ---------------------------------------------------------------------------
# Provider clients (created lazily; tests replace these factories)
# ---------------------------------------------------------------------------

_clients: dict = {}


def _gemini_client():
    if "gemini" not in _clients:
        from google import genai

        _clients["gemini"] = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _clients["gemini"]


def _anthropic_client():
    if "anthropic" not in _clients:
        import anthropic

        _clients["anthropic"] = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _clients["anthropic"]


def _require_configured() -> str:
    provider = provider_name()
    if not os.getenv(API_KEY_ENV[provider]):
        raise AINotConfigured(not_configured_detail())
    return provider


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


def chat(
    system: str,
    messages: List[ChatMessage],
    *,
    private_terms: Iterable[str] = (),
    max_tokens: int = CHAT_MAX_TOKENS,
) -> ChatResult:
    """One assistant reply to a conversation. `messages` must end with the
    user's turn."""
    provider = _require_configured()
    terms = list(private_terms)
    # The system prompt is built by the server from non-identifying data
    # (country, level, language, curriculum material) and is not rewritten:
    # a pupil named "Grace" or "Student" must not mangle the instructions.
    # Everything the pupil or the model wrote is scrubbed.
    clean = [ChatMessage(m.role, redact(m.content, terms)) for m in messages]
    try:
        if provider == "anthropic":
            return _anthropic_chat(system, clean, max_tokens)
        return _gemini_chat(system, clean, max_tokens)
    except (AINotConfigured, AIRequestFailed):
        raise
    except Exception as e:
        raise AIRequestFailed(str(e)) from e


def _gemini_blocked(response) -> bool:
    feedback = getattr(response, "prompt_feedback", None)
    if feedback is not None and getattr(feedback, "block_reason", None):
        return True
    for candidate in getattr(response, "candidates", None) or []:
        reason = getattr(candidate, "finish_reason", None)
        if reason is not None and "SAFETY" in str(reason).upper():
            return True
    return False


def _gemini_chat(system: str, messages: List[ChatMessage], max_tokens: int) -> ChatResult:
    contents = [
        {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
        for m in messages
    ]
    response = _gemini_client().models.generate_content(
        model=model_name(),
        contents=contents,
        config={"system_instruction": system, "max_output_tokens": max_tokens},
    )
    if _gemini_blocked(response):
        return ChatResult(text="", blocked=True)
    return ChatResult(text=response.text or "")


def _anthropic_chat(system: str, messages: List[ChatMessage], max_tokens: int) -> ChatResult:
    response = _anthropic_client().messages.create(
        model=model_name(),
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": m.role, "content": m.content} for m in messages],
        # Short tutoring replies; low effort keeps them quick and cheap.
        output_config={"effort": "low"},
    )
    # A refusal is the provider's own safety decision. It is deliberately not
    # retried on another model: for pupils it is reported as a moderation
    # flag instead.
    if response.stop_reason == "refusal":
        return ChatResult(text="", blocked=True)
    if response.stop_reason == "max_tokens":
        raise AITruncated("The reply was cut off at max_tokens")
    text = "".join(block.text for block in response.content if block.type == "text")
    return ChatResult(text=text)


# ---------------------------------------------------------------------------
# Structured output
# ---------------------------------------------------------------------------


def generate_json(
    prompt: str,
    schema: Type[T],
    *,
    private_terms: Iterable[str] = (),
    max_tokens: int = JSON_MAX_TOKENS,
) -> Optional[T]:
    """One object matching `schema`, or None if the provider returned nothing
    usable. Raises AINotConfigured / AIRequestFailed like chat()."""
    provider = _require_configured()
    prompt = redact(prompt, list(private_terms))
    try:
        if provider == "anthropic":
            response = _anthropic_client().messages.parse(
                model=model_name(),
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                output_config={"effort": "low"},
            )
            if response.stop_reason == "refusal":
                return None
            if response.stop_reason == "max_tokens":
                raise AITruncated("The structured reply was cut off at max_tokens")
            return response.parsed_output
        response = _gemini_client().models.generate_content(
            model=model_name(),
            contents=[{"role": "user", "parts": [{"text": prompt}]}],
            config={
                "response_mime_type": "application/json",
                "response_schema": schema,
                "max_output_tokens": max_tokens,
            },
        )
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        if isinstance(parsed, dict):
            return schema.model_validate(parsed)
        if getattr(response, "text", None):
            return schema.model_validate(json.loads(response.text))
        return None
    except (ValidationError, ValueError) as e:
        logger.warning(f"AI returned output that doesn't match {schema.__name__}: {e}")
        return None
    except AIRequestFailed:
        raise
    except Exception as e:
        raise AIRequestFailed(str(e)) from e
