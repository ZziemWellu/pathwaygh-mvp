"""A template for the demo courses that the end-to-end test seeds
(scripts/e2e_seed.py) and the tests use. Its lessons ("jhs-demo-1",
"shs-demo-1") exist only in those throwaway databases, so pupils never get it.

The question is simple on purpose: the browser test reads the two numbers
off the page and types their sum, which is how it passes an assignment whose
numbers change on every attempt.
"""

from __future__ import annotations

from modules.assignments.templates.base import Pool


def demo_add(p: Pool):
    a, b = p.rng.randint(11, 59), p.rng.randint(11, 39)
    p.numeric(f"What is {a} + {b}?", a + b, f"Add the tens, then the ones: {a} + {b} = {a + b}.", "easy")


LESSONS = [
    ("jhs-demo-1", "jhs-demo", "One", [demo_add]),
    ("shs-demo-1", "shs-demo", "One", [demo_add]),
]


def pool_prefix(prefix: str) -> str:
    return prefix
