"""Building blocks for assignment question makers.

A maker is a function that takes a Pool and adds one (or a few) questions to
it, with numbers drawn from pool.rng. The same makers serve two purposes:

- At runtime, a maker that writes typed-number questions is a *template*:
  every attempt gets a fresh instance from its own seed (see __init__.py).
- scripts/build_assignments_jhs_maths.py runs every maker from a fixed seed
  to write the multiple choice pools in data/assignments/.
"""

from __future__ import annotations

import random
from fractions import Fraction

POOL_MIN = 30

NAMES = ["Kofi", "Ama", "Yaw", "Abena", "Kwame", "Esi", "Kwesi", "Akosua", "Fiifi", "Adwoa",
         "Mensah", "Efua", "Kojo", "Afia", "Ato", "Naa", "Selorm", "Dzifa", "Fuseini", "Amina",
         "Ibrahim", "Zainab", "Nii", "Dede"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def fmt(x) -> str:
    """Print a number the way a Ghanaian maths teacher would write it."""
    if isinstance(x, Fraction):
        x = float(x)
    if isinstance(x, float):
        if x.is_integer():
            x = int(x)
        else:
            text = f"{x:.2f}".rstrip("0").rstrip(".")
            return text.replace("-", "−")
    return str(x).replace("-", "−")


def plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word if n == 1 else (many or word + 's')}"


def join(nums) -> str:
    return ", ".join(fmt(n) for n in nums)


class Pool:
    def __init__(self, lesson_slug: str, prefix: str, rng: random.Random):
        self.lesson_slug = lesson_slug
        self.prefix = prefix
        self.rng = rng
        self.questions: list[dict] = []
        self._seen: set[str] = set()

    def _add(self, q: dict) -> bool:
        if q["question"] in self._seen:
            return False
        self._seen.add(q["question"])
        q["id"] = f"{self.prefix}-{len(self.questions) + 1:03d}"
        self.questions.append(q)
        return True

    def numeric(self, question: str, answer, explanation: str, difficulty: str = "medium",
                tolerance: float = 0.0, unit: str | None = None) -> bool:
        ans = float(answer) if isinstance(answer, Fraction) else answer
        if isinstance(ans, float):
            ans = int(ans) if ans.is_integer() else round(ans, 4)
        q = {"type": "numeric", "question": question, "answer": ans, "tolerance": tolerance,
             "explanation": explanation, "difficulty": difficulty}
        if unit:
            q["unit"] = unit
        return self._add(q)

    def mcq(self, question: str, correct: str, distractors: list[str], explanation: str,
            difficulty: str = "medium") -> bool:
        options = [correct] + [d for d in dict.fromkeys(distractors) if d != correct]
        if len(options) < 4:
            raise ValueError(f"Not enough distinct options for: {question} -> {options}")
        options = options[:4]
        self.rng.shuffle(options)
        assert len(set(options)) == 4, options
        return self._add({"type": "mcq", "question": question, "options": options,
                          "correct_index": options.index(correct), "explanation": explanation,
                          "difficulty": difficulty})


def fill(pool: Pool, makers, target: int = 36, attempts: int = 4000):
    """Call the question makers round-robin until the pool reaches target."""
    i = 0
    while len(pool.questions) < target and i < attempts:
        try:
            makers[i % len(makers)](pool)
        except ValueError:
            pass  # random numbers made two options identical; try again with new numbers
        i += 1
    if len(pool.questions) < POOL_MIN:
        raise RuntimeError(f"{pool.lesson_slug}: only {len(pool.questions)} questions")
