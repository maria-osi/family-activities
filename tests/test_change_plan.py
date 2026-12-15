from datetime import date

from family_culture_bot.application.change_plan import (
    add_activity_to_plan,
    clear_plan,
    remove_activity_from_plan,
)
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_culture_bot.application.planned_activities import PlannedActivity
from family_culture_bot.domain.weekly_delivery import find_activity_reference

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
