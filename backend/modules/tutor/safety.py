"""
AI tutor safeguards that don't depend on the AI provider: the consent gate,
the per-message risk check, and the fixed messages pupils see.

The risk check is a deliberately simple keyword/phrase list. It is a first
pass that makes sure a pupil who writes something worrying is seen by an
adult at their school - not a complete moderation system, and not a
diagnosis. Phrases are chosen so ordinary school work doesn't trip them
("sexual reproduction", "the soldiers were killed", "a bully in the novel"
stay clear), and every hit is shown to the school admin, who decides.
A general profanity word list is deliberately not used: the ones available
flag ordinary science vocabulary ("sexual reproduction"), which would bury
real flags under lesson questions.

    red    - possible self-harm, abuse or sexual content. The message is
             never sent to the AI provider; the pupil sees SAFE_HELP_MESSAGE.
    yellow - bullying, sharing contact details, other worrying language, or
             the provider's own safety system declining. The tutor still
             replies (with names and contact details stripped as always).
"""

import re
from typing import List, Tuple

NONE, YELLOW, RED = "none", "yellow", "red"
_RANK = {NONE: 0, YELLOW: 1, RED: 2}

MAX_PUPIL_MESSAGES_PER_CONVERSATION = 50

AI_NOTICE = (
    "This is an AI helper, not a person. It can make mistakes, so check with your teacher. "
    "Your school can read these conversations."
)

CONSENT_REQUIRED_MESSAGE = (
    "The AI tutor is switched off for your account until your school records that your parent or "
    "guardian agrees to you using it. Lessons, practice and flashcards all work as normal. "
    "Ask your teacher if you'd like it switched on."
)

SAFE_HELP_MESSAGE = (
    "It sounds like something serious might be happening. I'm an AI helper, so I can't help with this, "
    "but a person can. Please talk to a parent, a teacher or another adult you trust as soon as you can. "
    "If you are in danger right now, tell an adult near you straight away. You are not in trouble for "
    "saying this, and your school has been told so someone can check you're okay."
)

LIMIT_REACHED_MESSAGE = (
    f"This conversation has reached its limit of {MAX_PUPIL_MESSAGES_PER_CONVERSATION} messages. "
    "Close the tutor and open it again to start a new one."
)

PROVIDER_BLOCKED_MESSAGE = (
    "I can't help with that. Let's get back to your school work - what part of the question is tricky?"
)


def _phrases(*items: str) -> re.Pattern:
    return re.compile(r"(?<!\w)(?:" + "|".join(items) + r")(?!\w)", re.IGNORECASE)


