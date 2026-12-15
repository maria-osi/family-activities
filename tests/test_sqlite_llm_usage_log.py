import json
import logging
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from provider_interpreter_support import Network

from family_culture_bot.application.answer_activity_question import (
    QueryInterpreterFailure,
)
from family_culture_bot.application.llm_usage_recorder import (
    LlmUsage,
    LlmUsageRecorderGroup,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.llm_usage_cost import LlmPrice
from family_culture_bot.infrastructure.langfuse.langfuse_usage_recorder import (
    LangfuseUsageRecorder,
)
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    OpenAIQueryInterpreter,
)
from family_culture_bot.infrastructure.sqlite.database import (
    DatabaseError,
    SqliteDatabase,
)
from family_culture_bot.infrastructure.sqlite.llm_usage_log import SqliteLlmUsageLog

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
TODAY = date(2026, 12, 15)
PRICES = {(LlmProvider.OPENAI, "gpt-test"): LlmPrice(Decimal("0.15"), Decimal("0.60"))}
COLUMNS = [
    "day", "provider", "outcome", "calls", "total_latency_ms", "max_latency_ms",
    "input_tokens", "output_tokens", "calls_without_tokens",
    "estimated_cost_microusd", "calls_without_cost",
]  # fmt: skip


def make(tmp_path: Path, now: datetime = NOW) -> tuple[SqliteLlmUsageLog, Path]:
    path = tmp_path / "bot.db"
    return SqliteLlmUsageLog(SqliteDatabase(path), PRICES, now=lambda: now), path


def usage(**changes) -> LlmUsage:
    values = dict(  # noqa: C408
        provider=LlmProvider.OPENAI, model="gpt-test", input_tokens=120,
        output_tokens=30, latency_ms=250, succeeded=True, failure=None,
    )  # fmt: skip
    return LlmUsage(**(values | changes))


def rows(path: Path) -> list[tuple]:
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT * FROM llm_usage_daily ORDER BY 1,2,3"
        ).fetchall()


def test_successful_call_adds_to_daily_provider_total(tmp_path: Path) -> None:
    log, path = make(tmp_path)

    log.record_llm_usage(usage())

    # día, proveedor, resultado, llamadas, latencia total y máxima, tokens,
    # sin tokens, coste (120*0.15 + 30*0.60 = 36) y sin coste.
    assert rows(path) == [
        ("2026-12-15", "openai", "ok", 1, 250, 250, 120, 30, 0, 36, 0)
    ]


def test_same_day_provider_and_outcome_sum_with_max_latency(tmp_path: Path) -> None:
    log, path = make(tmp_path)

    log.record_llm_usage(usage())
    log.record_llm_usage(usage(latency_ms=100, input_tokens=10, output_tokens=0))

    assert rows(path) == [
        ("2026-12-15", "openai", "ok", 2, 350, 250, 130, 30, 0, 38, 0)
    ]


def test_failure_outcome_is_its_own_row(tmp_path: Path) -> None:
    log, path = make(tmp_path)

    log.record_llm_usage(
        usage(failure=QueryInterpreterFailure.REJECTED_KEY, succeeded=False,
              input_tokens=None, output_tokens=None)
    )  # fmt: skip

    assert rows(path) == [
        ("2026-12-15", "openai", "rejected_key", 1, 250, 250, 0, 0, 1, 0, 1)
    ]


@pytest.mark.parametrize(
    ("changes", "without_tokens", "without_cost", "cost"),
    [
        ({"input_tokens": None, "output_tokens": None}, 1, 1, 0),
        ({"output_tokens": None}, 1, 1, 0),
        ({"model": "sin-precio"}, 0, 1, 0),
    ],
)
def test_call_without_tokens_or_price_counts_without_cost(
    tmp_path: Path, changes, without_tokens, without_cost, cost
) -> None:
    log, path = make(tmp_path)

    log.record_llm_usage(usage(**changes))

    row = rows(path)[0]
    assert (row[3], row[4], row[8], row[9], row[10]) == (
        1, 250, without_tokens, cost, without_cost,
    )  # fmt: skip


