import math
from decimal import Decimal
from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.llm_usage_cost import LlmPrice

_PRICE_KEYS = frozenset({"input", "output"})


class _UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ConstructorError(problem="El YAML contiene claves duplicadas.")
        return mapping


def _is_amount(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


class YamlLlmPriceReader:
    """Lee los precios por proveedor y modelo, en dólares por millón de tokens."""

    def __init__(self, path: Path = Path("config/llm_prices.yml")) -> None:
        self._path = path

    def find_llm_prices(self) -> dict[tuple[LlmProvider, str], LlmPrice]:
        try:
            document = self._path.read_text(encoding="utf-8")
        except FileNotFoundError as cause:
            raise domain_error(
                ErrorLabel.LLM_PRICES, ErrorReason.MISSING, cause=cause
            ) from None
        except (UnicodeDecodeError, OSError) as cause:
            raise domain_error(
                ErrorLabel.LLM_PRICES, ErrorReason.UNREADABLE, cause=cause
            ) from None
        try:
            configuration = yaml.load(document, Loader=_UniqueKeySafeLoader)
        except (yaml.YAMLError, RecursionError, ValueError) as cause:
            raise domain_error(
                ErrorLabel.LLM_PRICES, ErrorReason.INVALID_YAML, cause=cause
            ) from None
        if not isinstance(configuration, dict) or set(configuration) != {"prices"}:
            raise domain_error(ErrorLabel.LLM_PRICES, ErrorReason.INVALID_SHAPE)
        providers = configuration["prices"]
        if not isinstance(providers, dict):
            raise domain_error(ErrorLabel.LLM_PRICES, ErrorReason.INVALID_SHAPE)
        prices: dict[tuple[LlmProvider, str], LlmPrice] = {}
        for name, models in providers.items():
            if name not in {provider.value for provider in LlmProvider}:
                raise domain_error(ErrorLabel.LLM_PRICES, ErrorReason.INVALID_SHAPE)
            if not isinstance(models, dict):
                raise domain_error(ErrorLabel.LLM_PRICES, ErrorReason.INVALID_SHAPE)
            for model, price in models.items():
                if (
                    not isinstance(model, str)
                    or not model.strip()
                    or not isinstance(price, dict)
                    or set(price) != _PRICE_KEYS
                    or not all(_is_amount(value) for value in price.values())
                ):
                    raise domain_error(ErrorLabel.LLM_PRICES, ErrorReason.INVALID_SHAPE)
                prices[LlmProvider(name), model.strip()] = LlmPrice(
                    Decimal(str(price["input"])), Decimal(str(price["output"]))
                )
        return prices
