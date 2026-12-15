import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from family_culture_bot import __main__ as root
from family_culture_bot.application.answer_activity_question import (
    QueryInterpreterFailure,
)
from family_culture_bot.application.llm_usage_recorder import LlmUsage
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.llm_usage_cost import LlmPrice
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase
from family_culture_bot.infrastructure.sqlite.llm_usage_log import SqliteLlmUsageLog
from family_culture_bot.presentation.cli.llm_usage_summary import (
    parse_llm_usage_days,
)

PRICES = {(LlmProvider.OPENAI, "gpt-test"): LlmPrice(Decimal(1), Decimal(2))}
TODAY = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return TODAY.astimezone(tz)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(root, "datetime", FixedDatetime)


def seed(path: Path) -> None:
    database = SqliteDatabase(path)
    for day in (14, 15):
        log = SqliteLlmUsageLog(
            database,
            PRICES,
            now=lambda day=day: datetime(2026, 12, day, 10, tzinfo=UTC),
        )
        log.record_llm_usage(
            LlmUsage(LlmProvider.OPENAI, "gpt-test", 100, 50, 200 + day, True)
        )
        log.record_llm_usage(
            LlmUsage(LlmProvider.CLAUDE, "sin-precio", None, None, 80, False,
                     QueryInterpreterFailure.TIMEOUT)
        )  # fmt: skip


def test_llm_usage_command_prints_daily_and_provider_totals(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    seed(tmp_path / "bot.db")

    code = root.main(
        {"DATABASE_PATH": str(tmp_path / "bot.db")}, ["llm-usage", "--days", "7"]
    )

    out = capsys.readouterr().out
    assert code == 0
    for expected in (
        "2026-12-14 openai", "2026-12-15 openai", "2026-12-15 claude",
        "timeout 1", "latencia media 214 ms, máxima 215 ms",
        "tokens: entrada 100, salida 50", "$0.000200",
        "llamadas sin tokens: 1", "llamadas sin precio, sin coste: 1",
        "Total del periodo por proveedor", "estimados",
    ):  # fmt: skip
        assert expected in out
    assert out.index("Total del periodo") > out.index("2026-12-15 openai")


def test_llm_usage_command_defaults_to_7_days_and_needs_only_the_database(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    seed(tmp_path / "bot.db")

    assert root.main({"DATABASE_PATH": str(tmp_path / "bot.db")}, ["llm-usage"]) == 0

    assert "últimos 7 días" in capsys.readouterr().out


def test_days_window_excludes_older_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    seed(tmp_path / "bot.db")

    root.main({"DATABASE_PATH": str(tmp_path / "bot.db")}, ["llm-usage", "--days", "1"])

    out = capsys.readouterr().out
    assert "2026-12-15 openai" in out and "2026-12-14 openai" not in out


def test_summary_without_data_says_so_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = root.main({"DATABASE_PATH": str(tmp_path / "bot.db")}, ["llm-usage"])

    assert code == 0
    assert "Sin datos de consumo de IA" in capsys.readouterr().out


@pytest.mark.parametrize(
    "argv",
    [
        ["llm-usage", "--days", "0"],
        ["llm-usage", "--days", "91"],
        ["llm-usage", "--days", "x"],
        ["llm-usage", "--days"],
        ["llm-usage", "--otro", "3"],
        ["desconocido"],
    ],
)
def test_llm_usage_command_rejects_invalid_arguments(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    code = root.main({"DATABASE_PATH": str(tmp_path / "bot.db")}, argv)

    captured = capsys.readouterr()
    assert code == 2
    assert "Uso:" in captured.err and captured.out == ""
    assert not (tmp_path / "bot.db").exists()


@pytest.mark.parametrize(
    ("args", "days"), [([], 7), (["--days", "90"], 90), (["--days", "1"], 1)]
)
def test_parse_days_accepts_default_and_limits(args, days) -> None:
    assert parse_llm_usage_days(args, 90) == days


def test_missing_database_path_exits_with_2_and_names_the_variable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert root.main({}, ["llm-usage"]) == 2

    assert "DATABASE_PATH" in capsys.readouterr().err


def test_unopenable_database_exits_with_1_without_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "no-existe" / "bot.db"

    assert root.main({"DATABASE_PATH": str(missing)}, ["llm-usage"]) == 1

    assert str(tmp_path) not in capsys.readouterr().err


def test_summary_has_no_question_key_or_chat_id(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    seed(tmp_path / "bot.db")
    root.main({"DATABASE_PATH": str(tmp_path / "bot.db")}, ["llm-usage"])

    out = capsys.readouterr().out

    for secret in ("pregunta", "sk-", "424242", "gpt-test", "sin-precio"):
        assert secret not in out


def test_summary_command_does_not_start_the_bot(tmp_path: Path, monkeypatch) -> None:
    def boom(*_, **__):
        raise AssertionError("arrancó el bot")

    monkeypatch.setattr(root, "run_telegram_updates", boom)
    monkeypatch.setattr(root, "TelegramMessageSender", boom)

    assert root.main({"DATABASE_PATH": str(tmp_path / "bot.db")}, ["llm-usage"]) == 0
    with sqlite3.connect(tmp_path / "bot.db") as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM llm_usage_daily"
        ).fetchone() == (0,)
