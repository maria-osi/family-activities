from decimal import Decimal

import pytest

from family_culture_bot.domain.llm_usage_cost import (
    LlmPrice,
    estimate_llm_cost_microusd,
)
from family_culture_bot.domain.retention import (
    LLM_USAGE_RETENTION_DAYS,
    find_llm_usage_cutoff,
)

PRICE = LlmPrice(Decimal("0.15"), Decimal("0.60"))


def test_estimate_multiplies_tokens_by_price_per_million() -> None:
    # 120 * 0.15 + 30 * 0.60 = 36 micro-dólares.
    assert estimate_llm_cost_microusd(PRICE, 120, 30) == 36


@pytest.mark.parametrize(
    ("price", "input_tokens", "output_tokens"),
    [(None, 1, 1), (PRICE, None, 1), (PRICE, 1, None), (PRICE, None, None)],
)
def test_estimate_returns_none_without_price_or_tokens(
    price, input_tokens, output_tokens
) -> None:
    assert estimate_llm_cost_microusd(price, input_tokens, output_tokens) is None


def test_zero_tokens_cost_zero_not_none() -> None:
    assert estimate_llm_cost_microusd(PRICE, 0, 0) == 0


def test_retention_cutoff_is_90_days_before_today() -> None:
    from datetime import date

    assert LLM_USAGE_RETENTION_DAYS == 90
    assert find_llm_usage_cutoff(date(2026, 12, 15)) == date(2026, 9, 16)
