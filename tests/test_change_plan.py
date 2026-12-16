from dataclasses import replace
from datetime import date

from family_activities.application.change_plan import (
    add_activity_to_plan,
    clear_plan,
    remove_activity_from_plan,
)
from family_activities.application.find_cultural_activities import (
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_activities.application.plan_buttons import (
    ADD_TO_PLAN_PREFIX,
    compose_add_to_plan_buttons,
)
from family_activities.application.planned_activities import PlannedActivity
from family_activities.domain.weekly_delivery import find_activity_reference

CHAT = 424242
ACTIVITY = CulturalActivitySummary(
    title="Teatro familiar",
    start_date=date(2026, 12, 19),
    venue="Teatro municipal",
    area="Centro",
    source="Ayuntamiento",
    source_url="https://www.madrid.es/teatro",
)


class Source:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult((ACTIVITY,), 0)


class Plans:
    def __init__(self) -> None:
        self.activities: dict[str, PlannedActivity] = {}

    def save_planned_activity(self, chat_id, activity) -> bool:
        if activity.fingerprint in self.activities:
            return False
        self.activities[activity.fingerprint] = activity
        return True

    def find_planned_activities(self, chat_id):
        return tuple(self.activities.values())

    def remove_planned_activity(self, chat_id, reference):
        found = next(
            (key for key in self.activities if key.startswith(reference)), None
        )
        if found is None:
            return False
        del self.activities[found]
        return True

    def clear_planned_activities(self, chat_id):
        self.activities.clear()


class Sender:
    def __init__(self) -> None:
        self.messages = []

    def send_message(self, chat_id, message):
        self.messages.append(message)


def test_add_duplicate_remove_and_clear_plan() -> None:
    plans = Plans()
    sender = Sender()
    reference = find_activity_reference(ACTIVITY.source_url, ACTIVITY.start_date)

    add_activity_to_plan(CHAT, reference, source=Source(), plans=plans, sender=sender)
    add_activity_to_plan(CHAT, reference, source=Source(), plans=plans, sender=sender)

    assert len(plans.activities) == 1
    assert sender.messages[0].plain_text.startswith("✅ ¡Añadida a tu agenda!")
    assert "🆕 1. Teatro familiar" in sender.messages[0].plain_text
    assert "🆕" not in sender.messages[1].plain_text
    assert "ya estaba" in sender.messages[1].plain_text

    remove_activity_from_plan(CHAT, reference, plans=plans, sender=sender)
    assert plans.activities == {}
    assert "Actividad eliminada" in sender.messages[-1].plain_text

    clear_plan(CHAT, plans=plans, sender=sender)
    assert sender.messages[-1].plain_text.startswith("✅ ¡Agenda vaciada!")


def test_ongoing_activity_is_planned_on_the_chosen_day() -> None:
    plans = Plans()
    sender = Sender()
    ongoing = replace(
        ACTIVITY, start_date=date(2026, 10, 17), session_date=date(2026, 12, 19)
    )

    class OngoingSource:
        def find_cultural_activities(self) -> ActivitySearchResult:
            return ActivitySearchResult((replace(ongoing, session_date=None),), 0)

    def add(reference: str) -> None:
        add_activity_to_plan(
            CHAT, reference, source=OngoingSource(), plans=plans, sender=sender
        )

    (button,) = compose_add_to_plan_buttons((ongoing,))
    assert len(button.key.encode()) <= 64
    add(button.key.removeprefix(ADD_TO_PLAN_PREFIX))

    (planned,) = plans.activities.values()
    assert planned.start_date == date(2026, 12, 19)
    assert "sábado 19 de diciembre" in sender.messages[-1].plain_text

    add(find_activity_reference(ongoing.source_url, ongoing.start_date) + ":ayer")
    assert len(plans.activities) == 1
    assert "ya no está disponible" in sender.messages[-1].plain_text
