"""Question templates: typed-number questions generated fresh for every
assignment attempt (issue #109).

A fixed pool of typed-number questions can be passed by memorising: before a
retry the pupil reads the worked solutions, which show the exact answers. A
template instead writes a new question, with new numbers, from a seed. Each
attempt stores one random seed (assignment_attempts.seed); an item served
from a template is identified by its template and a small counter, so the
server can always rebuild exactly the same question, answer and worked
solution from the attempt. The answer exists only on the server, and only
while it is being marked or shown in the results.

Multiple choice ("concept") questions still come from the stored pool.

    t:<template id>:<n>     an item id: instance n of a template in an attempt

Templates are written in code (the makers in this package). Each one also
has a row in assignment_templates, kept in step by the importer, which holds
its review status: a teacher approves a template after seeing three sample
instances, and SERVE_DRAFT_QUESTIONS gates templates just as it gates
questions.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from modules.assignments.templates import demo, jhs_maths, ng_jss_maths, ng_jss_science
from modules.assignments.templates.base import Pool

ITEM_PREFIX = "t:"
# How many sample instances a reviewer sees before approving a template.
SAMPLES = 3
# A maker may skip a draw (its numbers made two options the same, or a
# division by zero); it then tries again with the next numbers.
MAX_TRIES = 50


@dataclass(frozen=True)
class Template:
    id: str  # e.g. "jhs-math-mean:mean_basic"
    lesson_slug: str
    maker: Callable[[Pool], object]
    difficulty: str
    title: str


@dataclass
class GeneratedQuestion:
    """One instance of a template. Shaped like AssignmentQuestion, so serving,
    marking and the results page treat both the same way. Never stored."""

    question_id: str  # the item id: t:<template>:<n>
    template_id: str
    type: str
    question: str
    answer: float
    tolerance: float
    unit: Optional[str]
    explanation: str
    difficulty: str
    review_status: Optional[str] = None
    options: Optional[list] = None
    correct_index: Optional[int] = None


def _title(maker) -> str:
    return maker.__name__.split("_", 1)[-1].replace("_", " ")


def _numeric_makers(makers) -> list:
    """The makers that write typed-number questions: those become templates.
    The rest (multiple choice) feed the stored pool."""
    out = []
    for maker in dict.fromkeys(makers):
        sample = _run(maker, random.Random(0), "probe")
        if sample is not None and sample["type"] == "numeric":
            out.append((maker, sample["difficulty"]))
    return out


def _run(maker, rng: random.Random, prefix: str) -> Optional[dict]:
    pool = Pool("", prefix, rng)
    for _ in range(MAX_TRIES):
        try:
            maker(pool)
        except ValueError:
            continue
        if pool.questions:
            return pool.questions[0]
    return None


def _build_registry() -> Dict[str, Template]:
    registry: Dict[str, Template] = {}
    for module in (jhs_maths, ng_jss_maths, ng_jss_science, demo):
        for slug, prefix, _title_text, makers in module.LESSONS:
            pool_prefix = module.pool_prefix(prefix)
            for maker, difficulty in _numeric_makers(makers):
                template_id = f"{pool_prefix}:{maker.__name__}"
                registry[template_id] = Template(template_id, slug, maker, difficulty, _title(maker))
    return registry


TEMPLATES: Dict[str, Template] = _build_registry()


def for_lesson(lesson_slug: str) -> List[Template]:
    return [t for t in TEMPLATES.values() if t.lesson_slug == lesson_slug]


def item_id(template_id: str, n: int) -> str:
    return f"{ITEM_PREFIX}{template_id}:{n}"


def parse_item_id(value: str) -> Optional[tuple]:
    """(template id, n) for a template item id, else None."""
    if not isinstance(value, str) or not value.startswith(ITEM_PREFIX):
        return None
    template_id, _, n = value[len(ITEM_PREFIX):].rpartition(":")
    if not template_id or not n.isdigit():
        return None
    return template_id, int(n)


def generate(template_id: str, key: str, item: Optional[str] = None) -> Optional[GeneratedQuestion]:
    """The instance of a template for a seed key. The same key always gives
    the same question, answer and worked solution."""
    template = TEMPLATES.get(template_id)
    if template is None:
        return None
    q = _run(template.maker, random.Random(f"{template_id}|{key}"), template_id)
    if q is None or q["type"] != "numeric":
        return None
    return GeneratedQuestion(
        question_id=item or template_id,
        template_id=template_id,
        type="numeric",
        question=q["question"],
        answer=float(q["answer"]),
        tolerance=float(q.get("tolerance") or 0),
        unit=q.get("unit"),
        explanation=q["explanation"],
        difficulty=q.get("difficulty") or template.difficulty,
    )


def instance(seed: int, item: str) -> Optional[GeneratedQuestion]:
    """The question behind a template item id in an attempt with this seed."""
    parsed = parse_item_id(item)
    if parsed is None or seed is None:
        return None
    template_id, n = parsed
    return generate(template_id, f"{seed}:{n}", item)


def samples(template_id: str, count: int = SAMPLES) -> List[GeneratedQuestion]:
    """Fixed sample instances for a reviewer: the same three every time."""
    out = []
    for n in range(1, count + 1):
        q = generate(template_id, f"sample:{n}")
        if q is not None:
            out.append(q)
    return out
