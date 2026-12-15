from dataclasses import dataclass
from typing import Protocol

from family_culture_bot.application.answer_activity_question import (
    QueryInterpreterFailure,
)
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
    failure: QueryInterpreterFailure | None = None


class LlmUsageRecorder(Protocol):
    def record_llm_usage(self, usage: LlmUsage) -> None:
        """Registra el consumo de una llamada.

        La implementación no lanza excepciones: observar el consumo nunca debe
        romper la respuesta a la familia.
        """
        ...


class LlmUsageRecorderGroup:
    """Entrega cada uso a varios registros, en orden."""

    def __init__(self, recorders: tuple[LlmUsageRecorder, ...]) -> None:
        self._recorders = recorders

    def record_llm_usage(self, usage: LlmUsage) -> None:
        for recorder in self._recorders:
            recorder.record_llm_usage(usage)
