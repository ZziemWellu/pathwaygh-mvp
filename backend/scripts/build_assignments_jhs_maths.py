"""
Build draft assignment question pools for the JHS Core Mathematics video lessons.

Every lesson gets a pool of questions (at least 3x the 10 asked per attempt), a
mix of multiple choice and typed-number answers. Each question carries a
worked solution, shown to the pupil after a wrong attempt.

Numbers are generated, and every answer is computed here rather than typed by
hand, so the answer key can be re-checked by running this file again (the
tests do exactly that). Output is deterministic: the same seed gives the same
pools.

All questions are drafts until a teacher approves them through
scripts/apply_teacher_review.py-style sign-off (see the CSV this writes).

Usage:
    python scripts/build_assignments_jhs_maths.py            # writes the files
    python scripts/build_assignments_jhs_maths.py --check    # rebuild and compare, no writes
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import median

COURSE = "jhs-mathematics"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "assignments" / "gh" / COURSE
POOL_MIN = 30
SEED = 20261202
SOURCE = "Drafted by AI (Claude) to match the lesson video. Not yet checked by a teacher."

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


# ---------------------------------------------------------------------------
# Lesson: Introduction to Statistics (frequency, tally, grouped tables)
# ---------------------------------------------------------------------------

def intro_definitions(p: Pool):
    p.mcq("In statistics, what is the frequency of a value?",
          "The number of times the value occurs",
          ["The largest value in the data", "The value in the middle of the data",
           "The total of all the values"],
          "Frequency is the number of times an event (a value) occurs. If 3 pupils scored 7, the frequency of 7 is 3.",
          "easy")
    p.mcq("What is a tally?",
          "A mark used to count how many times something occurs",
          ["The total of a frequency table", "A bar on a bar chart",
           "The difference between the highest and lowest values"],
          "A tally is a mark (a stroke) made each time an event occurs. Counting the strokes gives the frequency.",
          "easy")
    p.mcq("When tallying, how is a group of five usually drawn?",
          "Four strokes with a fifth stroke drawn across them",
          ["Five strokes side by side with a gap", "The number 5 written in a circle",
           "Two strokes crossed to make an X"],
          "Tallies are bundled in fives: four upright strokes and a fifth stroke across them. This makes counting quick: count the bundles in fives, then add the single strokes.",
          "easy")
    p.mcq("Statistics is the branch of mathematics that deals with...",
          "how data is collected, grouped, represented and interpreted",
          ["how shapes are drawn and measured", "how to solve equations with letters",
           "how money earns interest in a bank"],
          "Statistics deals with collecting data, grouping it in a suitable way (for example in a frequency table), showing it on graphs and interpreting it.",
          "easy")
    p.mcq("A frequency distribution where the marks are put into classes such as 0 – 9, 10 – 19 and 20 – 29 is called...",
          "a grouped frequency distribution",
          ["an ungrouped frequency distribution", "a tally chart", "a pie chart"],
          "When the marks are grouped into classes (0 – 9, 10 – 19, ...), it is a grouped frequency distribution.",
          "easy")


def intro_tally_count(p: Pool):
    groups = p.rng.randint(1, 5)
    singles = p.rng.randint(0, 4)
    thing = p.rng.choice(["pupils who walk to school", "votes for Ama as class prefect",
                          "red cars that passed the school gate", "pupils who like jollof best",
                          "goals scored by Form 2 this term"])
    total = groups * 5 + singles
    p.numeric(f"A tally for {thing} has {plural(groups, 'complete group')} of five and {plural(singles, 'single stroke')}. What is the frequency?",
              total,
              f"Each complete group stands for 5. {groups} × 5 = {groups * 5}. Add the single strokes: {groups * 5} + {singles} = {total}.",
              "easy")


def intro_count_value(p: Pool):
    n = p.rng.randint(14, 20)
    data = [p.rng.randint(1, 5) for _ in range(n)]
    target = p.rng.choice(sorted(set(data)))
    f = data.count(target)
    p.numeric(f"These are the marks scored by {n} pupils in a short test: {join(data)}. What is the frequency of the mark {target}?",
              f,
              f"Count how many times {target} appears in the list. A tally helps: it appears {plural(f, 'time')}, so the frequency of {target} is {f}.",
              "easy")


def intro_total(p: Pool):
    marks = list(range(1, p.rng.randint(4, 6) + 1))
    freqs = [p.rng.randint(2, 18) for _ in marks]
    table = "; ".join(f"mark {m}: {f}" for m, f in zip(marks, freqs, strict=True))
    total = sum(freqs)
    p.numeric(f"A frequency table shows the marks of a class ({table}). How many pupils are in the class?",
              total,
              f"The number of pupils is the total frequency: {' + '.join(map(str, freqs))} = {total}.",
              "easy")


def intro_grouped_class(p: Pool):
    width = 10
    classes = [(i * width, i * width + width - 1) for i in range(4)]
    value = p.rng.randint(0, 39)
    correct = next(f"{a} – {b}" for a, b in classes if a <= value <= b)
    others = [f"{a} – {b}" for a, b in classes if f"{a} – {b}" != correct]
    p.mcq(f"Marks are grouped into the classes 0 – 9, 10 – 19, 20 – 29 and 30 – 39. In which class is a mark of {value}?",
          correct, others,
          f"{value} lies between {correct.replace(' – ', ' and ')} (inclusive), so it goes in the class {correct}.",
          "easy")


def intro_grouped_count(p: Pool):
    freqs = [p.rng.randint(3, 15) for _ in range(4)]
    labels = ["0 – 9", "10 – 19", "20 – 29", "30 – 39"]
    k = p.rng.choice([1, 2, 3])
    cutoff = k * 10
    ans = sum(freqs[k:])
    table = "; ".join(f"{l}: {f}" for l, f in zip(labels, freqs, strict=True))
    p.numeric(f"A grouped frequency table of test marks shows: {table}. How many pupils scored {cutoff} or more?",
              ans,
              f"Pupils with {cutoff} or more are in the classes from {labels[k]} upwards: {' + '.join(map(str, freqs[k:]))} = {ans}.",
              "medium")


def intro_raw_to_grouped(p: Pool):
    n = p.rng.randint(10, 14)
    data = [p.rng.randint(0, 39) for _ in range(n)]
    k = p.rng.randint(0, 3)
    lo, hi = k * 10, k * 10 + 9
    ans = sum(lo <= x <= hi for x in data)
    p.numeric(f"These are the marks of {n} pupils: {join(data)}. If the marks are grouped into classes 0 – 9, 10 – 19, 20 – 29 and 30 – 39, what is the frequency of the class {lo} – {hi}?",
              ans,
              f"Count the marks from {lo} to {hi}: {join([x for x in data if lo <= x <= hi]) or 'none'}. That is {plural(ans, 'mark')}.",
              "medium")


# ---------------------------------------------------------------------------
# Lesson: Mode
# ---------------------------------------------------------------------------

def _data_with_single_mode(rng, n, lo=1, hi=12):
    while True:
        data = [rng.randint(lo, hi) for _ in range(n)]
        c = Counter(data).most_common()
        if c[0][1] >= 2 and (len(c) == 1 or c[0][1] > c[1][1]):
            return data, c[0][0], c[0][1]


def mode_single(p: Pool):
    n = p.rng.randint(7, 12)
    data, m, f = _data_with_single_mode(p.rng, n)
    p.numeric(f"Find the mode of the following set of numbers: {join(data)}",
              m,
              f"The mode is the number that appears most often. {m} appears {f} times, more than any other number, so the mode is {m}.",
              "easy")


def mode_bimodal(p: Pool):
    while True:
        n = p.rng.randint(8, 12)
        data = [p.rng.randint(1, 10) for _ in range(n)]
        c = Counter(data).most_common()
        if len(c) >= 3 and c[0][1] == c[1][1] >= 2 and (len(c) == 2 or c[2][1] < c[1][1]):
            break
    a, b = sorted([c[0][0], c[1][0]])
    third = c[2][0]
    p.mcq(f"Find the mode of the following set of numbers: {join(data)}",
          f"{a} and {b}",
          [f"{a} only", f"{b} only", "There is no mode", f"{third}"],
          f"{a} and {b} both appear {c[0][1]} times, and no number appears more often. When two numbers tie for the highest frequency, both are modes: {a} and {b}.",
          "medium")


def mode_none(p: Pool):
    start = p.rng.randint(1, 6)
    data = list(range(start, start + p.rng.randint(5, 8)))
    p.rng.shuffle(data)
    p.mcq(f"Find the mode of the following set of numbers: {join(data)}",
          "There is no mode",
          [fmt(max(data)), fmt(min(data)), fmt(sorted(data)[len(data) // 2])],
          "Every number appears exactly once, so no number repeats more than the others. This set has no mode.",
          "medium")


def mode_table(p: Pool):
    marks = list(range(p.rng.randint(1, 3), p.rng.randint(6, 8)))
    while True:
        freqs = [p.rng.randint(1, 9) for _ in marks]
        if freqs.count(max(freqs)) == 1:
            break
    m = marks[freqs.index(max(freqs))]
    table = "; ".join(f"mark {x}: {plural(f, 'pupil')}" for x, f in zip(marks, freqs, strict=True))
    biggest_mark = max(marks)
    p.mcq(f"A frequency table shows: {table}. What is the modal mark?",
          fmt(m),
          [fmt(max(freqs)), fmt(biggest_mark) if biggest_mark != m else fmt(min(marks)), fmt(sum(freqs))],
          f"The modal mark is the mark with the highest frequency, not the frequency itself. The highest frequency is {max(freqs)}, which belongs to the mark {m}.",
          "medium")


def mode_word(p: Pool):
    context = p.rng.choice([
        ("shoe sizes of pupils in Form 1", 36, 44),
        ("number of people in the households of a class", 2, 9),
        ("ages of children at a birthday party", 6, 13),
        ("number of goals scored in inter-house matches", 0, 6),
    ])
    label, lo, hi = context
    data, m, f = _data_with_single_mode(p.rng, p.rng.randint(8, 12), lo, hi)
    p.numeric(f"The {label} are: {join(data)}. What is the mode?",
              m,
              f"{m} occurs {f} times, more than any other value, so the mode is {m}.",
              "easy")


def mode_concept(p: Pool):
    p.mcq("Which statement about the mode is true?",
          "It is the value with the highest frequency",
          ["It is the middle value after arranging the data", "It is the total divided by the number of values",
           "It is the largest value in the data"],
          "The mode is the value that occurs most often (highest frequency). The middle value is the median, and total ÷ number of values is the mean.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson: Median
# ---------------------------------------------------------------------------

def median_odd(p: Pool):
    n = p.rng.choice([5, 7, 9, 11])
    data = [p.rng.randint(1, 20) for _ in range(n)]
    s = sorted(data)
    med = s[n // 2]
    p.numeric(f"Find the median of: {join(data)}",
              med,
              f"First arrange the numbers in order: {join(s)}. There are {n} numbers, so the middle one is number {n // 2 + 1} in the list: {med}.",
              "easy")


def median_even(p: Pool):
    n = p.rng.choice([4, 6, 8, 10, 12])
    data = [p.rng.randint(1, 20) for _ in range(n)]
    s = sorted(data)
    a, b = s[n // 2 - 1], s[n // 2]
    med = Fraction(a + b, 2)
    p.numeric(f"Find the median of: {join(data)}",
              med,
              f"Arrange the numbers in order: {join(s)}. There are {n} numbers (an even number), so there are two middle numbers: {a} and {b}. Median = ({a} + {b}) ÷ 2 = {fmt(med)}.",
              "medium", tolerance=0.001)


def median_trap(p: Pool):
    n = p.rng.choice([7, 9])
    while True:
        data = [p.rng.randint(1, 15) for _ in range(n)]
        s = sorted(data)
        if data[n // 2] != s[n // 2] and len(set(data)) >= 5:
            break
    med = s[n // 2]
    wrong_middle = data[n // 2]
    mean = Fraction(sum(data), n)
    distractors = [fmt(wrong_middle), fmt(mean), fmt(max(data))]
    p.mcq(f"Find the median of: {join(data)}",
          fmt(med),
          distractors + [fmt(min(data))],
          f"Do not take the middle number before arranging. In order: {join(s)}. The middle (number {n // 2 + 1}) is {med}. ({wrong_middle} is only in the middle of the unarranged list.)",
          "medium")


def median_first_step(p: Pool):
    p.mcq("What is the first thing to do when finding the median of a set of numbers?",
          "Arrange the numbers in order of size",
          ["Add all the numbers", "Find the number that appears most often", "Divide the largest number by 2"],
          "The median is the middle number after arranging the numbers in order of magnitude (smallest to largest, or largest to smallest).",
          "easy")


def median_position(p: Pool):
    n = p.rng.choice([9, 11, 13, 15, 17, 19, 21, 25])
    p.numeric(f"A set of {n} numbers is arranged in order. Which position (1st, 2nd, 3rd, ...) holds the median? Type the position number.",
              (n + 1) // 2,
              f"For an odd number of values, the median is in position (n + 1) ÷ 2 = ({n} + 1) ÷ 2 = {(n + 1) // 2}.",
              "medium")


def median_word(p: Pool):
    n = p.rng.choice([5, 6, 7, 8])
    item = p.rng.choice([("the ages of", "pupils", "years", 11, 16), ("the heights in cm of", "plants", "cm", 10, 40),
                         ("the prices in cedis of", "exercise books", "cedis", 3, 15)])
    label, things, unit, lo, hi = item
    data = [p.rng.randint(lo, hi) for _ in range(n)]
    s = sorted(data)
    med = Fraction(s[n // 2 - 1] + s[n // 2], 2) if n % 2 == 0 else s[n // 2]
    how = (f"There are {n} values, so the median is the average of the two middle values: ({s[n // 2 - 1]} + {s[n // 2]}) ÷ 2 = {fmt(med)}."
           if n % 2 == 0 else f"There are {n} values, so the median is the middle value: {fmt(med)}.")
    p.numeric(f"These are {label} {n} {things}: {join(data)}. Find the median.",
              med, f"In order: {join(s)}. {how}", "medium", tolerance=0.001, unit=unit)


# ---------------------------------------------------------------------------
# Lesson: Mean
# ---------------------------------------------------------------------------

def _int_mean_data(rng, n, lo, hi):
    while True:
        data = [rng.randint(lo, hi) for _ in range(n)]
        if sum(data) % n == 0:
            return data, sum(data) // n


def mean_basic(p: Pool):
    n = p.rng.randint(4, 9)
    data, m = _int_mean_data(p.rng, n, 1, 12)
    p.numeric(f"Find the mean of: {join(data)}",
              m,
              f"Mean = sum of the numbers ÷ how many numbers. Sum = {' + '.join(map(str, data))} = {sum(data)}. There are {n} numbers. Mean = {sum(data)} ÷ {n} = {m}.",
              "easy")


def mean_decimal(p: Pool):
    n = p.rng.choice([4, 5, 8])
    while True:
        data = [p.rng.randint(1, 15) for _ in range(n)]
        if sum(data) % n:
            break
    m = Fraction(sum(data), n)
    p.numeric(f"Find the mean of: {join(data)}. Give your answer as a decimal.",
              m,
              f"Sum = {sum(data)}. Number of values = {n}. Mean = {sum(data)} ÷ {n} = {fmt(m)}.",
              "medium", tolerance=0.005)


def mean_money(p: Pool):
    n = p.rng.randint(4, 6)
    name = p.rng.choice(NAMES)
    data, m = _int_mean_data(p.rng, n, 5, 40)
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"][:n]
    listing = ", ".join(f"GH₵{d} on {day}" for d, day in zip(data, days, strict=True))
    p.numeric(f"{name} sold oranges and made {listing}. What was the mean amount made per day, in cedis?",
              m,
              f"Total = {' + '.join(map(str, data))} = GH₵{sum(data)}. Number of days = {n}. Mean = {sum(data)} ÷ {n} = GH₵{m}.",
              "medium", unit="cedis")


def mean_missing(p: Pool):
    n = p.rng.randint(4, 6)
    data, m = _int_mean_data(p.rng, n, 2, 15)
    missing = data[-1]
    known = data[:-1]
    p.numeric(f"The mean of {n} numbers is {m}. {n - 1} of the numbers are {join(known)}. What is the last number?",
              missing,
              f"If the mean of {n} numbers is {m}, their total is {m} × {n} = {m * n}. The known numbers add up to {sum(known)}. The last number = {m * n} − {sum(known)} = {missing}.",
              "hard")


def mean_total(p: Pool):
    n = p.rng.randint(5, 40)
    m = p.rng.randint(4, 15)
    p.numeric(f"The mean mark of {n} pupils in a test is {m}. What is the total of all their marks?",
              n * m,
              f"Mean = total ÷ number of pupils, so total = mean × number of pupils = {m} × {n} = {n * m}.",
              "medium")


def mean_concept(p: Pool):
    p.mcq("How do you find the mean of a set of numbers?",
          "Add all the numbers, then divide by how many numbers there are",
          ["Arrange the numbers and take the middle one", "Take the number that appears most often",
           "Subtract the smallest number from the largest"],
          "The mean (average) = sum of all the values ÷ the number of values. The middle value is the median; the most common value is the mode.",
          "easy")


def mean_wrong_divisor(p: Pool):
    n = p.rng.randint(5, 8)
    data, m = _int_mean_data(p.rng, n, 1, 10)
    wrong1 = Fraction(sum(data), n - 1)
    wrong2 = Fraction(sum(data), 2)
    p.mcq(f"What is the mean of {join(data)}?",
          fmt(m),
          [fmt(wrong1), fmt(wrong2), fmt(sum(data)), fmt(m + 1)],
          f"Count the numbers carefully: there are {n} of them. Sum = {sum(data)}. Mean = {sum(data)} ÷ {n} = {m}.",
          "medium")


# ---------------------------------------------------------------------------
# Lesson: Measures of central tendency (from a frequency table)
# ---------------------------------------------------------------------------

def _freq_table(rng):
    marks = list(range(1, rng.randint(5, 7) + 1))
    while True:
        freqs = [rng.randint(1, 6) for _ in marks]
        if freqs.count(max(freqs)) == 1:
            return marks, freqs


def _table_text(marks, freqs):
    return "; ".join(f"mark {x}: frequency {f}" for x, f in zip(marks, freqs, strict=True))


def ct_sum_f(p: Pool):
    marks, freqs = _freq_table(p.rng)
    p.numeric(f"A quiz frequency table is: {_table_text(marks, freqs)}. Find Σf (the total frequency).",
              sum(freqs),
              f"Σf means add all the frequencies: {' + '.join(map(str, freqs))} = {sum(freqs)}.",
              "easy")


def ct_sum_fx(p: Pool):
    marks, freqs = _freq_table(p.rng)
    fx = [x * f for x, f in zip(marks, freqs, strict=True)]
    p.numeric(f"A quiz frequency table is: {_table_text(marks, freqs)}. Find Σfx.",
              sum(fx),
              "Multiply each mark by its frequency, then add: " + " + ".join(f"{x}×{f}" for x, f in zip(marks, freqs, strict=True))
              + f" = {' + '.join(map(str, fx))} = {sum(fx)}.",
              "medium")


def ct_mean(p: Pool):
    while True:
        marks, freqs = _freq_table(p.rng)
        sf, sfx = sum(freqs), sum(x * f for x, f in zip(marks, freqs, strict=True))
        if sfx % sf == 0 or p.rng.random() < 0.4:
            break
    m = Fraction(sfx, sf)
    p.numeric(f"The table gives the marks of pupils in a quiz: {_table_text(marks, freqs)}. Find the mean mark. Give your answer to 2 decimal places if it is not a whole number.",
              m,
              f"Mean x̄ = Σfx ÷ Σf. Σfx = {' + '.join(f'{x}×{f}' for x, f in zip(marks, freqs, strict=True))} = {sfx}. Σf = {sf}. x̄ = {sfx} ÷ {sf} = {fmt(m)}.",
              "hard", tolerance=0.005)


def ct_mode(p: Pool):
    marks, freqs = _freq_table(p.rng)
    m = marks[freqs.index(max(freqs))]
    p.numeric(f"The table gives the marks of pupils in a quiz: {_table_text(marks, freqs)}. What is the modal mark?",
              m,
              f"The modal mark has the highest frequency. The highest frequency is {max(freqs)}, for the mark {m}.",
              "easy")


def ct_median(p: Pool):
    marks, freqs = _freq_table(p.rng)
    values = [x for x, f in zip(marks, freqs, strict=True) for _ in range(f)]
    n = len(values)
    med = Fraction(values[n // 2 - 1] + values[n // 2], 2) if n % 2 == 0 else values[n // 2]
    if n % 2 == 0:
        how = f"Σf = {n} (even), so the median is the average of the {n // 2}th and {n // 2 + 1}th marks: ({values[n // 2 - 1]} + {values[n // 2]}) ÷ 2 = {fmt(med)}."
    else:
        how = f"Σf = {n} (odd), so the median is the {(n + 1) // 2}th mark: {fmt(med)}."
    p.numeric(f"The table gives the marks of pupils in a quiz: {_table_text(marks, freqs)}. Find the median mark.",
              med,
              f"List the marks in order using the frequencies: {join(values)}. {how}",
              "hard", tolerance=0.001)


def ct_concept(p: Pool):
    p.mcq("Which three are called the measures of central tendency?",
          "Mean, median and mode",
          ["Mean, range and frequency", "Tally, frequency and mode", "Bar chart, pie chart and table"],
          "Measures of central tendency are the 'averages' of a distribution: the mean, the median and the mode.",
          "easy")
    p.mcq("In the formula x̄ = Σfx ÷ Σf, what does Σf stand for?",
          "The total of the frequencies",
          ["The total of the marks", "The highest frequency", "The mark times its frequency"],
          "Σ means 'the sum of'. Σf is the sum of all the frequencies, which is the number of pupils (or items).",
          "easy")


# ---------------------------------------------------------------------------
# Lesson: Drawing a bar graph (marks and frequencies)
# ---------------------------------------------------------------------------

def _bar_data(rng):
    marks = list(range(rng.randint(2, 4), rng.randint(7, 9)))
    while True:
        freqs = [rng.randint(1, 7) for _ in marks]
        if freqs.count(max(freqs)) == 1 and len(set(freqs)) >= 3:
            return marks, freqs


def _bar_text(marks, freqs):
    return ", ".join(f"the bar for {x} marks is {plural(f, 'unit')} tall" for x, f in zip(marks, freqs, strict=True))


def bg_read(p: Pool):
    marks, freqs = _bar_data(p.rng)
    i = p.rng.randrange(len(marks))
    p.numeric(f"On a bar graph of test marks (1 unit = 1 pupil), {_bar_text(marks, freqs)}. How many pupils scored {marks[i]} marks?",
              freqs[i],
              f"The height of the bar for {marks[i]} marks is {plural(freqs[i], 'unit')}, and 1 unit = 1 pupil, so {plural(freqs[i], 'pupil')} scored {marks[i]}.",
              "easy")


def bg_compare(p: Pool):
    marks, freqs = _bar_data(p.rng)
    while True:
        i, j = p.rng.sample(range(len(marks)), 2)
        if freqs[i] > freqs[j]:
            break
    p.numeric(f"On a bar graph of test marks (1 unit = 1 pupil), {_bar_text(marks, freqs)}. How many more pupils scored {marks[i]} marks than {marks[j]} marks?",
              freqs[i] - freqs[j],
              f"{plural(freqs[i], 'pupil')} scored {marks[i]} and {plural(freqs[j], 'pupil')} scored {marks[j]}. Difference = {freqs[i]} − {freqs[j]} = {freqs[i] - freqs[j]}.",
              "easy")


def bg_total(p: Pool):
    marks, freqs = _bar_data(p.rng)
    p.numeric(f"On a bar graph of test marks (1 unit = 1 pupil), {_bar_text(marks, freqs)}. How many pupils took the test?",
              sum(freqs),
              f"Add the heights of all the bars: {' + '.join(map(str, freqs))} = {sum(freqs)} pupils.",
              "medium")


def bg_mode(p: Pool):
    marks, freqs = _bar_data(p.rng)
    m = marks[freqs.index(max(freqs))]
    p.numeric(f"On a bar graph of test marks, {_bar_text(marks, freqs)}. What is the modal mark?",
              m,
              f"The modal mark is the mark with the tallest bar. The tallest bar ({max(freqs)} units) is for {m} marks.",
              "medium")


def bg_at_least(p: Pool):
    marks, freqs = _bar_data(p.rng)
    cut = p.rng.choice(marks[1:-1])
    ans = sum(f for x, f in zip(marks, freqs, strict=True) if x >= cut)
    p.numeric(f"On a bar graph of test marks (1 unit = 1 pupil), {_bar_text(marks, freqs)}. How many pupils scored {cut} marks or more?",
              ans,
              f"Add the bars for {cut} marks and above: {' + '.join(str(f) for x, f in zip(marks, freqs, strict=True) if x >= cut)} = {ans}.",
              "medium")


def bg_median(p: Pool):
    marks, freqs = _bar_data(p.rng)
    values = [x for x, f in zip(marks, freqs, strict=True) for _ in range(f)]
    n = len(values)
    med = Fraction(values[n // 2 - 1] + values[n // 2], 2) if n % 2 == 0 else values[n // 2]
    p.numeric(f"On a bar graph of test marks (1 unit = 1 pupil), {_bar_text(marks, freqs)}. Find the median mark.",
              med,
              f"List the marks using the bar heights: {join(values)}. There are {n} pupils. "
              + (f"The median is the average of the {n // 2}th and {n // 2 + 1}th marks = {fmt(med)}." if n % 2 == 0
                 else f"The median is the {(n + 1) // 2}th mark = {fmt(med)}."),
              "hard", tolerance=0.001)


def bg_concept(p: Pool):
    p.mcq("When drawing a bar graph of marks and the number of pupils, what does the height of each bar show?",
          "The frequency (number of pupils) for that mark",
          ["The mark itself", "The total of all the marks", "The position of the pupil in class"],
          "The mark goes on the horizontal axis. The height of each bar is the frequency, the number of pupils who got that mark.",
          "easy")
    p.mcq("Which is the correct way to draw the bars of a bar graph?",
          "All bars have the same width, and the gaps between them are equal",
          ["Wider bars for bigger frequencies", "Bars must touch with no gaps", "Each bar has a different width"],
          "Bars must have equal width with equal gaps. Only the height (or length) of a bar shows the frequency.",
          "easy")


# Drawing the graph: choices a pupil makes on graph paper, which can be marked
# without seeing the drawing (teacher review, Dec 2026: the lesson is about
# drawing, so most items should be about drawing, not only reading).

def bg_axis(p: Pool):
    p.mcq("You are drawing a bar graph of test marks and the number of pupils who got each mark. What goes on the vertical axis?",
          "The number of pupils (the frequency)",
          ["The marks", "The names of the pupils", "The total of all the marks"],
          "The marks go along the horizontal axis. The vertical axis shows the frequency: how many pupils got each mark. "
          "The height of each bar is read from it.",
          "easy")


def bg_bar_height_cm(p: Pool):
    per_cm = p.rng.choice([2, 4, 5])
    cm = p.rng.choice([1.5, 2, 2.5, 3, 3.5, 4, 5, 6]) if per_cm == 2 else p.rng.randint(1, 6)
    f = int(cm * per_cm)
    p.numeric(f"Your scale is 1 cm to {per_cm} pupils. {f} pupils scored 7 marks. How tall should the bar for 7 marks be, in cm?",
              Fraction(f, per_cm),
              f"Each cm stands for {per_cm} pupils, so the height is {f} ÷ {per_cm} = {fmt(Fraction(f, per_cm))} cm.",
              "medium", tolerance=0.005, unit="cm")


def bg_squares(p: Pool):
    sq = p.rng.choice([2, 5])
    f = p.rng.randint(2, 9)
    p.numeric(f"On your graph paper, {sq} small squares stand for 1 pupil. {plural(f, 'pupil')} scored 5 marks. How many small squares tall is the bar for 5 marks?",
              sq * f,
              f"Each pupil is {sq} squares, so {f} pupils need {f} × {sq} = {sq * f} squares.",
              "easy")


def bg_scale_choice(p: Pool):
    biggest = p.rng.choice([18, 22, 24, 28, 36, 45])
    height = 10
    options = [1, 2, 3, 4, 5, 10]
    fit = [k for k in options if biggest / k <= height]
    best = fit[0]
    correct = f"1 cm to {plural(best, 'pupil')}"
    too_small = [f"1 cm to {plural(k, 'pupil')}" for k in options if k < best][-2:]
    too_big = [f"1 cm to {plural(k, 'pupil')}" for k in options if k > best + 1][:2]
    p.mcq(f"The largest frequency in your table is {biggest}. Your graph paper is {height} cm tall. Which scale fits the bars on the paper and makes them as tall as possible?",
          correct, too_small + too_big + ["1 cm to 20 pupils"],
          f"Divide the largest frequency by the height: {biggest} ÷ {height} = {fmt(Fraction(biggest, height))}. "
          f"You need at least that many pupils per cm, so take the next easy scale up: 1 cm to {best} pupils. "
          f"The tallest bar is then {fmt(Fraction(biggest, best))} cm.",
          "hard")


def bg_wrong_bar(p: Pool):
    marks, freqs = _bar_data(p.rng)
    i = p.rng.randrange(len(marks))
    drawn = list(freqs)
    drawn[i] = freqs[i] + p.rng.choice([-1, 1, 2]) if freqs[i] > 1 else freqs[i] + 2
    table = ", ".join(f"{x} marks: {f}" for x, f in zip(marks, freqs, strict=True))
    bars = ", ".join(f"{x} marks → {plural(d, 'unit')}" for x, d in zip(marks, drawn, strict=True))
    p.mcq(f"The frequency table is: {table}. A pupil drew the bars (1 unit = 1 pupil): {bars}. Which bar is drawn wrongly?",
          f"The bar for {marks[i]} marks",
          [f"The bar for {x} marks" for x in marks if x != marks[i]][:3] + ["None of them"],
          f"Check each bar against the table. {marks[i]} marks has a frequency of {freqs[i]}, but the bar is {plural(drawn[i], 'unit')} tall.",
          "medium")


def bg_first_step(p: Pool):
    p.mcq("You have a frequency table and want to draw a bar graph. What should you decide before drawing any bar?",
          "A scale for the vertical axis that fits the largest frequency",
          ["The colour of each bar", "Which bar should be the widest", "The mean of the marks"],
          "First draw and label the two axes and choose a scale that fits the largest frequency on the paper. "
          "Then draw bars of equal width, with equal gaps, to the right heights.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson: Bar chart practice (rainfall by year, vertical and horizontal)
# ---------------------------------------------------------------------------

def _rain(rng):
    start = rng.choice([2001, 2010, 2018])
    years = [start + i for i in range(rng.randint(4, 5))]
    while True:
        values = [rng.randrange(20, 61, 5) for _ in years]
        if len(set(values)) == len(values):
            return years, values


def _rain_text(years, values):
    return ", ".join(f"{y}: {v} cm" for y, v in zip(years, values, strict=True))


def bc_concept(p: Pool):
    p.mcq("A bar chart is a diagram made of...",
          "vertical or horizontal bars of equal width",
          ["circles divided into sectors", "points joined by straight lines", "pictures that each stand for a number"],
          "A bar chart is a diagram of vertical or horizontal bars of equal width. The height (or length) of each bar shows the value.",
          "easy")
    p.mcq("In a horizontal bar chart, what shows the size of each value?",
          "The length of the bar",
          ["The width of the bar", "The colour of the bar", "The gap between the bars"],
          "In a horizontal bar chart the bars go across the page, so the length of each bar shows the value. All bars still have the same width.",
          "easy")


def bc_read(p: Pool):
    years, values = _rain(p.rng)
    i = p.rng.randrange(len(years))
    p.numeric(f"A bar chart shows the rainfall in a town: {_rain_text(years, values)}. How much rain fell in {years[i]}, in cm?",
              values[i], f"Read the bar for {years[i]}: it reaches {values[i]} cm.", "easy", unit="cm")


def bc_highest(p: Pool):
    years, values = _rain(p.rng)
    best = years[values.index(max(values))]
    others = [str(y) for y in years if y != best]
    p.mcq(f"A bar chart shows the rainfall in a town: {_rain_text(years, values)}. Which year had the most rain?",
          str(best), others,
          f"The tallest (longest) bar is for {best}, with {max(values)} cm.", "easy")


def bc_diff(p: Pool):
    years, values = _rain(p.rng)
    hi, lo = max(values), min(values)
    p.numeric(f"A bar chart shows the rainfall in a town: {_rain_text(years, values)}. What is the difference between the highest and the lowest rainfall, in cm?",
              hi - lo, f"Highest = {hi} cm, lowest = {lo} cm. Difference = {hi} − {lo} = {hi - lo} cm.", "medium", unit="cm")


def bc_total(p: Pool):
    years, values = _rain(p.rng)
    p.numeric(f"A bar chart shows the rainfall in a town: {_rain_text(years, values)}. What was the total rainfall for all the years shown, in cm?",
              sum(values), f"Add all the bars: {' + '.join(map(str, values))} = {sum(values)} cm.", "medium", unit="cm")


def bc_mean(p: Pool):
    years, values = _rain(p.rng)
    m = Fraction(sum(values), len(values))
    p.numeric(f"A bar chart shows the rainfall in a town: {_rain_text(years, values)}. What was the mean yearly rainfall, in cm? Give your answer to 2 decimal places if needed.",
              m, f"Total = {sum(values)} cm over {len(values)} years. Mean = {sum(values)} ÷ {len(values)} = {fmt(m)} cm.",
              "hard", tolerance=0.005, unit="cm")


def bc_scale(p: Pool):
    scale = p.rng.choice([2, 5, 10])
    squares = p.rng.randint(3, 12)
    p.numeric(f"On a bar chart, 1 small square on the vertical axis stands for {scale} cm of rain. A bar is {squares} squares tall. How much rain does it show, in cm?",
              scale * squares, f"Each square is {scale} cm, so {squares} squares = {squares} × {scale} = {scale * squares} cm.",
              "medium", unit="cm")


# ---------------------------------------------------------------------------
# Lesson: Pie chart
# ---------------------------------------------------------------------------

DRINKS = ["Fanta", "Coca-Cola", "Pepsi", "Malt", "Sprite", "Asaana", "Sobolo"]


def _pie(rng):
    """Frequencies whose total divides 360 so every angle is a whole number."""
    totals = [d for d in (12, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120) if 360 % d == 0]
    while True:
        total = rng.choice(totals)
        k = rng.randint(3, 5)
        cuts = sorted(rng.sample(range(1, total), k - 1))
        freqs = [b - a for a, b in zip([0] + cuts, cuts + [total], strict=True)]
        if min(freqs) >= 2:
            items = rng.sample(DRINKS, k)
            return items, freqs, total


def _pie_text(items, freqs):
    return ", ".join(f"{i}: {f}" for i, f in zip(items, freqs, strict=True))


def pie_angle(p: Pool):
    items, freqs, total = _pie(p.rng)
    i = p.rng.randrange(len(items))
    ang = Fraction(freqs[i], total) * 360
    p.numeric(f"A JHS canteen sold these numbers of bottles in a week: {_pie_text(items, freqs)}. In a pie chart, what is the angle of the sector for {items[i]}, in degrees?",
              ang,
              f"Total bottles = {' + '.join(map(str, freqs))} = {total}. Angle = (frequency ÷ total) × 360° = ({freqs[i]} ÷ {total}) × 360° = {fmt(ang)}°.",
              "medium", unit="degrees")


def pie_total(p: Pool):
    items, freqs, total = _pie(p.rng)
    p.numeric(f"Before drawing a pie chart of drinks sold ({_pie_text(items, freqs)}), you first find the total. What is the total?",
              total, f"Add all the frequencies: {' + '.join(map(str, freqs))} = {total}.", "easy")


def pie_fraction(p: Pool):
    items, freqs, total = _pie(p.rng)
    i = p.rng.randrange(len(items))
    fr = Fraction(freqs[i], total)
    unsimpl = f"{freqs[i]}/{total}"
    correct = f"{fr.numerator}/{fr.denominator}"
    j = (i + 1) % len(items)
    other = Fraction(freqs[j], total)
    wrong = [f"{freqs[i]}/360", f"{freqs[i]}/{total + freqs[i]}", f"{other.numerator}/{other.denominator}",
             f"{freqs[i]}/{total - freqs[i]}"]
    p.mcq(f"A canteen sold these drinks: {_pie_text(items, freqs)}. What fraction of the drinks sold were {items[i]}? (in its simplest form)",
          correct, wrong,
          f"Fraction = {items[i]} ÷ total = {unsimpl}" + (f", which simplifies to {correct}." if unsimpl != correct else "."),
          "medium")


def pie_from_angle(p: Pool):
    total = p.rng.choice([36, 40, 45, 60, 72, 90, 120])
    step = 360 // total
    f = p.rng.randint(2, total // 3)
    ang = f * step
    p.numeric(f"A pie chart shows how {total} pupils travel to school. The sector for 'walking' has an angle of {ang}°. How many pupils walk to school?",
              f, f"Each pupil is 360° ÷ {total} = {step}°. Pupils who walk = {ang}° ÷ {step}° = {f}.", "hard")


def pie_percent(p: Pool):
    ang = p.rng.choice([36, 54, 72, 90, 108, 126, 144, 162, 180, 198, 216, 252, 270])
    pct = Fraction(ang, 360) * 100
    p.numeric(f"In a pie chart, a sector has an angle of {ang}°. What percentage of the whole does it show?",
              pct, f"Percentage = ({ang} ÷ 360) × 100% = {fmt(pct)}%.", "medium", tolerance=0.005, unit="%")


def pie_concept(p: Pool):
    p.mcq("The angles of all the sectors in a pie chart add up to...",
          "360°", ["180°", "100°", "90°"],
          "A pie chart is a full circle, and the angles at the centre of a circle add up to 360°.", "easy")
    p.mcq("Which instrument do you use to draw the angle of each sector in a pie chart?",
          "A protractor", ["A ruler only", "A set square", "A pair of dividers"],
          "After working out each angle, use a protractor at the centre of the circle to measure and draw it.", "easy")


def pie_check(p: Pool):
    items, freqs, total = _pie(p.rng)
    angs = [Fraction(f, total) * 360 for f in freqs]
    i = p.rng.randrange(len(items))
    rest = sum(a for j, a in enumerate(angs) if j != i)
    shown = ", ".join(f"{it}: {fmt(a)}°" for j, (it, a) in enumerate(zip(items, angs, strict=True)) if j != i)
    p.numeric(f"In a pie chart of drinks sold, the angles are {shown}, and the rest of the circle is {items[i]}. What is the angle for {items[i]}?",
              360 - rest, f"All the angles add up to 360°. Angle for {items[i]} = 360° − ({' + '.join(fmt(a) for j, a in enumerate(angs) if j != i)}) = 360° − {fmt(rest)}° = {fmt(360 - rest)}°.",
              "medium", unit="degrees")


# ---------------------------------------------------------------------------
# Lesson: Addition and subtraction of algebraic expressions
# ---------------------------------------------------------------------------

LETTERS = ["x", "y", "a", "b", "m", "n", "p", "q"]
SUP = {"2": "²", "3": "³"}


def term(coef: int, var: str) -> str:
    if coef == 0:
        return "0"
    if coef == 1:
        return var
    if coef == -1:
        return f"−{var}"
    return f"{'−' if coef < 0 else ''}{abs(coef)}{var}"


def _var(rng):
    kind = rng.choice(["single", "single", "square", "two", "three"])
    a, b, c = rng.sample(LETTERS, 3)
    if kind == "single":
        return a
    if kind == "square":
        return f"{a}²"
    if kind == "two":
        return f"{a}{b}"
    return f"{a}{b}²{c}"


def alg_add(p: Pool):
    v = _var(p.rng)
    a, b = p.rng.randint(1, 12), p.rng.randint(1, 12)
    s = a + b
    p.mcq(f"Simplify: {term(a, v)} + {term(b, v)}",
          term(s, v),
          [term(a * b, v), f"{s}{v}²" if "²" not in v else f"{s}{v[:-1]}⁴", term(s - 1, v) if s - 1 != 1 else term(s + 1, v), f"{a}{b}{v}"],
          f"{term(a, v)} and {term(b, v)} are like terms (same letters, same powers), so add the coefficients only: ({a} + {b}){v} = {term(s, v)}. The letters do not change.",
          "easy")


def alg_sub(p: Pool):
    v = _var(p.rng)
    a, b = p.rng.randint(2, 15), p.rng.randint(1, 15)
    d = a - b
    if d == 0:
        return
    p.mcq(f"Simplify: {term(a, v)} − {term(b, v)}",
          term(d, v),
          [term(-d, v), term(a + b, v), fmt(d), term(d + 1, v) if d + 1 != 0 else term(d - 1, v)],
          f"These are like terms, so subtract the coefficients: ({a} − {b}){v} = {term(d, v)}.",
          "easy" if d > 0 else "medium")


def alg_unlike(p: Pool):
    a, b = p.rng.sample(LETTERS[:4], 2)
    c1, c2 = p.rng.randint(2, 9), p.rng.randint(2, 9)
    pair = p.rng.choice([(f"{a}²", a), (a, b), (f"{a}{b}", a)])
    expr = f"{term(c1, pair[0])} + {term(c2, pair[1])}"
    p.mcq(f"Simplify: {expr}",
          "It cannot be simplified",
          [term(c1 + c2, pair[0]), term(c1 + c2, pair[1]), term(c1 * c2, pair[0] + pair[1])],
          f"{term(c1, pair[0])} and {term(c2, pair[1])} are unlike terms (different letters or different powers). Only like terms can be added, so the expression stays as {expr}.",
          "medium")


def alg_three(p: Pool):
    v = _var(p.rng)
    a, b, c = p.rng.randint(2, 10), p.rng.randint(2, 10), p.rng.randint(1, 9)
    s = a + b - c
    if s == 0:
        return
    p.mcq(f"Simplify: {term(a, v)} + {term(b, v)} − {term(c, v)}",
          term(s, v),
          [term(a + b + c, v), term(a - b - c, v) if a - b - c != 0 else term(s + 2, v), term(s, v) + "²" if "²" not in v else term(s + 1, v)],
          f"All three are like terms. Work out the coefficients: {a} + {b} − {c} = {s}. Answer: {term(s, v)}.",
          "medium")


def alg_mixed(p: Pool):
    x, y = p.rng.sample(["x", "y", "a", "b"], 2)
    a, b, c, d = (p.rng.randint(1, 9) for _ in range(4))
    sx, sy = a + c, b - d
    if sy == 0:
        return
    ans = f"{term(sx, x)} {'+' if sy > 0 else '−'} {term(abs(sy), y)}"
    p.mcq(f"Simplify: {term(a, x)} + {term(b, y)} + {term(c, x)} − {term(d, y)}",
          ans,
          [f"{term(sx + sy, x + y)}", f"{term(sx, x)} + {term(b + d, y)}",
           f"{term(a + b, x)} {'−' if c - d < 0 else '+'} {term(abs(c - d), y) if c - d else term(c, y)}",
           f"{term(sx, x)} {'−' if sy > 0 else '+'} {term(abs(sy), y)}"],
          f"Group the like terms: ({a}{x} + {c}{x}) + ({b}{y} − {d}{y}) = {term(sx, x)} {'+' if sy > 0 else '−'} {term(abs(sy), y)}. The {x}-terms and {y}-terms cannot be combined with each other.",
          "hard")


def alg_coef(p: Pool):
    v = _var(p.rng)
    a, b, c = p.rng.randint(3, 15), p.rng.randint(1, 12), p.rng.randint(1, 10)
    s = a - b + c
    p.numeric(f"Simplify {term(a, v)} − {term(b, v)} + {term(c, v)}. What number (coefficient) is in front of {v} in your answer?",
              s, f"Like terms: {a} − {b} + {c} = {fmt(s)}, so the answer is {term(s, v)} and the coefficient is {fmt(s)}.", "medium")


def alg_evaluate(p: Pool):
    v = p.rng.choice(["x", "a", "m"])
    a, b = p.rng.randint(2, 9), p.rng.randint(1, 9)
    val = p.rng.randint(2, 6)
    s = a + b
    p.numeric(f"Simplify {a}{v} + {b}{v}, then find its value when {v} = {val}.",
              s * val, f"{a}{v} + {b}{v} = {s}{v}. When {v} = {val}: {s} × {val} = {s * val}.", "medium")


def alg_like_terms(p: Pool):
    a, b = p.rng.sample(["x", "y", "p", "q"], 2)
    c1, c2 = p.rng.randint(2, 9), p.rng.randint(2, 9)
    correct = f"{c1}{a}{b} and {c2}{b}{a}"
    p.mcq("Which pair are like terms?",
          correct,
          [f"{c1}{a} and {c2}{a}²", f"{c1}{a} and {c2}{b}", f"{c1}{a}²{b} and {c2}{a}{b}²"],
          f"Like terms have exactly the same letters with the same powers. {a}{b} and {b}{a} are the same ({a} × {b} = {b} × {a}), so {correct} are like terms.",
          "medium")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

LESSONS = [
    ("jhs_math_algebra_add_subtract", "alg", "Addition and Subtraction of Algebraic Expressions",
     [alg_add, alg_sub, alg_unlike, alg_three, alg_mixed, alg_coef, alg_evaluate, alg_like_terms]),
    ("jhs_math_stats_intro", "stats-intro", "Introduction to Statistics",
     [intro_definitions, intro_tally_count, intro_count_value, intro_total, intro_grouped_class,
      intro_grouped_count, intro_raw_to_grouped]),
    ("jhs_math_stats_mode", "mode", "Finding the Mode",
     [mode_single, mode_bimodal, mode_none, mode_table, mode_word, mode_concept]),
    ("jhs_math_stats_median", "median", "Finding the Median",
     [median_odd, median_even, median_trap, median_first_step, median_position, median_word]),
    ("jhs_math_stats_mean", "mean", "Finding the Mean",
     [mean_basic, mean_decimal, mean_money, mean_missing, mean_total, mean_concept, mean_wrong_divisor]),
    ("jhs_math_stats_central_tendency", "central", "Measures of Central Tendency",
     [ct_sum_f, ct_sum_fx, ct_mean, ct_mode, ct_median, ct_concept]),
    ("jhs_math_stats_bar_graph", "bar-graph", "Drawing a Bar Graph",
     [bg_axis, bg_bar_height_cm, bg_squares, bg_scale_choice, bg_wrong_bar, bg_first_step, bg_concept,
      bg_bar_height_cm, bg_squares, bg_scale_choice, bg_wrong_bar, bg_mode, bg_compare, bg_median]),
    ("jhs_math_stats_bar_chart", "bar-chart", "Bar Chart Practice",
     [bc_concept, bc_read, bc_highest, bc_diff, bc_total, bc_mean, bc_scale]),
    ("jhs_math_stats_pie_chart", "pie", "Representing Data on a Pie Chart",
     [pie_angle, pie_total, pie_fraction, pie_from_angle, pie_percent, pie_concept, pie_check]),
]


def build() -> dict[str, str]:
    """Return {filename: content} for every output file."""
    files: dict[str, str] = {}
    review_rows = []
    for i, (slug, prefix, title, makers) in enumerate(LESSONS):
        rng = random.Random(SEED + i)
        pool = Pool(slug, f"jhs-math-{prefix}", rng)
        fill(pool, makers)
        doc = {
            "course": COURSE,
            "lesson_slug": slug,
            "lesson_title": title,
            "review_status": "pending_review",
            "source": SOURCE,
            "questions_per_attempt": 10,
            "pass_mark_percent": 70,
            "questions": pool.questions,
        }
        files[f"{slug}.json"] = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        for q in pool.questions:
            if q["type"] == "mcq":
                options = " | ".join(f"{chr(65 + k)}) {o}" for k, o in enumerate(q["options"]))
                answer = f"{chr(65 + q['correct_index'])}) {q['options'][q['correct_index']]}"
            else:
                options = "(pupil types a number)"
                answer = fmt(q["answer"]) + (f" {q['unit']}" if q.get("unit") else "")
            review_rows.append([title, q["id"], q["type"], q["difficulty"], q["question"], options, answer,
                                q["explanation"], "", ""])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["lesson", "id", "type", "difficulty", "question", "options", "correct_answer",
                "worked_solution", "teacher_decision (approve / fix / remove)", "teacher_note"])
    w.writerows(review_rows)
    files["teacher_review.csv"] = "﻿" + buf.getvalue()  # BOM so Excel opens ₵ and ² correctly
    return files


def verify(files: dict[str, str]) -> None:
    """Independent re-checks of answer keys that are easy to get wrong."""
    for name, content in files.items():
        if not name.endswith(".json"):
            continue
        doc = json.loads(content)
        qs = doc["questions"]
        assert len(qs) >= POOL_MIN, (name, len(qs))
        assert len({q["id"] for q in qs}) == len(qs)
        for q in qs:
            assert q["explanation"].strip(), q["id"]
            if q["type"] == "mcq":
                assert len(q["options"]) == 4 and len(set(q["options"])) == 4, q["id"]
                assert 0 <= q["correct_index"] < 4
            else:
                assert isinstance(q["answer"], (int, float)), q["id"]
            if q["question"].startswith("Find the median of: "):
                nums = [float(x) for x in q["question"].split(": ", 1)[1].split(", ")]
                if q["type"] == "numeric":
                    assert abs(median(nums) - q["answer"]) < 1e-9, q["id"]
            if q["question"].startswith("Find the mean of: ") and q["type"] == "numeric":
                nums = [float(x) for x in q["question"].split(": ", 1)[1].split(".")[0].split(", ")]
                assert abs(sum(nums) / len(nums) - q["answer"]) < 0.01, q["id"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the files on disk")
    args = ap.parse_args()
    files = build()
    verify(files)
    if args.check:
        stale = [n for n, c in files.items() if not (OUT_DIR / n).exists() or (OUT_DIR / n).read_bytes().decode("utf-8") != c]
        if stale:
            print("Out of date:", ", ".join(stale))
            return 1
        print("Assignment pools are up to date.")
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for n, c in files.items():
        (OUT_DIR / n).write_text(c, encoding="utf-8", newline="\n")
    total = sum(len(json.loads(c)["questions"]) for n, c in files.items() if n.endswith(".json"))
    print(f"Wrote {len(files)} files to {OUT_DIR} ({total} questions).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
