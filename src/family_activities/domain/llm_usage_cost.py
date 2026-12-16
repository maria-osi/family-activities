from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LlmPrice:
    """Precio de un modelo en dólares por millón de tokens."""

    input_usd_per_million: Decimal
    output_usd_per_million: Decimal


def estimate_llm_cost_microusd(
    price: LlmPrice | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> int | None:
    """Coste estimado en micro-dólares; ``None`` si falta el precio o un recuento."""
    if price is None or input_tokens is None or output_tokens is None:
        return None
    # Tokens por dólares por millón de tokens son micro-dólares.
    return round(
        input_tokens * price.input_usd_per_million
        + output_tokens * price.output_usd_per_million
    )
