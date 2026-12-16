import base64
import json
import re
import sqlite3
import stat
from datetime import UTC, date, datetime, time, timedelta
from http.client import RemoteDisconnected
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from family_culture_bot import __main__ as root
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_culture_bot.application.profile_defaults import ProfileDefaults
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.application.send_weekly_to_families import (
    send_weekly_to_families,
)
from family_culture_bot.domain.family_account import FamilyAccount, FamilyState
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase
from family_culture_bot.infrastructure.sqlite.delivery_log import SqliteDeliveryLog
from family_culture_bot.infrastructure.sqlite.family_accounts import (
    SqliteFamilyAccounts,
)
from family_culture_bot.infrastructure.telegram.telegram_message_sender import (
    TelegramMessageSender,
)
from family_culture_bot.presentation.schedule.weekly_schedule import (
    run_weekly_schedule,
)

ROOT = Path(__file__).parent.parent
MASTER_KEY = base64.b64encode(bytes(range(32))).decode()
MADRID = ZoneInfo("Europe/Madrid")
TOKEN = "987654:SECRET-token-value"
CHAT_ID = 424242
OTHER_CHAT_ID = 535353
FRIDAY = date(2026, 12, 11)
OK = json.dumps({"ok": True, "result": {}}).encode()

ACTIVITY = CulturalActivitySummary(
    title="Taller ficticio",
    venue="Centro cultural de ejemplo",
    area="Centro",
    start_date=FRIDAY,
    start_time=time(10),
    source="Ayuntamiento de Madrid",
    source_url="https://www.madrid.es/taller-ficticio",
)


class EmptySource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult((), 0, agenda_was_empty=True)


class Source:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult((ACTIVITY,), 0)


class FakeResponse:
    def __init__(self, status: int, payload: bytes) -> None:
        self.status = status
        self._payload = payload

    def read(self, amt: int | None = None) -> bytes:
        return self._payload


class FakeTelegram:
    def __init__(self, *steps: object) -> None:
        self.steps = list(steps)
        self.requests: list[dict] = []

    def __call__(self) -> "FakeTelegram":
        return self

    def request(self, method, url, body, headers) -> None:
        self.requests.append({"method": method, "url": url, "body": json.loads(body)})
        step = self.steps[0] if len(self.steps) == 1 else self.steps.pop(0)
        if isinstance(step, BaseException):
            raise step
        self._step = step

    def getresponse(self) -> FakeResponse:
        return FakeResponse(*self._step)

    def close(self) -> None:
        pass


def idle_updates(actions, **kwargs) -> None:
    """Sustituye la recepción de mensajes para que el test no abra la red."""
    while not kwargs["should_stop"]():
        kwargs["sleep"](0.005)


def seed_families(
    path: Path, *chat_ids: int, home_area: str | None = None
) -> tuple[SqliteFamilyAccounts, SqliteDeliveryLog]:
    database = SqliteDatabase(path)
    accounts = SqliteFamilyAccounts(database)
    for chat_id in chat_ids or (CHAT_ID,):
        accounts.save_family_account(
            FamilyAccount(
                chat_id,
                FamilyState.ACTIVE,
                date(2026, 12, 1),
                home_area=home_area,
            )
        )
    return accounts, SqliteDeliveryLog(database)


class Time:
    def __init__(self, start: datetime, end: datetime) -> None:
        self.now = start.astimezone(UTC)
        self.end = end.astimezone(UTC)

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def stop(self) -> bool:
        return self.now >= self.end


def run_schedule(path: Path, telegram: FakeTelegram, start: datetime, end: datetime):
    moments = Time(start, end)
    accounts, log = seed_families(path)
    sender = TelegramMessageSender(
        TOKEN, connection_factory=telegram, sleep=moments.sleep
    )
    run_weekly_schedule(
        lambda friday: send_weekly_to_families(
            friday,
            accounts=accounts,
            source=Source(),
            sender=sender,
            log=log,
            profile_defaults=ProfileDefaults(),
        ),
        send_time=time(9),
        clock=lambda: moments.now,
        sleep=moments.sleep,
        should_stop=moments.stop,
    )


