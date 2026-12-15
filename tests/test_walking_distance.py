from datetime import date

from family_culture_bot.domain.models import CulturalActivity, SearchFilters
from family_culture_bot.domain.select_cultural_activities import (
    select_cultural_activities,
)
from family_culture_bot.domain.walking_distance import (
    find_distance_km,
    is_madrid_point,
)

GRAN_VIA = (40.4203, -3.7058)
DAY = date(2026, 12, 20)


def activity(title: str, point: tuple[float, float] | None) -> CulturalActivity:
    return CulturalActivity(
        title=title,
        start_date=DAY,
        venue="Sala",
        area="Centro",
        source="Ayuntamiento de Madrid",
        source_url=f"https://www.madrid.es/{title}",
        latitude=None if point is None else point[0],
        longitude=None if point is None else point[1],
    )


def test_distance_between_gran_via_and_sol_is_about_a_kilometre() -> None:
    assert 0.3 < find_distance_km(GRAN_VIA, (40.4169, -3.7035)) < 0.6


def test_points_outside_madrid_are_rejected() -> None:
    assert is_madrid_point(40.42, -3.70)
    assert not is_madrid_point(48.85, 2.35)
    assert not is_madrid_point(None, None)
    assert not is_madrid_point(float("nan"), -3.7)


def test_only_activities_within_the_walk_remain() -> None:
    activities = [
        activity("cerca", (40.4169, -3.7035)),
        activity("lejos", (40.4900, -3.6300)),
        activity("sin-coordenadas", None),
    ]

    result = select_cultural_activities(
        activities, SearchFilters(near=GRAN_VIA), reference_date=DAY
    )

    assert [found.title for found in result] == ["cerca"]
