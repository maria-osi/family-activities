from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Protocol
from zoneinfo import ZoneInfo

from family_activities.domain.models import CulturalActivity, SearchFilters
from family_activities.domain.select_cultural_activities import (
    find_proximity_level,
    find_session_day,
    is_age_unconfirmed,
    select_cultural_activities,
)


@dataclass(frozen=True, slots=True, kw_only=True, repr=False)
class ActivitySearchFilters:
    areas: tuple[str, ...] = ()
    start_date: date | None = None
    end_date: date | None = None
    age_years: int | None = None
    age_bands: tuple[tuple[int, int], ...] = ()
    max_budget_eur: Decimal | None = None
    prefer_free: bool | None = None
    home_area: str | None = None
    nearby_areas: tuple[str, ...] = ()
    near: tuple[float, float] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CulturalActivitySummary:
    title: str
    start_date: date
    venue: str
    area: str
    source: str
    source_url: str
    end_date: date | None = None
    start_time: time | None = None
    min_age_years: int | None = None
    max_age_years: int | None = None
    price_eur: Decimal | None = None
    is_free: bool | None = None
    proximity: int | None = None
    latitude: float | None = field(default=None, repr=False)
    longitude: float | None = field(default=None, repr=False)
    is_for_families: bool = False
    weekdays: tuple[int, ...] = ()
    excluded_dates: tuple[date, ...] = ()
    # Los dos siguientes dependen de la búsqueda, no de la ficha.
    session_date: date | None = None
    age_unconfirmed: bool = False

    @property
    def day(self) -> date:
        """Día que se enseña: el de la sesión buscada o, si no, el de inicio."""
        return self.session_date or self.start_date


@dataclass(frozen=True, slots=True)
class ActivitySearchResult:
    activities: tuple[CulturalActivitySummary, ...]
    rejected_count: int
    agenda_was_empty: bool = field(default=False, kw_only=True)
    failed_source_count: int = field(default=0, kw_only=True)


class ActivitySourceError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo consultar la fuente de actividades.")
        self.cause = cause


class ActivitySource(Protocol):
    def find_cultural_activities(self) -> ActivitySearchResult: ...


def _to_cultural_activity(summary: CulturalActivitySummary) -> CulturalActivity:
    return CulturalActivity(
        title=summary.title,
        start_date=summary.start_date,
        venue=summary.venue,
        area=summary.area,
        source=summary.source,
        source_url=summary.source_url,
        end_date=summary.end_date,
        start_time=summary.start_time,
        min_age_years=summary.min_age_years,
        max_age_years=summary.max_age_years,
        price_eur=summary.price_eur,
        is_free=summary.is_free,
        latitude=summary.latitude,
        longitude=summary.longitude,
        is_for_families=summary.is_for_families,
        weekdays=summary.weekdays,
        excluded_dates=summary.excluded_dates,
    )


def _to_activity_summary(
    activity: CulturalActivity, filters: SearchFilters, reference_date: date
) -> CulturalActivitySummary:
    session_date = find_session_day(activity, filters, reference_date=reference_date)
    return CulturalActivitySummary(
        title=activity.title,
        start_date=activity.start_date,
        venue=activity.venue,
        area=activity.area,
        source=activity.source,
        source_url=activity.source_url,
        end_date=activity.end_date,
        start_time=activity.start_time,
        min_age_years=activity.min_age_years,
        max_age_years=activity.max_age_years,
        price_eur=activity.price_eur,
        is_free=activity.is_free,
        proximity=find_proximity_level(activity, filters),
        latitude=activity.latitude,
        longitude=activity.longitude,
        is_for_families=activity.is_for_families,
        weekdays=activity.weekdays,
        excluded_dates=activity.excluded_dates,
        session_date=None if session_date == activity.start_date else session_date,
        age_unconfirmed=is_age_unconfirmed(activity, filters),
    )


def find_cultural_activities(
    source: ActivitySource,
    filters: ActivitySearchFilters | None = None,
    *,
    reference_date: date | None = None,
) -> ActivitySearchResult:
    if filters is None:
        filters = ActivitySearchFilters()
    domain_filters = SearchFilters(
        areas=filters.areas,
        start_date=filters.start_date,
        end_date=filters.end_date,
        age_years=filters.age_years,
        age_bands=filters.age_bands,
        max_budget_eur=filters.max_budget_eur,
        prefer_free=filters.prefer_free,
        home_area=filters.home_area,
        nearby_areas=filters.nearby_areas,
        near=filters.near,
    )
    if reference_date is None:
        reference_date = datetime.now(ZoneInfo("Europe/Madrid")).date()

    agenda = source.find_cultural_activities()
    agenda_was_empty = not agenda.activities and agenda.rejected_count == 0
    selected = select_cultural_activities(
        (_to_cultural_activity(summary) for summary in agenda.activities),
        domain_filters,
        reference_date=reference_date,
    )
    return ActivitySearchResult(
        activities=tuple(
            _to_activity_summary(activity, domain_filters, reference_date)
            for activity in selected
        ),
        rejected_count=agenda.rejected_count,
        agenda_was_empty=agenda_was_empty,
        failed_source_count=agenda.failed_source_count,
    )
