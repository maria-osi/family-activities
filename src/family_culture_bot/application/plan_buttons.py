from family_culture_bot.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_culture_bot.application.rich_message import MessageButton
from family_culture_bot.domain.weekly_delivery import find_activity_reference

ADD_TO_PLAN_PREFIX = "plan:add:"
REMOVE_FROM_PLAN_PREFIX = "plan:remove:"
CLEAR_PLAN_KEY = "plan:clear"
PLAN_BUTTONS_PER_ROW = 3


def compose_add_to_plan_buttons(
    activities: tuple[CulturalActivitySummary, ...],
) -> tuple[MessageButton, ...]:
    return tuple(
        MessageButton(
            f"➕ Añadir {position}",
            ADD_TO_PLAN_PREFIX
            + find_activity_reference(activity.source_url, activity.start_date),
        )
        for position, activity in enumerate(activities, 1)
    )