def rows(path: Path, table: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(f"SELECT * FROM {table}").fetchall()
    finally:
        connection.close()


START = datetime(2026, 12, 11, 15, tzinfo=MADRID)
END = datetime(2026, 12, 12, 12, tzinfo=MADRID)


def test_late_start_sends_once_and_records_only_friday_and_fingerprints(
    tmp_path: Path,
) -> None:
    (tmp_path / "data").mkdir()
    path = tmp_path / "data" / "log.db"
    telegram = FakeTelegram((200, OK))

    run_schedule(path, telegram, START, END)

    assert len(telegram.requests) == 1
    request = telegram.requests[0]
    assert request["url"] == f"/bot{TOKEN}/sendMessage"
    assert set(request["body"]) == {
        "chat_id",
        "text",
        "parse_mode",
        "disable_web_page_preview",
        "reply_markup",
    }
    assert request["body"]["chat_id"] == CHAT_ID
    assert "Taller ficticio" in request["body"]["text"]
    assert rows(path, "weekly_deliveries") == [(CHAT_ID, "2026-12-11")]
    stored = rows(path, "delivered_activities")
    assert len(stored) == 1
    flat = json.dumps([row[2:] for row in stored])
    assert TOKEN not in flat
    assert "Taller" not in flat
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_special_characters_reach_telegram_escaped(tmp_path: Path) -> None:
    hostile = CulturalActivitySummary(
        title='Taller <b>"A&B"</b>',
        venue="Sala <i>x</i> & co",
        area="Centro",
        start_date=FRIDAY,
        start_time=None,
        source="Ayuntamiento de Madrid",
        source_url='https://www.madrid.es/a?x=1&y="2"',
    )

    class HostileSource:
        def find_cultural_activities(self) -> ActivitySearchResult:
            return ActivitySearchResult((hostile,), 0)

    path = tmp_path / "log.db"
    telegram = FakeTelegram((200, OK))
    moments = Time(START, END)
    accounts, log = seed_families(path)
    sender = TelegramMessageSender(
        TOKEN, connection_factory=telegram, sleep=moments.sleep
    )
    run_weekly_schedule(
        lambda friday: send_weekly_to_families(
            friday,
            accounts=accounts,
            source=HostileSource(),
            sender=sender,
            log=log,
            profile_defaults=ProfileDefaults(),
        ),
        send_time=time(9),
        clock=lambda: moments.now,
        sleep=moments.sleep,
        should_stop=moments.stop,
    )

    body = telegram.requests[0]["body"]
    text = body["text"]
    assert len(telegram.requests) == 1
    assert body["parse_mode"] == "HTML"
    assert body["disable_web_page_preview"] is True
    assert "&lt;b&gt;" in text and "&lt;i&gt;" in text and "&amp;" in text
    assert '<a href="https://www.madrid.es/a?x=1&amp;y=&quot;2&quot;">' in text
    assert text.count("<b>") == 3 and text.count("<a ") == 1
    assert "👶 sin detectar" in text
    assert "http" not in re.sub(r"<[^>]*>", "", text)
    assert rows(path, "weekly_deliveries") == [(CHAT_ID, "2026-12-11")]


def test_new_process_on_same_file_does_not_send_again(tmp_path: Path) -> None:
    path = tmp_path / "log.db"
    first = FakeTelegram((200, OK))
    run_schedule(path, first, START, END)

    second = FakeTelegram((200, OK))
    run_schedule(path, second, START + timedelta(hours=1), END)

    assert len(first.requests) == 1
    assert second.requests == []


def test_unconfirmed_delivery_is_retried_by_the_scheduler(tmp_path: Path) -> None:
    path = tmp_path / "log.db"
    telegram = FakeTelegram(
        RemoteDisconnected("fallo"),
        RemoteDisconnected("fallo"),
        RemoteDisconnected("fallo"),
        (200, OK),
    )

    run_schedule(path, telegram, START, END)

    assert len(telegram.requests) == 4
    assert rows(path, "weekly_deliveries") == [(CHAT_ID, "2026-12-11")]


def test_permanent_error_leaves_no_record_and_does_not_leak_token(
    tmp_path: Path, capsys
) -> None:
    path = tmp_path / "log.db"
    telegram = FakeTelegram((403, b'{"ok": false}'))

    run_schedule(path, telegram, START, START + timedelta(hours=1))

    assert rows(path, "weekly_deliveries") == []
    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err


def environment(path: Path) -> dict[str, str]:
    return {
        "TELEGRAM_BOT_TOKEN": TOKEN,
        "LLM_KEY_MASTER_KEY": MASTER_KEY,
        "CONTROLLER_CONTACT": "responsable@example.org",
        "DATABASE_PATH": str(path),
    }


def run_main(
    monkeypatch: pytest.MonkeyPatch,
    path: Path,
    telegram: FakeTelegram,
    source: type,
    *,
    environ: dict[str, str] | None = None,
) -> int:
    monkeypatch.chdir(ROOT)
    moments = Time(START, END)

    def schedule(deliver, **kwargs) -> None:
        run_weekly_schedule(
            deliver,
            send_time=kwargs["send_time"],
            clock=lambda: moments.now,
            sleep=moments.sleep,
            should_stop=moments.stop,
        )

    def sender(token, *, sleep):
        return TelegramMessageSender(
            token, connection_factory=telegram, sleep=moments.sleep
        )

    monkeypatch.setattr(root, "MadridActivitySource", source)
    monkeypatch.setattr(root, "madrid_libraries_source", EmptySource)
    monkeypatch.setattr(root, "TelegramMessageSender", sender)
    monkeypatch.setattr(root, "run_weekly_schedule", schedule)
    monkeypatch.setattr(root, "run_telegram_updates", idle_updates)
    return root.main(environ or environment(path))


def test_main_runs_the_real_wiring_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    path = tmp_path / "log.db"
    seed_families(path, CHAT_ID, OTHER_CHAT_ID)
    telegram = FakeTelegram((200, OK))

    code = run_main(monkeypatch, path, telegram, Source)

    assert code == 0
    messages = [
        request
        for request in telegram.requests
        if request["url"].endswith("/sendMessage")
    ]
    assert sorted(request["body"]["chat_id"] for request in messages) == [
        CHAT_ID,
        OTHER_CHAT_ID,
    ]
    assert rows(path, "weekly_deliveries") == [
        (CHAT_ID, "2026-12-11"),
        (OTHER_CHAT_ID, "2026-12-11"),
    ]
    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err


def test_a_family_that_rejects_messages_does_not_stop_the_others(
    tmp_path: Path,
) -> None:
    path = tmp_path / "log.db"
    accounts, log = seed_families(path, CHAT_ID, OTHER_CHAT_ID)
    telegram = FakeTelegram((403, b'{"ok": false}'), (200, OK))
    sender = TelegramMessageSender(
        TOKEN, connection_factory=telegram, sleep=lambda seconds: None
    )

    send_weekly_to_families(
        FRIDAY,
        accounts=accounts,
        source=Source(),
        sender=sender,
        log=log,
        profile_defaults=ProfileDefaults(),
    )

    assert [request["body"]["chat_id"] for request in telegram.requests] == [
        CHAT_ID,
        OTHER_CHAT_ID,
    ]
    assert rows(path, "weekly_deliveries") == [(OTHER_CHAT_ID, "2026-12-11")]


def test_a_transient_failure_is_raised_after_serving_the_other_families(
    tmp_path: Path,
) -> None:
    path = tmp_path / "log.db"
    accounts, log = seed_families(path, CHAT_ID, OTHER_CHAT_ID)
    telegram = FakeTelegram(
        RemoteDisconnected("fallo"),
        RemoteDisconnected("fallo"),
        RemoteDisconnected("fallo"),
        (200, OK),
    )
    sender = TelegramMessageSender(
        TOKEN, connection_factory=telegram, sleep=lambda seconds: None
    )

    with pytest.raises(MessageDeliveryError):
        send_weekly_to_families(
            FRIDAY,
            accounts=accounts,
            source=Source(),
            sender=sender,
            log=log,
            profile_defaults=ProfileDefaults(),
        )

    assert rows(path, "weekly_deliveries") == [(OTHER_CHAT_ID, "2026-12-11")]


HOME_AREA = "Zona-Centinela-Alfa"
OTHER_AREA = "Zona-Centinela-Gamma"


class AreasSource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult(
            tuple(
                CulturalActivitySummary(
                    title=title,
                    venue="Centro cultural de ejemplo",
                    area=area,
                    start_date=FRIDAY,
                    start_time=time(10),
                    source="Ayuntamiento de Madrid",
                    source_url=f"https://www.madrid.es/{title.lower()}",
                    min_age_years=3,
                )
                for title, area in (("Segunda", OTHER_AREA), ("Primera", HOME_AREA))
            ),
            0,
        )


def test_family_area_never_leaves_the_process(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG")
    path = tmp_path / "log.db"
    seed_families(path, home_area=HOME_AREA)
    telegram = FakeTelegram((200, OK))

    code = run_main(monkeypatch, path, telegram, AreasSource)

    assert code == 0
    messages = [
        request
        for request in telegram.requests
        if request["url"].endswith("/sendMessage")
    ]
    assert len(messages) == 1
    outgoing = json.dumps(telegram.requests, ensure_ascii=False)
    text = messages[0]["body"]["text"]
    # La ordenación se aplica con títulos genéricos, sin nombres de zona.
    assert text.index("Primera") < text.index("Segunda")
    assert text.index("En tu distrito") < text.index("En otros distritos")
    assert "centinela" not in text.lower()
    assert len(rows(path, "delivered_activities")) == 2
    captured = capsys.readouterr()
    for surface in (outgoing, captured.out, captured.err, caplog.text):
        assert HOME_AREA not in surface


def test_invalid_profile_defaults_fail_without_leaking_area(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = tmp_path / "config"
    config.mkdir()
    for name in ("areas.yml", "privacy_notice.yml"):
        (config / name).write_text(
            (ROOT / "config" / name).read_text(encoding="utf-8"), encoding="utf-8"
        )
    (config / "profile_defaults.yml").write_text(
        f"nearby_areas:\n  - {HOME_AREA}\n  - 7\n", encoding="utf-8"
    )
    path = tmp_path / "log.db"
    telegram = FakeTelegram((200, OK))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(root, "run_telegram_updates", idle_updates)

    code = root.main(environment(path))

    captured = capsys.readouterr()
    assert code == 2
    assert telegram.requests == []
    assert not path.exists()
    assert HOME_AREA not in captured.out + captured.err
