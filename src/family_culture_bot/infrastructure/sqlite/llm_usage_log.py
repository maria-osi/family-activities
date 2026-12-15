import logging
import sqlite3
from collections.abc import Callable, Mapping
from datetime import date, datetime
from zoneinfo import ZoneInfo

from family_culture_bot.application.find_llm_usage_summary import DailyLlmUsage
from family_culture_bot.application.llm_usage_recorder import LlmUsage
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.llm_usage_cost import (
    LlmPrice,
    estimate_llm_cost_microusd,
)
from family_culture_bot.domain.retention import find_llm_usage_cutoff
from family_culture_bot.infrastructure.sqlite.database import (
    DatabaseError,
    SqliteDatabase,
)

_MADRID = ZoneInfo("Europe/Madrid")
_OK = "ok"
_LOGGER = logging.getLogger(__name__)

_UPSERT = """
INSERT INTO llm_usage_daily (
    day, provider, outcome, calls, total_latency_ms, max_latency_ms,
    input_tokens, output_tokens, calls_without_tokens,
    estimated_cost_microusd, calls_without_cost
) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (day, provider, outcome) DO UPDATE SET
    calls = calls + 1,
    total_latency_ms = total_latency_ms + excluded.total_latency_ms,
    max_latency_ms = MAX(max_latency_ms, excluded.max_latency_ms),
    input_tokens = input_tokens + excluded.input_tokens,
    output_tokens = output_tokens + excluded.output_tokens,
    calls_without_tokens = calls_without_tokens + excluded.calls_without_tokens,
    estimated_cost_microusd =
        estimated_cost_microusd + excluded.estimated_cost_microusd,
    calls_without_cost = calls_without_cost + excluded.calls_without_cost
"""


class SqliteLlmUsageLog:
    """Totales diarios de consumo de IA por proveedor y resultado, sin familias."""

    def __init__(
        self,
        database: SqliteDatabase,
        prices: Mapping[tuple[LlmProvider, str], LlmPrice],
        *,
        now: Callable[[], datetime],
    ) -> None:
        self._database = database
        self._prices = prices
        self._now = now

    def record_llm_usage(self, usage: LlmUsage) -> None:
        today = self._now().astimezone(_MADRID).date()
        outcome = _OK if usage.failure is None else usage.failure.value
        cost = estimate_llm_cost_microusd(
            self._prices.get((usage.provider, usage.model)),
            usage.input_tokens,
            usage.output_tokens,
        )
        without_tokens = usage.input_tokens is None or usage.output_tokens is None
        values = (
            today.isoformat(),
            usage.provider.value,
            outcome,
            usage.latency_ms,
            usage.latency_ms,
            usage.input_tokens or 0,
            usage.output_tokens or 0,
            int(without_tokens),
            cost or 0,
            int(cost is None),
        )
        try:
            with self._database.transaction() as connection:
                connection.execute(_UPSERT, values)
                connection.execute(
                    "DELETE FROM llm_usage_daily WHERE day < ?",
                    (find_llm_usage_cutoff(today).isoformat(),),
                )
        except (DatabaseError, sqlite3.Error) as error:
            _LOGGER.warning(
                "No se pudo registrar el consumo de IA (%s).", type(error).__name__
            )

    def find_daily_llm_usage(self, since: date) -> tuple[DailyLlmUsage, ...]:
        with self._database.transaction() as connection:
            rows = connection.execute(
                "SELECT day, provider, outcome, calls, total_latency_ms,"
                " max_latency_ms, input_tokens, output_tokens,"
                " calls_without_tokens, estimated_cost_microusd, calls_without_cost"
                " FROM llm_usage_daily WHERE day >= ?"
                " ORDER BY day, provider, outcome",
                (since.isoformat(),),
            ).fetchall()
        return tuple(
            DailyLlmUsage(date.fromisoformat(row[0]), *row[1:]) for row in rows
        )
