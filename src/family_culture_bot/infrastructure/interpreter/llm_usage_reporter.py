import json
import time
from collections.abc import Callable

from family_culture_bot.application.answer_activity_question import (
    QueryInterpreterFailure,
)
from family_culture_bot.application.llm_usage_recorder import (
    LlmUsage,
    LlmUsageRecorder,
)
from family_culture_bot.domain.llm_provider import LlmProvider

TokenCounts = tuple[int | None, int | None]


def read_token_counts(
    raw: bytes, container: str, input_key: str, output_key: str
) -> TokenCounts:
    """Lee los tokens de la respuesta del proveedor; ``None`` si no vienen."""
    try:
        usage = json.loads(raw)[container]
    except (TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError):
        return None, None
    if not isinstance(usage, dict):
        return None, None
    return _count(usage.get(input_key)), _count(usage.get(output_key))


def _count(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


class LlmUsageReporter:
    """Mide cada llamada a un proveedor y la entrega al registro, si lo hay."""

    def __init__(
        self,
        provider: LlmProvider,
        recorder: LlmUsageRecorder | None,
        read_counts: Callable[[bytes], TokenCounts],
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._provider = provider
        self._recorder = recorder
        self._read_counts = read_counts
        self._clock = clock

    def start(self) -> float:
        return self._clock()

    def report(
        self,
        model: str,
        started: float,
        raw: bytes | None,
        failure: QueryInterpreterFailure | None,
    ) -> None:
        if self._recorder is None:
            return
        input_tokens, output_tokens = (
            (None, None) if raw is None else self._read_counts(raw)
        )
        self._recorder.record_llm_usage(
            LlmUsage(
                provider=self._provider,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=max(0, round((self._clock() - started) * 1000)),
                succeeded=failure is None,
                failure=failure,
            )
        )
