from dataclasses import dataclass
from datetime import date, time
from typing import Protocol


@dataclass(frozen=True, slots=True)
class PlannedActivity:
    fingerprint: str
    title: str
    start_date: date
    venue: str
    source_url: str
    end_date: date | None = None
    start_time: time | None = None


class PlannedActivities(Protocol):
    def save_planned_activity(
        self, chat_id: int, activity: PlannedActivity
    ) -> bool: ...

    def find_planned_activities(self, chat_id: int) -> tuple[PlannedActivity, ...]: ...

    def remove_planned_activity(self, chat_id: int, reference: str) -> bool: ...

    def clear_planned_activities(self, chat_id: int) -> None: ...
