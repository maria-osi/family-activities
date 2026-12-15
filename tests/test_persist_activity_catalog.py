import logging
import sqlite3
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
)
from family_culture_bot.application.persist_activity_catalog import (
    PersistedActivitySource,
)
from family_culture_bot.domain.retention import CATALOG_RETENTION_DAYS
from family_culture_bot.infrastructure.sqlite.activity_catalog import (
    SqliteActivityCatalog,
)
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase

TODAY = date(2026, 12, 15)
KEY = "madrid_agenda"


def activity(name: str, start: date, end: date | None = None, **extra: object):
    return CulturalActivitySummary(
        title=name,
        start_date=start,
        end_date=end,
        venue="Sala",
        area="Centro",
        source="Agenda",
        source_url=f"https://example.test/{name}",
        **extra,
    )


class FakeSource:
    def __init__(self) -> None:
        self.activities: tuple[CulturalActivitySummary, ...] = ()
        self.fails = False

    def find_cultural_activities(self) -> ActivitySearchResult:
        if self.fails:
            raise ActivitySourceError
        return ActivitySearchResult(self.activities, rejected_count=2)


def build(tmp_path: Path):
    path = tmp_path / "bot.db"
    catalog = SqliteActivityCatalog(SqliteDatabase(path))
    source = FakeSource()
    persisted = PersistedActivitySource(
        source, catalog, source_key=KEY, today=lambda: TODAY
    )
    return persisted, source, catalog, path


def test_successful_read_updates_catalog_without_duplicates(tmp_path: Path) -> None:
    persisted, source, catalog, path = build(tmp_path)
    first = activity("a", TODAY)
    second = activity("b", TODAY)
    source.activities = (first, second)
    assert persisted.find_cultural_activities().activities == (first, second)

    changed = replace(first, venue="Otra sala")
    new = activity("c", TODAY + timedelta(days=1))
    source.activities = (changed, new, new)
    result = persisted.find_cultural_activities()

    assert result.activities == (changed, new, new)
    assert result.rejected_count == 2
    stored = catalog.find_source_activities(KEY)
    assert sorted(item.title for item in stored) == ["a", "c"]
    assert next(item for item in stored if item.title == "a").venue == "Otra sala"
    with sqlite3.connect(path) as connection:
        rows = connection.execute("SELECT count(*) FROM activity_catalog").fetchone()
    assert rows == (2,)


def test_failed_source_returns_stored_activities_marked_as_failed(
    tmp_path: Path,
) -> None:
    persisted, source, _, _ = build(tmp_path)
    source.fails = True
    with pytest.raises(ActivitySourceError):
        persisted.find_cultural_activities()
    source.fails = False
    stored = activity("a", TODAY)
    source.activities = (stored,)
    persisted.find_cultural_activities()

    source.fails = True
    result = persisted.find_cultural_activities()

    assert result.activities == (stored,)
    assert result.failed_source_count == 1


def test_next_read_removes_activities_past_retention(tmp_path: Path) -> None:
    persisted, source, catalog, _ = build(tmp_path)
    cutoff = TODAY - timedelta(days=CATALOG_RETENTION_DAYS)
    expired = activity("old", cutoff - timedelta(days=1))
    within = activity("keep", cutoff - timedelta(days=3), end=cutoff)
    source.activities = (expired, within)
    persisted.find_cultural_activities()

    assert [item.title for item in catalog.find_source_activities(KEY)] == ["keep"]

    catalog.save_source_activities(KEY, (expired, within))
    source.fails = True
    persisted.find_cultural_activities()

    assert [item.title for item in catalog.find_source_activities(KEY)] == ["keep"]


def test_catalog_failure_does_not_break_a_working_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    persisted, source, _, path = build(tmp_path)
    source.activities = (activity("a", TODAY),)
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE activity_catalog")

    with caplog.at_level(logging.WARNING):
        result = persisted.find_cultural_activities()

    assert result.activities == source.activities
    assert "event=activity_catalog_failed" in caplog.text
