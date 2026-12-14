import sqlite3
import stat
from datetime import date
from pathlib import Path

import pytest

from family_culture_bot.domain.family_account import FamilyAccount, FamilyState
from family_culture_bot.infrastructure.sqlite.database import (
    DatabaseError,
    SqliteDatabase,
)
from family_culture_bot.infrastructure.sqlite.delivery_log import SqliteDeliveryLog
from family_culture_bot.infrastructure.sqlite.family_accounts import (
    SqliteFamilyAccounts,
)

FRIDAY = date(2026, 12, 11)
PREVIOUS_FRIDAY = date(2026, 12, 4)
FINGERPRINT_A = "a" * 64
FINGERPRINT_B = "b" * 64
CHAT_ID = 424242
OTHER_CHAT_ID = 535353


def read_rows(path: Path, query: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def make_log(path: Path, *chat_ids: int) -> SqliteDeliveryLog:
    """Abre el registro con familias activas, que la clave foránea exige."""
    database = SqliteDatabase(path)
    accounts = SqliteFamilyAccounts(database)
    for chat_id in chat_ids or (CHAT_ID,):
        accounts.save_family_account(
            FamilyAccount(chat_id, FamilyState.ACTIVE, date(2026, 12, 1))
        )
    return SqliteDeliveryLog(database)


def test_missing_file_is_created_with_owner_only_permissions(tmp_path):
    path = tmp_path / "delivery_log.db"

    log = make_log(path)

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert log.find_confirmed_delivery(CHAT_ID, FRIDAY) is False
    assert log.find_delivered_fingerprints(CHAT_ID) == frozenset()


def test_missing_directory_is_not_created(tmp_path):
    path = tmp_path / "nested" / "delivery_log.db"

    with pytest.raises(DatabaseError) as error:
        SqliteDatabase(path)

    assert not path.parent.exists()
    assert str(path) not in str(error.value)


def test_empty_file_is_initialized(tmp_path):
    path = tmp_path / "delivery_log.db"
    path.touch()

    log = make_log(path)

    assert log.find_confirmed_delivery(CHAT_ID, FRIDAY) is False


def test_deleted_file_is_recreated_empty(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = make_log(path)
    log.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_A,))
    path.unlink()

    recreated = make_log(path)

    assert recreated.find_confirmed_delivery(CHAT_ID, FRIDAY) is False
    assert recreated.find_delivered_fingerprints(CHAT_ID) == frozenset()


def test_corrupt_file_fails_without_data(tmp_path):
    path = tmp_path / "delivery_log.db"
    content = b"esto no es una base de datos sqlite " * 200
    path.write_bytes(content)

    with pytest.raises(DatabaseError) as error:
        SqliteDatabase(path)

    assert path.read_bytes() == content
    assert str(path) not in str(error.value)
    assert error.value.__suppress_context__ is True


def test_log_stores_only_chat_friday_and_fingerprints(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = make_log(path)

    log.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_A, FINGERPRINT_B))

    columns = {
        table: [row[1] for row in read_rows(path, f"PRAGMA table_info({table})")]
        for table in ("weekly_deliveries", "delivered_activities")
    }
    assert columns == {
        "weekly_deliveries": ["chat_id", "friday"],
        "delivered_activities": ["chat_id", "friday", "fingerprint"],
    }
    assert read_rows(path, "SELECT chat_id, friday FROM weekly_deliveries") == [
        (CHAT_ID, FRIDAY.isoformat())
    ]
    assert sorted(
        read_rows(path, "SELECT friday, fingerprint FROM delivered_activities")
    ) == [
        (FRIDAY.isoformat(), FINGERPRINT_A),
        (FRIDAY.isoformat(), FINGERPRINT_B),
    ]


def test_each_chat_keeps_its_own_log(tmp_path):
    log = make_log(tmp_path / "delivery_log.db", CHAT_ID, OTHER_CHAT_ID)

    log.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_A,))

    assert log.find_confirmed_delivery(CHAT_ID, FRIDAY) is True
    assert log.find_confirmed_delivery(OTHER_CHAT_ID, FRIDAY) is False
    assert log.find_delivered_fingerprints(OTHER_CHAT_ID) == frozenset()
    assert log.find_confirmed_delivery_count(CHAT_ID) == 1
    assert log.find_confirmed_delivery_count(OTHER_CHAT_ID) == 0


def test_confirmation_survives_new_process(tmp_path):
    path = tmp_path / "delivery_log.db"
    make_log(path).record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_A,))

    reopened = make_log(path)

    assert reopened.find_confirmed_delivery(CHAT_ID, FRIDAY) is True
    assert reopened.find_confirmed_delivery(CHAT_ID, PREVIOUS_FRIDAY) is False
    assert reopened.find_delivered_fingerprints(CHAT_ID) == frozenset({FINGERPRINT_A})


def test_confirmed_delivery_without_fingerprints_is_recorded(tmp_path):
    log = make_log(tmp_path / "delivery_log.db")

    log.record_confirmed_delivery(CHAT_ID, FRIDAY, ())

    assert log.find_confirmed_delivery(CHAT_ID, FRIDAY) is True
    assert log.find_delivered_fingerprints(CHAT_ID) == frozenset()


def test_recording_for_an_erased_family_keeps_nothing(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = make_log(path)

    log.record_confirmed_delivery(OTHER_CHAT_ID, FRIDAY, (FINGERPRINT_A,))

    assert read_rows(path, "SELECT COUNT(*) FROM weekly_deliveries") == [(0,)]
    assert read_rows(path, "SELECT COUNT(*) FROM delivered_activities") == [(0,)]


def test_concurrent_record_keeps_one_row(tmp_path):
    path = tmp_path / "delivery_log.db"
    first = make_log(path)
    second = make_log(path)

    first.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_A,))
    second.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_A,))

    assert read_rows(path, "SELECT COUNT(*) FROM weekly_deliveries") == [(1,)]
    assert read_rows(path, "SELECT COUNT(*) FROM delivered_activities") == [(1,)]


def test_purge_removes_only_expired(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = make_log(path)
    log.record_confirmed_delivery(CHAT_ID, PREVIOUS_FRIDAY, (FINGERPRINT_A,))
    log.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_B,))

    log.purge_expired_deliveries(FRIDAY)

    assert log.find_confirmed_delivery(CHAT_ID, PREVIOUS_FRIDAY) is False
    assert log.find_confirmed_delivery(CHAT_ID, FRIDAY) is True
    assert log.find_delivered_fingerprints(CHAT_ID) == frozenset({FINGERPRINT_B})
    assert read_rows(path, "SELECT fingerprint FROM delivered_activities") == [
        (FINGERPRINT_B,)
    ]


def test_purge_is_physical_delete(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = make_log(path)
    expired = tuple(f"{index:02d}" + "e" * 62 for index in range(40))
    log.record_confirmed_delivery(CHAT_ID, PREVIOUS_FRIDAY, expired)
    log.record_confirmed_delivery(CHAT_ID, FRIDAY, (FINGERPRINT_B,))
    assert expired[0].encode() in path.read_bytes()

    log.purge_expired_deliveries(FRIDAY)

    raw = path.read_bytes()
    assert not any(fingerprint.encode() in raw for fingerprint in expired)
    assert PREVIOUS_FRIDAY.isoformat().encode() not in raw
    assert FINGERPRINT_B.encode() in raw
