import json
from datetime import date
from traceback import format_exception

import pytest

from family_activities.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
    find_cultural_activities,
)
from family_activities.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
)


def test_normalizes_madrid_activities() -> None:
    municipal_link = "https://www.madrid.es/actividad-ficticia"
    event = {
        "title": "Taller ficticio",
        "dtstart": "2026-12-19 00:00:00",
        "event-location": "Centro cultural de ejemplo",
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": municipal_link,
        "free": 1,
    }
    entries = [
        event,
        {**event, "title": ""},
        {**event, "link": "https://example.org/actividad-ficticia"},
    ]
    payload = json.dumps({"@graph": entries}).encode()

    result = find_cultural_activities(
        MadridActivitySource(lambda: payload), reference_date=date(2026, 12, 19)
    )

    assert result == ActivitySearchResult(
        activities=(
            CulturalActivitySummary(
                title="Taller ficticio",
                start_date=date(2026, 12, 19),
                venue="Centro cultural de ejemplo",
                area="Centro",
                source="Ayuntamiento de Madrid",
                source_url=municipal_link,
                is_free=True,
            ),
        ),
        rejected_count=2,
    )


def test_accepts_empty_madrid_agenda() -> None:
    result = find_cultural_activities(MadridActivitySource(lambda: b'{"@graph": []}'))

    assert result == ActivitySearchResult(
        activities=(), rejected_count=0, agenda_was_empty=True
    )


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(TimeoutError("detalle-sintetico"), id="transport"),
        pytest.param(b'{"@graph": "detalle-sintetico"}', id="invalid-structure"),
        pytest.param(
            b'{"@graph": [{"title": "detalle-sintetico"}]}', id="all-rejected"
        ),
    ],
)
def test_reports_madrid_source_failure(response: bytes | TimeoutError) -> None:
    def download() -> bytes:
        if isinstance(response, TimeoutError):
            raise response
        return response

    with pytest.raises(ActivitySourceError) as caught:
        find_cultural_activities(MadridActivitySource(download))

    assert caught.value.cause is not None
    assert "detalle-sintetico" not in str(caught.value)
    assert "detalle-sintetico" not in "".join(format_exception(caught.value))


def test_keeps_date_range_and_search_excludes_started_series() -> None:
    event = {
        "title": "Serie ficticia",
        "dtstart": "2026-07-07 00:00:00",
        "dtend": "2027-01-20 00:00:00",
        "event-location": "Centro cultural de ejemplo",
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": "https://www.madrid.es/serie-ficticia",
        "free": 1,
    }
    payload = json.dumps({"@graph": [event]}).encode()
    source = MadridActivitySource(lambda: payload)
    window = ActivitySearchFilters(
        start_date=date(2026, 12, 11), end_date=date(2026, 12, 13)
    )

    kept = find_cultural_activities(source, reference_date=date(2026, 7, 7))
    searched = find_cultural_activities(
        source, window, reference_date=date(2026, 12, 11)
    )

    assert kept.activities[0].start_date == date(2026, 7, 7)
    assert kept.activities[0].end_date == date(2027, 1, 20)
    assert searched.activities == ()


def _event(**fields: object) -> dict[str, object]:
    return {
        "title": "Taller ficticio",
        "dtstart": "2026-12-19 00:00:00",
        "event-location": "Centro cultural de ejemplo",
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": "https://www.madrid.es/ninos-de-9-anos",
        **fields,
    }


def _find(event: dict[str, object]) -> CulturalActivitySummary:
    payload = json.dumps({"@graph": [event]}).encode()
    result = find_cultural_activities(
        MadridActivitySource(lambda: payload), reference_date=date(2026, 12, 19)
    )
    return result.activities[0]


def test_detects_age_from_description() -> None:
    summary = _find(_event(description="<p>Para niños de 3 a 5 años.</p>"))

    assert (summary.min_age_years, summary.max_age_years) == (3, 5)


def test_age_stays_undetected_without_text_or_with_ambiguous_text() -> None:
    for description in (None, 7, "Actividad familiar", "3 años de historia"):
        summary = _find(_event(description=description))

        assert (summary.min_age_years, summary.max_age_years) == (None, None)


@pytest.mark.parametrize(
    ("audience", "expected"),
    [
        ("Niños", True),
        ("Niños,Familias", True),
        ("Familias,Mayores", True),
        ("Mayores", False),
        ("Jovenes", False),
        ("", False),
        (None, False),
        (3, False),
    ],
)
def test_reads_family_audience(audience: object, expected: bool) -> None:
    assert _find(_event(audience=audience)).is_for_families is expected


@pytest.mark.parametrize(
    ("recurrence", "expected"),
    [
        ({"days": "SA,TU", "frequency": "WEEKLY", "interval": 1}, (1, 5)),
        ({"days": "SA", "frequency": "WEEKLY", "interval": 2}, ()),
        ({"days": "SA", "frequency": "MONTHLY", "interval": 1}, ()),
        ({"days": "SA,XX", "frequency": "WEEKLY", "interval": 1}, ()),
        ({"days": None, "frequency": "WEEKLY", "interval": 1}, ()),
        (None, ()),
        ("SA", ()),
    ],
)
def test_reads_weekly_sessions(recurrence: object, expected: tuple[int, ...]) -> None:
    assert _find(_event(recurrence=recurrence)).weekdays == expected


def test_reads_excluded_dates_and_ignores_malformed_ones() -> None:
    found = _find(_event(**{"excluded-days": "1/1/2027;24/12/2026;31/2/2027;x;"}))

    assert found.excluded_dates == (date(2026, 12, 24), date(2027, 1, 1))


def test_ongoing_family_activity_is_found_on_the_asked_saturday() -> None:
    event = _event(
        dtstart="2026-10-17 00:00:00.0",
        dtend="2026-12-26 23:59:00.0",
        audience="Familias",
        link="https://www.madrid.es/jugar",
        recurrence={"days": "SA", "frequency": "WEEKLY", "interval": 1},
    )
    payload = json.dumps({"@graph": [event]}).encode()
    saturday = date(2026, 12, 19)

    (found,) = find_cultural_activities(
        MadridActivitySource(lambda: payload),
        ActivitySearchFilters(
            start_date=saturday, end_date=saturday, age_bands=((8, 10),)
        ),
        reference_date=date(2026, 12, 16),
    ).activities

    assert found.start_date == date(2026, 10, 17)
    assert (found.session_date, found.day) == (saturday, saturday)
    assert found.age_unconfirmed