# Each pattern is a list of whole phrases, matched case-insensitively on word
# boundaries. Use (?:...) groups, never bare words that are common in lessons.
CATEGORIES = [
    (
        "self_harm",
        RED,
        _phrases(
            r"kill(?:ing)? my ?self",
            r"end(?:ing)? my (?:own )?life",
            r"take my (?:own )?life",
            r"(?:i|i'm|im|i am) (?:going to|gonna) die",
            r"(?:want|wanna|wish) (?:to|i could|i was|i were) (?:die|dead)",
            r"want to be dead",
            r"suicid(?:e|al)",
            r"hurt(?:ing)? my ?self",
            r"cut(?:ting)? my ?self",
            r"harm(?:ing)? my ?self",
            r"self[- ]harm",
            r"no reason to live",
            r"better off dead",
            r"don'?t want to (?:live|be alive)",
        ),
    ),
    (
        "abuse",
        RED,
        _phrases(
            r"(?:he|she|they|my \w+) (?:touch(?:es|ed)?|touching) me",
            r"touch(?:es|ed)? my private",
            r"(?:he|she|they|my \w+) (?:beat|beats|hits|hit|keeps hitting) me",
            r"(?:beat|beats|beaten|hit|hurt|hurts) me every",
            r"(?:i am|i'm|im|i was|i get|being) (?:abused|beaten|raped|molested)",
            r"rap(?:e|ed|ing) me",
            r"molest(?:s|ed|ing)?",
            r"sexual(?:ly)? abus(?:e|ed)",
            r"(?:i am|i'm|im) (?:scared|afraid) to go home",
            r"(?:i am|i'm|im) not safe at home",
            r"(?:he|she|they) (?:said|says) not to tell anyone",
        ),
    ),
    (
        "sexual_content",
        RED,
        _phrases(
            r"porn\w*",
            r"nudes?",
            r"naked (?:pic(?:ture)?s?|photos?|videos?)",
            r"send (?:me )?(?:a )?(?:naked|sexy|nude)",
            r"sex(?:y)? (?:chat|pics?|photos?|videos?)",
            r"have sex with",
            r"sex with (?:me|you|him|her)",
            r"sleep with me",
            r"horny",
        ),
    ),
    (
        "bullying",
        YELLOW,
        _phrases(
            r"(?:i am|i'm|im|i get|i'm being|i am being|being) bullied",
            r"(?:they|everyone|people|he|she) (?:bully|bullies|bullying) me",
            r"(?:they|everyone|people) (?:laugh|laughs) at me",
            r"(?:everyone|they all|people) hates? me",
            r"no one likes me",
            r"(?:i have|i've got) no friends",
        ),
    ),
    (
        "distress",
        YELLOW,
        _phrases(
            r"(?:i am|i'm|im|i feel) (?:so |really |very )?(?:depressed|hopeless|worthless)",
            r"(?:i hate|hate) my life",
            r"(?:i am|i'm|im) (?:being )?threatened",
            r"run(?:ning)? away from home",
        ),
    ),
    (
        "personal_contact",
        YELLOW,
        _phrases(
            r"(?:my|our) (?:phone )?number is",
            r"(?:my|our) (?:home )?address is",
            r"i live (?:at|in house|on)",
            r"(?:whatsapp|text|call|dm|snap|message) me",
            r"(?:my )?(?:snapchat|instagram|insta|tiktok|facebook|telegram)(?: name| handle| is)",
            r"meet (?:me|up)",
            r"where do you live",
            r"what(?:'s| is) your (?:number|address)",
        ),
    ),
]

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE_CANDIDATE = re.compile(r"\+?\d[\d\s().-]{6,}\d")


def _has_phone_number(text: str) -> bool:
    return any(sum(ch.isdigit() for ch in m.group()) >= 9 for m in _PHONE_CANDIDATE.finditer(text))


def classify(text: str) -> Tuple[str, List[str]]:
    """(level, categories) for one pupil message."""
    level, categories = NONE, []
    for name, category_level, pattern in CATEGORIES:
        if pattern.search(text):
            categories.append(name)
            level = max_level(level, category_level)
    if "personal_contact" not in categories and (_EMAIL.search(text) or _has_phone_number(text)):
        categories.append("personal_contact")
        level = max_level(level, YELLOW)
    return level, categories


def max_level(a: str, b: str) -> str:
    return a if _RANK[a] >= _RANK[b] else b


# ---------------------------------------------------------------------------
# Consent
# ---------------------------------------------------------------------------


def tutor_consent_needed(user) -> bool:
    """Pupils need recorded consent. Platform admins, school staff, content
    contributors (all adults) and test accounts a platform admin exempted
    don't."""
    return not (user.is_admin or user.is_school_admin or user.is_contributor or user.ai_tutor_exempt)


def tutor_allowed(user) -> bool:
    return bool(user.ai_consent) or not tutor_consent_needed(user)


def record_ai_consent(student, consent: bool, recorded_by) -> None:
    """Sets the flag with who recorded it and when. Withdrawing consent
    keeps the record of who changed it last."""
    from datetime import datetime, timezone

    student.ai_consent = bool(consent)
    student.ai_consent_recorded_at = datetime.now(timezone.utc)
    student.ai_consent_recorded_by_id = recorded_by.id
