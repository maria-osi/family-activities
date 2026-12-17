from collections.abc import Iterable
from datetime import date, time
from decimal import Decimal

from .activity_question import normalize_question_text
from .find_session_date import find_session_date
from .models import CulturalActivity, SearchFilters
from .walking_distance import WALKING_RADIUS_KM, find_distance_km

type _ActivitySession = tuple[str, str, str, date, time | None]


def _normalized_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _area_key(name: str) -> str:
    """Iguala «Ciudad Lineal» con «CiudadLineal» y «Chamartín» con «Chamartin»."""
    return normalize_question_text(name).replace(" ", "")


def _effective_price(activity: CulturalActivity) -> Decimal | None:
    if activity.is_free is True:
        return Decimal(0)
    return activity.price_eur


def _has_age(activity: CulturalActivity) -> bool:
    return activity.min_age_years is not None or activity.max_age_years is not None


def is_age_unconfirmed(activity: CulturalActivity, filters: SearchFilters) -> bool:
    """La búsqueda pide una edad y la ficha, para familias, no la indica."""
    asks_age = filters.age_years is not None or bool(filters.age_bands)
    return asks_age and activity.is_for_families and not _has_age(activity)


def _matches_age(activity: CulturalActivity, age: int) -> bool:
    if not _has_age(activity):
        return activity.is_for_families
    minimum = activity.min_age_years
    maximum = activity.max_age_years
    return (minimum is None or minimum <= age) and (maximum is None or age <= maximum)


def _overlaps_age_bands(
    activity: CulturalActivity, bands: tuple[tuple[int, int], ...]
) -> bool:
    minimum = activity.min_age_years
    maximum = activity.max_age_years
    if not _has_age(activity):
        return activity.is_for_families
    return any(
        (minimum is None or minimum <= high) and (maximum is None or low <= maximum)
        for low, high in bands
    )


def find_session_day(
    activity: CulturalActivity, filters: SearchFilters, *, reference_date: date
) -> date | None:
    """Día con sesión dentro del periodo; None si el periodo no está cerrado."""
    if filters.start_date is None or filters.end_date is None:
        return None
    return find_session_date(
        activity, max(reference_date, filters.start_date), filters.end_date
    )


def _is_in_period(
    activity: CulturalActivity, filters: SearchFilters, earliest_end: date
) -> bool:
    if filters.start_date is not None and filters.end_date is not None:
        return find_session_date(activity, earliest_end, filters.end_date) is not None
    if (activity.end_date or activity.start_date) < earliest_end:
        return False
    return filters.end_date is None or activity.start_date <= filters.end_date


def _is_within_walk(activity: CulturalActivity, filters: SearchFilters) -> bool:
    """Sin coordenadas no se puede asegurar que esté cerca, así que se descarta."""
    if activity.latitude is None or activity.longitude is None or not filters.near:
        return False
    radius = filters.max_distance_km or WALKING_RADIUS_KM
    return (
        find_distance_km(filters.near, (activity.latitude, activity.longitude))
        <= radius
    )


def _is_eligible(
    activity: CulturalActivity,
    filters: SearchFilters,
    areas: set[str],
    earliest_end: date,
) -> bool:
    if areas and _area_key(activity.area) not in areas:
        return False
    if not _is_in_period(activity, filters, earliest_end):
        return False
    if filters.near is not None and not _is_within_walk(activity, filters):
        return False
    if filters.age_years is not None and not _matches_age(activity, filters.age_years):
        return False
    if filters.age_bands and not _overlaps_age_bands(activity, filters.age_bands):
        return False
    if filters.max_budget_eur is not None:
        price = _effective_price(activity)
        return price is not None and price <= filters.max_budget_eur
    return True


def _session_key(activity: CulturalActivity) -> _ActivitySession:
    return (
        _normalized_text(activity.title),
        _normalized_text(activity.venue),
        _area_key(activity.area),
        activity.start_date,
        activity.start_time,
    )


