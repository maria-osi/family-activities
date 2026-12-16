from datetime import date
from decimal import Decimal

from family_activities.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_activities.application.rich_message import (
    RichMessage,
    TextSpan,
    measure_length,
)

TELEGRAM_MESSAGE_LIMIT = 4096

_UNCONFIRMED = "sin confirmar"
_ELLIPSIS = "…"
_MAX_TITLE = 120
_MAX_VENUE = 100
_MAX_URL = 2048
_UNDETECTED = "sin detectar"
_LINK_LABEL = "Más información"
_ALLOWED_SCHEMES = ("http://", "https://")
_DATE_SYMBOL = "📅"
_TIME_SYMBOL = "🕐"
_VENUE_SYMBOL = "📍"
_PRICE_SYMBOL = "💶"
_AGE_SYMBOL = "👶"
_LINK_SYMBOL = "🔗"
_AGE_UNCONFIRMED_HEADING = (
    "👪 PARA FAMILIAS, EDAD SIN CONFIRMAR\nComprueba la edad en el enlace."
)
_PROXIMITY_HEADINGS = (
    "🏠 En tu distrito",
    "🚶 En distritos cercanos",
    "🚇 En otros distritos",
)

_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
_WEEKDAYS = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)

PARTIAL_FAILURE_NOTICE = (
    "⚠️ Ojo: no he podido consultar alguna de las agendas, "
    "así que puede faltar alguna actividad."
)


def _truncate(value: str, limit: int) -> str:
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + _ELLIPSIS


def format_activity_date(day: date) -> str:
    return f"{_WEEKDAYS[day.weekday()]} {day.day} de {_MONTHS[day.month - 1]}"


def format_short_range(start: date, end: date) -> str:
    start_month = _MONTHS[start.month - 1][:3]
    end_month = _MONTHS[end.month - 1][:3]
    if start == end:
        return f"{start.day} {start_month}"
    if (start.year, start.month) == (end.year, end.month):
        return f"{start.day}-{end.day} {end_month}"
    return f"{start.day} {start_month}-{end.day} {end_month}"


def _format_day_heading(day: date) -> str:
    return f"{_DATE_SYMBOL} {format_activity_date(day).upper()}"


def _format_euros(value: Decimal) -> str:
    return f"{value:.2f}".replace(".", ",") + " €"


def _format_price(activity: CulturalActivitySummary) -> str:
    if activity.is_free is True:
        return "gratuito"
    if activity.price_eur is not None:
        return _format_euros(activity.price_eur)
    return _UNCONFIRMED


def _format_age(activity: CulturalActivitySummary) -> str:
    low, high = activity.min_age_years, activity.max_age_years
    if low is None and high is None:
        return _UNCONFIRMED if activity.age_unconfirmed else _UNDETECTED
    if low is None:
        return f"hasta {high} años"
    if high is None:
        return f"a partir de {low} años"
    if low == high:
        return f"{low} {'año' if low == 1 else 'años'}"
    return f"de {low} a {high} años"


def _is_linkable(url: str) -> bool:
    return len(url) <= _MAX_URL and url.lower().startswith(_ALLOWED_SCHEMES)


def _time_line(activity: CulturalActivitySummary) -> str:
    if activity.start_time is None:
        return ""
    return f"\n{_TIME_SYMBOL} {activity.start_time:%H:%M}"


def _activity_spans(
    activity: CulturalActivitySummary, position: int | None = None
) -> tuple[TextSpan, ...]:
    title = _truncate(activity.title, _MAX_TITLE)
    if position is not None:
        title = f"{position}. {title}"
    spans = [
        TextSpan(title, bold=True),
        TextSpan(
            f"{_time_line(activity)}"
            f"\n{_VENUE_SYMBOL} {_truncate(activity.venue, _MAX_VENUE)}"
            f"\n{_PRICE_SYMBOL} {_format_price(activity)}"
            f"\n{_AGE_SYMBOL} {_format_age(activity)}"
        ),
    ]
    if _is_linkable(activity.source_url):
        spans.append(TextSpan(f"\n{_LINK_SYMBOL} "))
        spans.append(TextSpan(_LINK_LABEL, url=activity.source_url))
    return tuple(spans)


def format_activity_cards(
    title: tuple[TextSpan, ...],
    activities: tuple[CulturalActivitySummary, ...],
    *,
    notice: tuple[TextSpan, ...] = (),
    limit: int = TELEGRAM_MESSAGE_LIMIT,
    numbered: bool = False,
) -> tuple[RichMessage, tuple[CulturalActivitySummary, ...]]:
    spans = title
    included: list[CulturalActivitySummary] = []
    previous: tuple[bool, date, int | None] | None = None
    for activity in activities:
        group = (activity.age_unconfirmed, activity.day, activity.proximity)
        heading: tuple[TextSpan, ...] = ()
        if activity.age_unconfirmed and (previous is None or not previous[0]):
            heading += (
                TextSpan("\n\n"),
                TextSpan(_AGE_UNCONFIRMED_HEADING, bold=True),
            )
        if previous is None or previous[:2] != group[:2]:
            heading += (
                TextSpan("\n\n"),
                TextSpan(_format_day_heading(activity.day), bold=True),
            )
        if activity.proximity is not None and group != previous:
            heading += (
                TextSpan("\n\n"),
                TextSpan(_PROXIMITY_HEADINGS[activity.proximity], bold=True),
            )
        position = len(included) + 1 if numbered else None
        candidate = (
            spans + heading + (TextSpan("\n\n"),) + _activity_spans(activity, position)
        )
        full_text = RichMessage(candidate + notice).plain_text
        if measure_length(full_text) > limit:
            break
        spans = candidate
        previous = group
        included.append(activity)
    return RichMessage(spans + notice), tuple(included)
