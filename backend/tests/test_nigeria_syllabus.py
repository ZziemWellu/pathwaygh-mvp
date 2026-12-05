"""The Nigeria syllabus map (data/syllabus/ng.json, issue #116, section 1):
its shape matches Ghana's, and everything that reads the maps (the coverage
report, unit names, the lesson editor's topic list) loads it too."""

import json
from pathlib import Path

from models.course import Course, Lesson
from modules.assignments.service import lesson_unit, unit_name_for
from modules.content.syllabus import countries, is_topic, syllabus, topic_index
from tests.test_admin import _admin_headers

NG_FILE = Path(__file__).resolve().parents[1] / "data" / "syllabus" / "ng.json"


def test_the_map_has_the_three_jss_years_and_three_subjects():
    data = json.loads(NG_FILE.read_text(encoding="utf-8"))
    assert data["country"] == "NG" and data["note"].strip()
    assert [level["id"] for level in data["levels"]] == ["jss1", "jss2", "jss3"]
    for level in data["levels"]:
        assert (level["level"], level["exam"], level["curriculum"]) == ("jhs", "BECE", "NERDC 9-year Basic Education Curriculum")
        assert [s["name"] for s in level["subjects"]] == ["Mathematics", "English Studies", "Basic Science"]
        for subject in level["subjects"]:
            assert subject["id"] == f"ng.{level['id']}.{subject['id'].split('.')[-1]}"
            assert subject["sources"] and all(key in data["sources"] for key in subject["sources"])
            for strand in subject["strands"]:
                assert strand["id"].startswith(subject["id"] + ".") and isinstance(strand["provisional"], bool)
                for topic in strand["topics"]:
                    assert topic["id"].startswith(strand["id"] + ".")
                    assert topic["priority"] in (1, 2, 3) and isinstance(topic["provisional"], bool)
    maths = data["levels"][0]["subjects"][0]
    assert [s["name"] for s in maths["strands"]] == [
        "Number and Numeration", "Basic Operations", "Algebraic Processes", "Mensuration and Geometry", "Everyday Statistics",
    ]
    assert "ng.jss1.maths.number.whole-numbers" in topic_index()
    science = data["levels"][0]["subjects"][2]
    assert [s["name"] for s in science["strands"]][:2] == ["Learning About Our Environment", "You and Energy"]


def test_verification_is_stated_honestly():
    data = syllabus("NG")
    for key, source in data["sources"].items():
        assert source["url"].startswith("https://")
        # A source marked checked says what was checked.
        assert not source["checked"] or source.get("checked_note"), key
    # The exam board's syllabus could not be read, and the map says so.
    assert data["sources"]["neco_bece"]["checked"] is False
    assert "NECO" in data["note"]
    # Concord isn't named in the NERDC English Studies document.
    assert topic_index()["ng.jss1.english.grammar.concord"]["topic"]["provisional"] is True


def test_topic_ids_are_unique_across_countries():
    assert countries() == ["GH", "NG"]
    all_ids = []
    for code in countries():
        data = syllabus(code)
        all_ids += [t["id"] for level in data["levels"] for s in level["subjects"] for st in s["strands"] for t in st["topics"]]
    assert len(all_ids) == len(set(all_ids)) == len(topic_index())
    assert all(topic_index()[i]["country"] == "NG" for i in all_ids if i.startswith("ng."))
    assert syllabus() is syllabus("GH") and syllabus("xx") is None


def test_a_nigerian_lessons_unit_comes_from_the_nigeria_map():
    lesson = Lesson(slug="x", title="x", syllabus_topic="ng.jss1.maths.algebra.simple-equations")
    assert lesson_unit(lesson) == {"id": "ng.jss1.maths.algebra", "name": "Algebraic Processes"}
    assert unit_name_for("ng.jss1.science.energy") == "You and Energy"
    assert is_topic("ng.jss2.english.reading.word-meanings")


def test_the_editor_and_coverage_load_the_nigeria_map(client, db_session):
    headers = _admin_headers(client, db_session)
    assert client.get("/api/content/syllabus", headers=headers).json()["country"] == "GH"
    assert client.get("/api/content/syllabus", params={"country": "NG"}, headers=headers).json()["country"] == "NG"
    assert client.get("/api/content/syllabus", params={"country": "SL"}, headers=headers).status_code == 404

    course = Course(slug="ng-x", title="X", level="jhs", country="NG")
    db_session.add(course)
    db_session.flush()
    lesson = Lesson(course_id=course.id, slug="ng-x-1", title="One", lesson_type="text", content="x", order_index=0)
    db_session.add(lesson)
    db_session.commit()
    got = client.get(f"/api/admin/lessons/{lesson.id}", headers=headers).json()
    assert got["course_country"] == "NG"
    body = {k: got[k] for k in ("course_id", "slug", "title", "lesson_type", "order_index", "content")}
    saved = client.put(f"/api/admin/lessons/{lesson.id}", json={**body, "syllabus_topic": "ng.jss1.maths.number.fractions"}, headers=headers)
    assert saved.status_code == 200, saved.text

    report = client.get("/api/content/coverage", headers=headers).json()
    topics = {t["id"]: t for level in report["levels"] for s in level["subjects"] for st in s["strands"] for t in st["topics"]}
    assert topics["ng.jss1.maths.number.fractions"]["lessons"] == {"live": 1, "draft": 0}
    assert "ng.jss1.maths.number.fractions" not in report["unknown_tags"]
    nigeria = [level for level in report["levels"] if level["country"] == "NG"]
    assert nigeria[0]["subjects"][0]["sources"][0]["publisher"].startswith("NERDC")
