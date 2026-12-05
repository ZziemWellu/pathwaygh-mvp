"""The syllabus maps (data/syllabus/<country>.json, e.g. gh.json and ng.json):
levels, subjects, strands and topics, each with an id that lessons and
practice questions are tagged with.

Topic ids are unique across countries (Nigeria's start with "ng."), so one
index covers every map: a lesson's topic says which country's map it is in.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

SYLLABUS_DIR = Path(__file__).resolve().parents[2] / "data" / "syllabus"
DEFAULT_COUNTRY = "GH"


@lru_cache(maxsize=1)
def syllabi() -> dict:
    """{country code: map} for every file in data/syllabus/, Ghana first."""
    maps = {}
    for path in sorted(SYLLABUS_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        maps[data["country"]] = data
    return dict(sorted(maps.items(), key=lambda item: (item[0] != DEFAULT_COUNTRY, item[0])))


def countries() -> list:
    return list(syllabi())


def syllabus(country: Optional[str] = None) -> Optional[dict]:
    """One country's map (Ghana's by default); None if it has none yet."""
    return syllabi().get((country or DEFAULT_COUNTRY).upper())


@lru_cache(maxsize=1)
def topic_index() -> dict:
    """{topic id: {topic, strand, subject, level, country}} for every topic in every map."""
    index = {}
    for country, data in syllabi().items():
        for level in data["levels"]:
            for subject in level["subjects"]:
                for strand in subject["strands"]:
                    for topic in strand["topics"]:
                        index[topic["id"]] = {"topic": topic, "strand": strand, "subject": subject, "level": level, "country": country}
    return index


def is_topic(topic_id) -> bool:
    return topic_id in topic_index()
