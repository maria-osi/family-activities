from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

from family_culture_bot.domain.retention import LLM_USAGE_RETENTION_DAYS


@dataclass(frozen=True)
class DailyLlmUsage:
    """Totales de un día, un proveedor y un resultado. Sin datos de familias."""

    day: date
    provider: str
    outcome: str
    calls: int
    total_latency_ms: int
    max_latency_ms: int
    input_tokens: int
    output_tokens: int
    calls_without_tokens: int
    estimated_cost_microusd: int
    calls_without_cost: int


class LlmUsageLog(Protocol):
    def find_daily_llm_usage(self, since: date) -> tuple[DailyLlmUsage, ...]:
        """Devuelve los totales con día igual o posterior a ``since``."""
        ...


def find_llm_usage_retention_days() -> int:
    return LLM_USAGE_RETENTION_DAYS


def find_llm_usage_summary(
    *, log: LlmUsageLog, today: date, days: int
) -> tuple[DailyLlmUsage, ...]:
    since = today - timedelta(days=days - 1)
    rows = log.find_daily_llm_usage(since)
    return tuple(sorted(rows, key=lambda row: (row.day, row.provider, row.outcome)))
