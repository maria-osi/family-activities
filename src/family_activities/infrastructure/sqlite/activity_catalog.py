import sqlite3
from datetime import date, time
from decimal import Decimal

from family_activities.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_activities.application.persist_activity_catalog import (
    ActivityCatalogError,
)
from family_activities.domain.weekly_delivery import find_activity_fingerprint
from family_activities.infrastructure.sqlite.database import (
    DatabaseError,
    SqliteDatabase,
)

_COLUMNS = (
    "title",
    "start_date",
    "end_date",
    "start_time",
    "venue",
    "area",
    "source",
    "source_url",
    "min_age_years",
    "max_age_years",
    "price_eur",
    "is_free",
    "last_day",
    "latitude",
    "longitude",
    "is_for_families",
    "weekdays",
    "excluded_dates",
)
_UPSERT = (
    "INSERT INTO activity_catalog (source_key, fingerprint, "
    + ", ".join(_COLUMNS)
    + ") VALUES ("
    + ", ".join("?" for _ in range(len(_COLUMNS) + 2))
    + ") ON CONFLICT (source_key, fingerprint) DO UPDATE SET "
    + ", ".join(f"{column} = excluded.{column}" for column in _COLUMNS)
    + " WHERE "
    + " OR ".join(f"{column} IS NOT excluded.{column}" for column in _COLUMNS)
)
_SELECT = (
    "SELECT title, start_date, end_date, start_time, venue, area, source,"
    " source_url, min_age_years, max_age_years, price_eur, is_free,"
    " latitude, longitude, is_for_families, weekdays, excluded_dates"
    " FROM activity_catalog WHERE source_key = ?"
    " ORDER BY start_date, COALESCE(start_time, ''), title, fingerprint"
)


class SqliteActivityCatalog:
    """Catálogo de actividades públicas por fuente, sin datos de familias."""

    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def save_source_activities(
        self, source_key: str, activities: tuple[CulturalActivitySummary, ...]
    ) -> None:
        rows = {
            find_activity_fingerprint(activity.source_url, activity.start_date): (
                activity
            )
            for activity in activities
        }
        try:
            with self._database.transaction() as connection:
                for fingerprint, activity in rows.items():
                    connection.execute(
                        _UPSERT, (source_key, fingerprint, *_to_values(activity))
                    )
                _delete_missing(connection, source_key, tuple(rows))
        except (DatabaseError, sqlite3.Error) as error:
            raise ActivityCatalogError(cause=error) from None

    def find_source_activities(
        self, source_key: str
    ) -> tuple[CulturalActivitySummary, ...]:
        try:
            with self._database.transaction() as connection:
                rows = connection.execute(_SELECT, (source_key,)).fetchall()
        except (DatabaseError, sqlite3.Error) as error:
            raise ActivityCatalogError(cause=error) from None
        return tuple(_to_activity(row) for row in rows)

    def remove_expired_activities(self, cutoff: date) -> int:
        try:
            with self._database.transaction() as connection:
                cursor = connection.execute(
                    "DELETE FROM activity_catalog WHERE last_day < ?",
                    (cutoff.isoformat(),),
                )
        except (DatabaseError, sqlite3.Error) as error:
            raise ActivityCatalogError(cause=error) from None
        return cursor.rowcount


def _delete_missing(
    connection: sqlite3.Connection, source_key: str, fingerprints: tuple[str, ...]
) -> None:
    if not fingerprints:
        connection.execute(
            "DELETE FROM activity_catalog WHERE source_key = ?", (source_key,)
        )
        return
    placeholders = ", ".join("?" for _ in fingerprints)
    connection.execute(
        "DELETE FROM activity_catalog WHERE source_key = ?"
        f" AND fingerprint NOT IN ({placeholders})",
        (source_key, *fingerprints),
    )


def _to_values(activity: CulturalActivitySummary) -> tuple[object, ...]:
    last_day = activity.end_date or activity.start_date
    return (
        activity.title,
        activity.start_date.isoformat(),
        None if activity.end_date is None else activity.end_date.isoformat(),
        None if activity.start_time is None else activity.start_time.isoformat(),
        activity.venue,
        activity.area,
        activity.source,
        activity.source_url,
        activity.min_age_years,
        activity.max_age_years,
        None if activity.price_eur is None else str(activity.price_eur),
        None if activity.is_free is None else int(activity.is_free),
        last_day.isoformat(),
        activity.latitude,
        activity.longitude,
        int(activity.is_for_families),
        ",".join(str(day) for day in activity.weekdays),
        ",".join(day.isoformat() for day in activity.excluded_dates),
    )


def _to_activity(row: tuple) -> CulturalActivitySummary:
    return CulturalActivitySummary(
        title=row[0],
        start_date=date.fromisoformat(row[1]),
        end_date=None if row[2] is None else date.fromisoformat(row[2]),
        start_time=None if row[3] is None else time.fromisoformat(row[3]),
        venue=row[4],
        area=row[5],
        source=row[6],
        source_url=row[7],
        min_age_years=row[8],
        max_age_years=row[9],
        price_eur=None if row[10] is None else Decimal(row[10]),
        is_free=None if row[11] is None else bool(row[11]),
        latitude=row[12],
        longitude=row[13],
        is_for_families=bool(row[14]),
        weekdays=tuple(int(day) for day in row[15].split(",") if day),
        excluded_dates=tuple(
            date.fromisoformat(day) for day in row[16].split(",") if day
        ),
    )