def _optional_fields(activity: CulturalActivity) -> tuple:
    return (
        activity.min_age_years,
        activity.max_age_years,
        activity.price_eur,
        activity.is_free,
        activity.end_date,
        activity.start_time,
        activity.address,
        activity.ticket_method,
        activity.registration_deadline,
        activity.eligibility_rules,
        activity.short_description,
    )


def _completeness(activity: CulturalActivity) -> int:
    return sum(value is not None for value in _optional_fields(activity))


def _public_order(activity: CulturalActivity) -> tuple:
    title, venue, area, start_date, start_time = _session_key(activity)
    return (
        start_date,
        start_time is None,
        start_time.isoformat() if start_time is not None else "",
        title,
        venue,
        area,
        activity.source_url,
        activity.title,
        activity.venue,
        activity.area,
        activity.source,
        tuple((value is None, str(value)) for value in _optional_fields(activity)),
        start_time.fold if start_time is not None else 0,
    )


def _representative_order(activity: CulturalActivity) -> tuple:
    return -_completeness(activity), _public_order(activity)


def _proximity_level(
    activity: CulturalActivity, home_area: str | None, nearby_areas: frozenset[str]
) -> int:
    area = _area_key(activity.area)
    if home_area is not None and area == home_area:
        return 0
    return 1 if area in nearby_areas else 2


def find_proximity_level(
    activity: CulturalActivity, filters: SearchFilters
) -> int | None:
    """0 en la zona de residencia, 1 en zonas cercanas, 2 el resto.

    Devuelve None si el perfil no define zonas.
    """
    if filters.home_area is None and not filters.nearby_areas:
        return None
    home_area = _area_key(filters.home_area) if filters.home_area is not None else None
    nearby_areas = frozenset(_area_key(area) for area in filters.nearby_areas)
    return _proximity_level(activity, home_area, nearby_areas)


def _relevance_order(
    activity: CulturalActivity,
    filters: SearchFilters,
    home_area: str | None,
    nearby_areas: frozenset[str],
    reference_date: date,
) -> tuple:
    day = find_session_day(activity, filters, reference_date=reference_date)
    day = day or activity.start_date
    age_limits = 0
    if filters.age_years is not None:
        age_limits = sum(
            value is not None
            for value in (activity.min_age_years, activity.max_age_years)
        )
    price = _effective_price(activity)
    # Todas las fichas comparten el nivel de confianza de la agenda municipal.
    return (
        is_age_unconfirmed(activity, filters),
        day,
        _proximity_level(activity, home_area, nearby_areas),
        # Lo que ya estaba en curso se puede ver otro día: va detrás.
        activity.start_date < day,
        -age_limits,
        filters.prefer_free is True and price != 0,
        price is None,
        price,
        -_completeness(activity),
        _public_order(activity),
    )


def select_cultural_activities(
    activities: Iterable[CulturalActivity],
    filters: SearchFilters,
    *,
    reference_date: date,
) -> tuple[CulturalActivity, ...]:
    areas = {_area_key(area) for area in filters.areas}
    earliest_end = max(reference_date, filters.start_date or reference_date)
    representatives: dict[_ActivitySession, CulturalActivity] = {}
    for activity in activities:
        if not _is_eligible(activity, filters, areas, earliest_end):
            continue
        session = _session_key(activity)
        current = representatives.get(session)
        if current is None or _representative_order(activity) < _representative_order(
            current
        ):
            representatives[session] = activity

    selected = tuple(representatives.values())
    if filters.age_years is not None:
        # Con una edad pedida, las de edad sin confirmar solo entran si no hay otras.
        selected = tuple(filter(_has_age, selected)) or selected

    home_area = _area_key(filters.home_area) if filters.home_area is not None else None
    nearby_areas = frozenset(_area_key(area) for area in filters.nearby_areas)
    return tuple(
        sorted(
            selected,
            key=lambda activity: _relevance_order(
                activity, filters, home_area, nearby_areas, reference_date
            ),
        )
    )
