from datetime import date, time

from family_culture_bot.application.planned_activities import (
    PlannedActivity,
)
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase


class SqlitePlannedActivities:
    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def save_planned_activity(self, chat_id: int, activity: PlannedActivity) -> bool:
        with self._database.transaction() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO planned_activities"
                " (chat_id, fingerprint, title, start_date, end_date, start_time,"
                " venue, source_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    chat_id,
                    activity.fingerprint,
                    activity.title,
                    activity.start_date.isoformat(),
                    None
                    if activity.end_date is None
                    else activity.end_date.isoformat(),
                    None
                    if activity.start_time is None
                    else activity.start_time.isoformat(),
                    activity.venue,
                    activity.source_url,
                ),
            )
        return cursor.rowcount == 1

    def find_planned_activities(self, chat_id: int) -> tuple[PlannedActivity, ...]:
        with self._database.transaction() as connection:
            rows = connection.execute(
                "SELECT fingerprint, title, start_date, end_date, start_time,"
                " venue, source_url FROM planned_activities WHERE chat_id = ?"
                " ORDER BY start_date, COALESCE(start_time, ''), title, fingerprint",
                (chat_id,),
            ).fetchall()
        return tuple(
            PlannedActivity(
                fingerprint=row[0],
                title=row[1],
                start_date=date.fromisoformat(row[2]),
                end_date=None if row[3] is None else date.fromisoformat(row[3]),
                start_time=None if row[4] is None else time.fromisoformat(row[4]),
                venue=row[5],
                source_url=row[6],
            )
            for row in rows
        )

    def remove_planned_activity(self, chat_id: int, reference: str) -> bool:
        with self._database.transaction() as connection:
            cursor = connection.execute(
                "DELETE FROM planned_activities WHERE chat_id = ?"
                " AND substr(fingerprint, 1, 24) = ?",
                (chat_id, reference),
            )
        return cursor.rowcount > 0

    def clear_planned_activities(self, chat_id: int) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "DELETE FROM planned_activities WHERE chat_id = ?", (chat_id,)
            )
