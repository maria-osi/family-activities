from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal

from family_culture_bot.application.find_llm_usage_summary import DailyLlmUsage

_DEFAULT_DAYS = 7
_MICRO = Decimal(1_000_000)


def parse_llm_usage_days(args: Sequence[str], limit: int) -> int | None:
    """Días pedidos con ``--days N`` (1 a ``limit``); ``None`` si no son válidos."""
    if not args:
        return _DEFAULT_DAYS
    if len(args) != 2 or args[0] != "--days":
        return None
    text = args[1]
    if not (text.isascii() and text.isdigit()):
        return None
    days = int(text)
    return days if 1 <= days <= limit else None


def _dollars(microusd: int) -> str:
    return f"${Decimal(microusd) / _MICRO:.6f}"


def _describe(rows: list[DailyLlmUsage]) -> list[str]:
    calls = sum(row.calls for row in rows)
    successes = sum(row.calls for row in rows if row.outcome == "ok")
    failures: dict[str, int] = defaultdict(int)
    for row in rows:
        if row.outcome != "ok":
            failures[row.outcome] += row.calls
    failed = ", ".join(f"{name} {count}" for name, count in sorted(failures.items()))
    total_ms = sum(row.total_latency_ms for row in rows)
    max_ms = max(row.max_latency_ms for row in rows)
    without_tokens = sum(row.calls_without_tokens for row in rows)
    without_cost = sum(row.calls_without_cost for row in rows)
    input_tokens = sum(row.input_tokens for row in rows)
    output_tokens = sum(row.output_tokens for row in rows)
    cost = sum(row.estimated_cost_microusd for row in rows)
    lines = [
        f"  llamadas {calls}, éxitos {successes}, fallos: {failed or 'ninguno'}",
        f"  latencia media {round(total_ms / calls)} ms, máxima {max_ms} ms",
        f"  tokens: entrada {input_tokens}, salida {output_tokens}",
        f"  coste estimado {_dollars(cost)}",
    ]
    if without_tokens:
        lines.append(f"  llamadas sin tokens: {without_tokens}")
    if without_cost:
        lines.append(f"  llamadas sin precio, sin coste: {without_cost}")
    return lines


def format_llm_usage_summary(rows: tuple[DailyLlmUsage, ...], days: int) -> str:
    if not rows:
        return f"Sin datos de consumo de IA en los últimos {days} días."
    lines = [f"Consumo de IA de los últimos {days} días (costes estimados)."]
    by_day: dict[tuple[str, str], list[DailyLlmUsage]] = defaultdict(list)
    by_provider: dict[str, list[DailyLlmUsage]] = defaultdict(list)
    for row in rows:
        by_day[row.day.isoformat(), row.provider].append(row)
        by_provider[row.provider].append(row)
    for (day, provider), group in sorted(by_day.items()):
        lines.append(f"{day} {provider}")
        lines.extend(_describe(group))
    lines.append("")
    lines.append("Total del periodo por proveedor")
    for provider, group in sorted(by_provider.items()):
        lines.append(provider)
        lines.extend(_describe(group))
    return "\n".join(lines)