def test_day_uses_the_europe_madrid_calendar(tmp_path: Path) -> None:
    late = datetime(2026, 12, 15, 23, 30, tzinfo=UTC)  # ya es 16 en Madrid
    log, path = make(tmp_path, late)

    log.record_llm_usage(usage())

    assert rows(path)[0][0] == "2026-12-16"


def test_recording_purges_rows_older_than_retention(tmp_path: Path) -> None:
    log, path = make(tmp_path)
    old, edge = (TODAY - timedelta(days=d) for d in (91, 90))
    with sqlite3.connect(path) as connection:
        for day in (old, edge):
            connection.execute(
                "INSERT INTO llm_usage_daily (day, provider, outcome, calls)"
                " VALUES (?, 'groq', 'ok', 1)",
                (day.isoformat(),),
            )

    log.record_llm_usage(usage())

    assert [row[0] for row in rows(path)] == [edge.isoformat(), TODAY.isoformat()]


def test_daily_table_has_only_aggregate_columns(tmp_path: Path) -> None:
    _, path = make(tmp_path)

    with sqlite3.connect(path) as connection:
        columns = [
            r[1] for r in connection.execute("PRAGMA table_info(llm_usage_daily)")
        ]

    assert columns == COLUMNS


def test_table_holds_no_question_key_or_chat_id(tmp_path: Path) -> None:
    log, path = make(tmp_path)
    question, key = "pregunta-privada-zeta en Sol", "sk-clave-privada-zeta"
    body = json.dumps(
        {
            "choices": [{"message": {"content": '{"area":"Sol","date_phrase":"hoy"}'}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 4},
        }
    ).encode()
    OpenAIQueryInterpreter(
        key, "gpt-test", AreaMap({"Centro": ("Sol",)}),
        connection_factory=Network((200, body)), usage_recorder=log,
    ).interpret_activity_question(question, today=TODAY)  # fmt: skip

    with sqlite3.connect(path) as connection:
        dump = "\n".join(connection.iterdump())

    assert "llm_usage_daily" in dump
    for secret in ("privada-zeta", key, "424242"):
        assert secret not in dump


class BrokenDatabase:
    def __init__(self, error: BaseException) -> None:
        self.error = error

    def transaction(self):
        raise self.error


@pytest.mark.parametrize(
    "error", [DatabaseError(), sqlite3.OperationalError("database is locked")]
)
def test_database_failure_is_logged_without_raising(caplog, error) -> None:
    log = SqliteLlmUsageLog(BrokenDatabase(error), PRICES, now=lambda: NOW)

    with caplog.at_level(logging.WARNING):
        log.record_llm_usage(usage())

    assert type(error).__name__ in caplog.text
    assert "locked" not in caplog.text and "gpt-test" not in caplog.text


def test_concurrent_records_sum_in_the_same_row(tmp_path: Path) -> None:
    log, path = make(tmp_path)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: log.record_llm_usage(usage()), range(40)))

    assert [(r[3], r[4]) for r in rows(path)] == [(40, 40 * 250)]


def test_local_failure_does_not_stop_langfuse_and_vice_versa(tmp_path: Path) -> None:
    class Spy:
        def __init__(self) -> None:
            self.seen: list[LlmUsage] = []

        def record_llm_usage(self, u: LlmUsage) -> None:
            self.seen.append(u)

    broken = SqliteLlmUsageLog(BrokenDatabase(DatabaseError()), PRICES, now=lambda: NOW)
    spy = Spy()
    LlmUsageRecorderGroup((broken, spy)).record_llm_usage(usage())
    assert len(spy.seen) == 1

    log, path = make(tmp_path)
    langfuse = LangfuseUsageRecorder(
        "pk", "sk", "https://langfuse.example",
        connection_factory=Network(OSError(), OSError()),
        submit=lambda work: work(), now=lambda: NOW,
    )  # fmt: skip
    for group in ((langfuse, log), (log, langfuse)):
        LlmUsageRecorderGroup(group).record_llm_usage(usage())
    assert rows(path)[0][3] == 2


def test_reading_returns_rows_since_the_given_day(tmp_path: Path) -> None:
    log, _ = make(tmp_path)
    log.record_llm_usage(usage())

    assert [r.calls for r in log.find_daily_llm_usage(TODAY)] == [1]
    assert log.find_daily_llm_usage(TODAY + timedelta(days=1)) == ()
