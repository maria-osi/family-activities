from dataclasses import dataclass
from typing import Protocol

from family_culture_bot.domain.llm_provider import LlmProvider


@dataclass(frozen=True)
class LlmUsage:
    """Metadatos de una llamada a un proveedor de IA.

    No lleva el texto de la pregunta, la respuesta, la clave ni el chat.
    """

    provider: LlmProvider
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    succeeded: bool


class LlmUsageRecorder(Protocol):
    def record_llm_usage(self, usage: LlmUsage) -> None:
        """Registra el consumo de una llamada.

        La implementación no lanza excepciones: observar el consumo nunca debe
        romper la respuesta a la familia.
        """
        ...
