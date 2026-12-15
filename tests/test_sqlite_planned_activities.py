import sqlite3
from datetime import date, time
from pathlib import Path

from family_culture_bot.application.planned_activities import PlannedActivity
from family_culture_bot.domain.family_account import FamilyAccount, FamilyState
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase
from family_culture_bot.infrastructure.sqlite.family_accounts import (
    SqliteFamilyAccounts,
)
from family_culture_bot.infrastructure.sqlite.planned_activities import (
    SqlitePlannedActivities,
)

CHAT = 424242
OTHER = 535353
FIRST = PlannedActivity(
    fingerprint="a" * 64,
    title="Taller del domingo",
    start_date=date(2026, 12, 20),
    start_time=time(11, 30),
    venue="Centro cultural",
    source_url="https://www.madrid.es/taller",
)
SECOND = PlannedActivity(
    fingerprint="b" * 64,
    title="Teatro del sábado",
    start_date=date(2026, 12, 19),
    venue="Teatro municipal",
    source_url="https://www.madrid.es/teatro",
)


def make(path: Path) -> SqlitePlannedActivities:
    database = SqliteDatabase(path)
    accounts = SqliteFamilyAccounts(database)
    for chat_id in (CHAT, OTHER):
        accounts.save_family_account(
            FamilyAccount(chat_id, FamilyState.ACTIVE, date(2026, 12, 1))
        )
    return SqlitePlannedActivities(database)


def rows(path: Path, query: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def test_plan_survives_reopen_and_is_ordered_by_date(tmp_path: Path) -> None:
    path = tmp_path / "bot.db"
    plans = make(path)

    assert plans.save_planned_activity(CHAT, FIRST)
    assert plans.save_planned_activity(CHAT, SECOND)
    assert not plans.save_planned_activity(CHAT, FIRST)

    reopened = SqlitePlannedActivities(SqliteDatabase(path))
    assert reopened.find_planned_activities(CHAT) == (SECOND, FIRST)
    assert reopened.find_planned_activities(OTHER) == ()


def test_remove_one_and_clear_only_the_given_family(tmp_path: Path) -> None:
    plans = make(tmp_path / "bot.db")
    plans.save_planned_activity(CHAT, FIRST)
    plans.save_planned_activity(CHAT, SECOND)
    plans.save_planned_activity(OTHER, FIRST)

    assert plans.remove_planned_activity(CHAT, SECOND.fingerprint[:24])
    assert not plans.remove_planned_activity(CHAT, "x" * 24)
    assert plans.find_planned_activities(CHAT) == (FIRST,)

    plans.clear_planned_activities(CHAT)
    assert plans.find_planned_activities(CHAT) == ()
    assert plans.find_planned_activities(OTHER) == (FIRST,)


def test_erasing_family_cascades_to_its_plan(tmp_path: Path) -> None:
    path = tmp_path / "bot.db"
    database = SqliteDatabase(path)
    accounts = SqliteFamilyAccounts(database)
    accounts.save_family_account(
        FamilyAccount(CHAT, FamilyState.ACTIVE, date(2026, 12, 1))
    )
    plans = SqlitePlannedActivities(database)
    plans.save_planned_activity(CHAT, FIRST)

    accounts.block_family_data(CHAT, date(2026, 12, 15))

    assert rows(path, "SELECT COUNT(*) FROM planned_activities") == [(0,)]
