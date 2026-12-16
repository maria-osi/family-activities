from datetime import date

from family_activities.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_activities.application.rich_message import MessageButton
from family_activities.domain.weekly_delivery import find_activity_reference

ADD_TO_PLAN_PREFIX = "plan:add:"
REMOVE_FROM_PLAN_PREFIX = "plan:remove:"
CLEAR_PLAN_KEY = "plan:clear"
PLAN_BUTTONS_PER_ROW = 3


_DAY_SEPARATOR = ":"


def compose_plan_reference(activity: CulturalActivitySummary) -> str:
    """Referencia del botón: lleva el día solo si no es el de inicio."""
    reference = find_activity_reference(activity.source_url, activity.start_date)
    if activity.session_date is None:
        return reference
    return reference + _DAY_SEPARATOR + activity.session_date.isoformat()


def split_plan_reference(reference: str) -> tuple[str, date | None]:
    """Lanza `ValueError` si el día no es una fecha."""
    activity_reference, separator, day = reference.partition(_DAY_SEPARATOR)
    return activity_reference, date.fromisoformat(day) if separator else None


def compose_add_to_plan_buttons(
    activities: tuple[CulturalActivitySummary, ...],
) -> tuple[MessageButton, ...]:
    return tuple(
        MessageButton(
            f"➕ Añadir {position}",
            ADD_TO_PLAN_PREFIX + compose_plan_reference(activity),
        )
        for position, activity in enumerate(activities, 1)
    )
