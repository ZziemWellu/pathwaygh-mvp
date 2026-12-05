"""The Nigeria JSS draft courses (issue #116): the lessons in
data/courses/drafts/ng_*.md, their assignment pools in data/assignments/ng/
and the templates in modules/assignments/templates/ng_jss_*.py."""

import importlib.util
import json
import re
from fractions import Fraction
from pathlib import Path

import pytest

from modules.assignments import templates
from modules.assignments.templates import ng_jss_maths
from modules.content.importer import BANNED, parse_lessons_markdown
from modules.content.syllabus import topic_index

BACKEND = Path(__file__).resolve().parents[1]
DRAFTS_DIR = BACKEND / "data" / "courses" / "drafts"
NG_POOLS = BACKEND / "data" / "assignments" / "ng"
MATHS_POOLS = NG_POOLS / "ng-jss-mathematics"


def _load_script(name):
    spec = importlib.util.spec_from_file_location(name, BACKEND / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lessons_in(filename):
    result = parse_lessons_markdown((DRAFTS_DIR / filename).read_bytes(), set(), {})
    assert result.errors == [], result.errors
    return result


# --- JSS Mathematics: lessons --------------------------------------------------------


def test_the_maths_course_has_ten_tagged_lessons_over_the_five_strands():
    result = lessons_in("ng_jss_mathematics.md")
    assert result.new_courses == [{
        "slug": "ng-jss-mathematics", "title": "JSS Mathematics", "level": "jhs",
        "description": result.new_courses[0]["description"],
    }]
    lessons = result.items
    assert len(lessons) == 10
    strands = set()
    for lesson in lessons:
        body = lesson["content"]
        # An explanation, a worked example, and a Try it with its answers.
        assert "## Worked example" in body and "## Try it" in body and "Answer" in body.split("## Try it")[1], lesson["slug"]
        entry = topic_index()[lesson["syllabus_topic"]]
        assert entry["country"] == "NG" and entry["subject"]["name"] == "Mathematics"
        strands.add(entry["strand"]["name"])
        assert lesson["licence"] == "original"
    assert strands == {"Number and Numeration", "Basic Operations", "Algebraic Processes", "Mensuration and Geometry", "Everyday Statistics"}


def test_each_unit_is_one_strand_of_one_class():
    """A unit is a strand id, and Nigeria's strands are per class: keep each
    strand's lessons in one class, so Class progress never offers two units
    with the same name."""
    lessons = lessons_in("ng_jss_mathematics.md").items
    by_name = {}
    for lesson in lessons:
        strand = topic_index()[lesson["syllabus_topic"]]["strand"]
        by_name.setdefault(strand["name"], set()).add(strand["id"])
    assert all(len(ids) == 1 for ids in by_name.values()), by_name


def test_the_lessons_use_nigerian_context_and_no_banned_words():
    text = (DRAFTS_DIR / "ng_jss_mathematics.md").read_text(encoding="utf-8")
    assert "₦" in text and "GH₵" not in text and "cedi" not in text.lower()
    for place in ("Lagos", "Kano", "Enugu", "Ibadan"):
        assert place in text
    for pattern, _ in BANNED:
        assert not pattern.search(text)
    assert "In this lesson we will" not in text


# --- JSS Mathematics: pools and templates ---------------------------------------------

maths_builder = _load_script("build_assignments_ng_jss_maths")
MATHS_FILES = sorted(MATHS_POOLS.glob("*.json"))


def test_committed_maths_pools_match_the_generator():
    files = maths_builder.build()
    maths_builder.verify(files)
    assert set(files) == {p.name for p in MATHS_POOLS.iterdir()}
    for name, content in files.items():
        on_disk = (MATHS_POOLS / name).read_bytes().decode("utf-8")
        assert on_disk == content, f"{name} is out of date: run python scripts/build_assignments_ng_jss_maths.py"


def test_every_maths_lesson_has_a_pool_and_templates():
    lesson_slugs = [lesson["slug"] for lesson in lessons_in("ng_jss_mathematics.md").items]
    assert [slug for slug, *_ in ng_jss_maths.LESSONS] == lesson_slugs
    assert {json.loads(p.read_text(encoding="utf-8"))["lesson_slug"] for p in MATHS_FILES} == set(lesson_slugs)
    for slug in lesson_slugs:
        assert len(templates.for_lesson(slug)) >= 3, slug


@pytest.mark.parametrize("path", MATHS_FILES, ids=lambda p: p.stem)
def test_maths_pool_rules(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    questions = doc["questions"]
    assert doc["course"] == "ng-jss-mathematics"
    # Drafts until a Nigerian teacher signs them off.
    assert doc["review_status"] == "pending_review" and "Not yet checked" in doc["source"]
    assert doc["pass_mark_percent"] == 70 and doc["questions_per_attempt"] == 10
    assert len(questions) >= 12
    assert all(q["type"] == "mcq" for q in questions)
    assert len({q["question"] for q in questions}) == len(questions)
    for q in questions:
        assert q["id"].startswith("ng-jss-math-"), q["id"]
        assert q["question"].strip() and q["explanation"].strip(), q["id"]
        assert q["difficulty"] in {"easy", "medium", "hard"}, q["id"]
        assert len(q["options"]) == 4 and len(set(q["options"])) == 4, q["id"]
        assert 0 <= q["correct_index"] < 4, q["id"]
        # The worked explanation names the right answer, and money is in naira.
        assert "GH₵" not in q["question"] + q["explanation"], q["id"]


def test_every_ng_maths_template_makes_answers_in_code():
    ng = [t for t in templates.TEMPLATES.values() if t.id.startswith("ng-jss-math-")]
    assert len(ng) >= 30
    for template in ng:
        assert template.difficulty in {"easy", "medium", "hard"}
        seen = set()
        for n in range(60):
            q = templates.generate(template.id, f"check:{n}")
            assert q is not None and q.explanation.strip(), template.id
            assert isinstance(q.answer, float) and 0 <= q.tolerance <= 0.005, template.id
            assert "GH₵" not in q.question
            seen.add(q.question)
        # New numbers on (almost) every attempt.
        assert len(seen) >= 10, template.id


def _instances(template_id, count=150):
    return [templates.generate(template_id, f"recheck:{n}") for n in range(count)]


def _num(text):
    return int(text.replace(",", "").replace("−", "-"))


def test_template_answers_recomputed_independently():
    """Re-derive the answer from the question text for the templates where
    that's easy, as a second check on the makers' arithmetic."""
    for q in _instances("ng-jss-math-equations:eq_two_step"):
        a, b, c = map(_num, re.match(r"Solve: (\d+)x \+ (\d+) = (−?\d+)$", q.question).groups())
        assert a * q.answer + b == c
    for q in _instances("ng-jss-math-equations:eq_both_sides"):
        a, b, c, d = map(_num, re.match(r"Solve: (\d+)x \+ (\d+) = (\d+)x \+ (\d+)$", q.question).groups())
        assert a * q.answer + b == c * q.answer + d
    for q in _instances("ng-jss-math-fractions:fr_percent_of"):
        pct, amount = re.search(r"saved (\d+)% of ₦([\d,]+)", q.question).groups()
        assert Fraction(_num(amount) * int(pct), 100) == Fraction(q.answer).limit_denominator(100)
    for q in _instances("ng-jss-math-money:tr_simple_interest"):
        principal, rate, years = re.search(r"saves ₦([\d,]+) .* pays (\d+)% .* in (\d+) years", q.question).groups()
        assert _num(principal) * int(rate) * int(years) / 100 == q.answer
    for q in _instances("ng-jss-math-angles:an_at_point"):
        a, b = map(int, re.search(r"are (\d+)° and (\d+)°", q.question).groups())
        assert a + b + q.answer == 360
    for q in _instances("ng-jss-math-averages:ct_mean"):
        nums = [int(x) for x in q.question.split(": ")[1].split(".")[0].split(", ")]
        assert sum(nums) / len(nums) == q.answer
    for q in _instances("ng-jss-math-pie:pie_angle"):
        table = dict((k.strip(), int(v)) for k, v in (part.split(": ") for part in re.search(r"\((.*)\)\. What", q.question).group(1).split("; ")))
        item = re.search(r"sector for (.*) have\?", q.question).group(1)
        assert abs(table[item] / sum(table.values()) * 360 - q.answer) < 1e-6
    for q in _instances("ng-jss-math-approx:ap_decimal_places"):
        value, places = re.match(r"Write ([\d.]+) correct to (\d) decimal", q.question).groups()
        from decimal import ROUND_HALF_UP, Decimal
        expected = Decimal(value).quantize(Decimal(1).scaleb(-int(places)), rounding=ROUND_HALF_UP)
        assert float(expected) == q.answer


def test_the_maths_mcqs_have_one_right_answer():
    """Spot checks that a distractor is never also right."""
    for path in MATHS_FILES:
        for q in json.loads(path.read_text(encoding="utf-8"))["questions"]:
            right = q["options"][q["correct_index"]]
            if q["question"].startswith("Which fraction is equivalent to "):
                a, b = map(int, re.search(r"to (\d+)/(\d+)\?", q["question"]).groups())
                for option in q["options"]:
                    n, d = map(int, option.split("/"))
                    assert (Fraction(n, d) == Fraction(a, b)) == (option == right), q["id"]
            if q["question"].startswith("Reduce "):
                n, d = map(int, re.search(r"Reduce (\d+)/(\d+)", q["question"]).groups())
                lowest = Fraction(n, d)
                assert right == f"{lowest.numerator}/{lowest.denominator}", q["id"]
            if q["question"].startswith("What type of angle is"):
                a = int(re.search(r"is (\d+)°", q["question"]).group(1))
                assert right == ("acute" if a < 90 else "obtuse" if a < 180 else "reflex"), q["id"]


# --- JSS English Studies and Basic Science ---------------------------------------------

written_builder = _load_script("build_assignments_ng_jss_written")
WRITTEN = [
    # (draft file, course slug, course title, subject name, question id prefix, strand names)
    pytest.param("ng_jss_english.md", "ng-jss-english", "JSS English Studies", "English Studies", "ng-jss-eng-",
                 {"Grammatical Accuracy", "Reading", "Writing", "Literature"}, id="english"),
    pytest.param("ng_jss_basic_science.md", "ng-jss-basic-science", "JSS Basic Science", "Basic Science", "ng-jss-sci-",
                 {"Learning About Our Environment", "You and Energy", "Science and Development"}, id="science"),
]


@pytest.mark.parametrize("filename,course,title,subject,prefix,strands", WRITTEN)
def test_the_written_courses_have_six_tagged_lessons(filename, course, title, subject, prefix, strands):
    result = lessons_in(filename)
    assert [(c["slug"], c["title"], c["level"]) for c in result.new_courses] == [(course, title, "jhs")]
    lessons = result.items
    assert len(lessons) == 6
    by_name = {}
    for lesson in lessons:
        body = lesson["content"]
        assert "## Worked example" in body and "## Try it" in body and "Answer" in body.split("## Try it")[1], lesson["slug"]
        entry = topic_index()[lesson["syllabus_topic"]]
        assert entry["country"] == "NG" and entry["subject"]["name"] == subject, lesson["slug"]
        by_name.setdefault(entry["strand"]["name"], set()).add(entry["strand"]["id"])
    assert set(by_name) == strands
    assert all(len(ids) == 1 for ids in by_name.values()), by_name
    text = (DRAFTS_DIR / filename).read_text(encoding="utf-8")
    for pattern, _ in BANNED:
        assert not pattern.search(text)
    assert "GH₵" not in text and "cedi" not in text.lower() and "In this lesson we will" not in text


def test_committed_written_pools_match_the_generator():
    files = written_builder.build()
    on_disk = {p.relative_to(NG_POOLS).as_posix() for course in ("ng-jss-english", "ng-jss-basic-science")
               for p in (NG_POOLS / course).iterdir()}
    assert set(files) == on_disk
    for name, content in files.items():
        assert (NG_POOLS / name).read_bytes().decode("utf-8") == content, \
            f"{name} is out of date: run python scripts/build_assignments_ng_jss_written.py"


@pytest.mark.parametrize("filename,course,title,subject,prefix,strands", WRITTEN)
def test_written_pool_rules(filename, course, title, subject, prefix, strands):
    lesson_slugs = [lesson["slug"] for lesson in lessons_in(filename).items]
    pools = {}
    for path in sorted((NG_POOLS / course).glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        pools[doc["lesson_slug"]] = doc
    assert set(pools) == set(lesson_slugs)
    seen_questions = set()
    for slug, doc in pools.items():
        questions = doc["questions"]
        assert doc["course"] == course
        assert doc["review_status"] == "pending_review" and "Not yet checked" in doc["source"]
        assert doc["pass_mark_percent"] == 70 and doc["questions_per_attempt"] == 10
        # At least 30 multiple choice questions per lesson (issue #116).
        assert len(questions) >= 30, slug
        for q in questions:
            assert q["type"] == "mcq" and q["id"].startswith(prefix), q["id"]
            assert q["question"] not in seen_questions, q["id"]
            seen_questions.add(q["question"])
            assert q["explanation"].strip() and q["difficulty"] in {"easy", "medium", "hard"}, q["id"]
            assert len(q["options"]) == 4 and len(set(q["options"])) == 4 and 0 <= q["correct_index"] < 4, q["id"]
            assert "GH₵" not in q["question"] + q["explanation"], q["id"]
        assert len({q["difficulty"] for q in questions}) >= 2, slug


def test_gravitation_templates_use_weight_equals_mass_times_g():
    ids = sorted(t.id for t in templates.for_lesson("ng-jss-science-gravitation"))
    assert ids == ["ng-jss-sci-gravity:gr_mass", "ng-jss-sci-gravity:gr_moon_weight", "ng-jss-sci-gravity:gr_weight"]
    for q in _instances("ng-jss-sci-gravity:gr_weight"):
        assert _num(re.search(r"mass of (\d+) kg", q.question).group(1)) * 10 == q.answer
    for q in _instances("ng-jss-sci-gravity:gr_mass"):
        assert _num(re.search(r"weighs (\d+) N", q.question).group(1)) / 10 == q.answer
    for q in _instances("ng-jss-sci-gravity:gr_moon_weight"):
        assert abs(_num(re.search(r"mass (\d+) kg", q.question).group(1)) * 1.6 - q.answer) < 1e-9
    for template_id in ids:
        assert len({q.question for q in _instances(template_id, 60)}) >= 5, template_id
