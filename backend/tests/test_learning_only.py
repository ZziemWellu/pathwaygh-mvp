"""Learning Hotspot is learning-only: the removed features' APIs are gone,
and their tables are kept (dropped by a later migration, after one term)."""

import pytest
from sqlalchemy import inspect

from main import app


@pytest.mark.parametrize(
    "path",
    [
        "/api/explore/careers",
        "/api/plan/study-plans",
        "/api/community/",
        "/api/school-choice/draft",
        "/api/qa/questions",
        "/api/live/rooms",
        "/api/impact/overview",
        "/api/paths/",
        "/api/recommendations/",
        "/api/knowledge_graph/",
        "/api/activity/",
        "/api/analytics/",
        "/api/careers",
        "/api/profile/saved/careers",
    ],
)
def test_removed_features_are_not_served(client, auth_headers, path):
    headers, _ = auth_headers
    assert client.get(path, headers=headers).status_code in (404, 405)


def test_no_route_remains_under_a_removed_prefix():
    removed = ("/api/explore", "/api/plan", "/api/community", "/api/school-choice", "/api/qa", "/api/live", "/api/impact", "/api/careers")
    paths = [getattr(route, "path", "") for route in app.routes]
    assert not [p for p in paths if p.startswith(removed)]


def test_removed_features_tables_are_kept_for_now(db_session):
    tables = set(inspect(db_session.get_bind()).get_table_names())
    assert {"plans", "peer_questions", "peer_answers", "peer_content_reports"} <= tables
