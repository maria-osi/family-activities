from decimal import Decimal
from pathlib import Path

import pytest

from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.llm_usage_cost import LlmPrice
from family_culture_bot.infrastructure.profiles.yaml_llm_price_reader import (
    YamlLlmPriceReader,
)

ROOT = Path(__file__).parent.parent
VALID = "prices:\n  openai:\n    modelo-x:\n      input: 0.15\n      output: 0.6\n"


def read(tmp_path: Path, document: str | None):
    path = tmp_path / "llm_prices.yml"
    if document is not None:
        path.write_text(document, encoding="utf-8")
    return YamlLlmPriceReader(path).find_llm_prices()


def test_reader_returns_prices_by_provider_and_model(tmp_path: Path) -> None:
    assert read(tmp_path, VALID) == {
        (LlmProvider.OPENAI, "modelo-x"): LlmPrice(Decimal("0.15"), Decimal("0.6"))
    }


def test_shipped_price_file_is_valid() -> None:
    prices = YamlLlmPriceReader(ROOT / "config" / "llm_prices.yml").find_llm_prices()

    assert (LlmProvider.OPENAI, "gpt-4o-mini") in prices


@pytest.mark.parametrize(
    "document",
    [
        None,
        "a: [sin cerrar",
        "- lista\n",
        "prices:\n  openai:\n    m:\n      input: -1\n      output: 1\n",
        "prices:\n  openai:\n    m:\n      input: caro\n      output: 1\n",
        "prices:\n  openai:\n    m:\n      input: true\n      output: 1\n",
        "prices:\n  openai:\n    m:\n      input: 1\n",
        "prices:\n  otro:\n    m:\n      input: 1\n      output: 1\n",
        "prices:\n  openai:\n    m:\n      input: 1\n      input: 2\n      output: 1\n",
    ],
)
def test_invalid_price_file_raises_catalog_error(
    tmp_path: Path, document: str | None
) -> None:
    with pytest.raises(DomainError) as raised:
        read(tmp_path, document)

    assert "precios de los proveedores de IA" in str(raised.value)
    assert str(tmp_path) not in str(raised.value)
