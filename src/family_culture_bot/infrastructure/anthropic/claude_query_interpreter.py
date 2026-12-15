import json
import time
from collections.abc import Callable
from http.client import HTTPSConnection

from family_culture_bot.application.llm_usage_recorder import LlmUsageRecorder
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.infrastructure.interpreter.http_query_interpreter import (
    TIMEOUT_SECONDS,
    Connection,
    HttpQueryInterpreter,
)
from family_culture_bot.infrastructure.interpreter.llm_usage_reporter import (
    LlmUsageReporter,
    read_token_counts,
)

DEFAULT_CLAUDE_MODEL = "claude-3-5-haiku-20241022"
_HOST = "api.anthropic.com"
_PATH = "/v1/messages"


def _open_claude_connection() -> Connection:
    return HTTPSConnection(_HOST, timeout=TIMEOUT_SECONDS)  # type: ignore[return-value]


def _payload(
    model: str,
    instructions: str,
    question: str,
    schema: dict[str, object],
    max_tokens: int,
) -> dict[str, object]:
    del schema
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": instructions,
        "messages": [{"role": "user", "content": question}],
        "temperature": 0,
    }


def _parse(raw: bytes) -> object:
    return json.loads(raw)["content"][0]["text"]


def _headers(api_key: str) -> dict[str, str]:
    return {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }


class ClaudeQueryInterpreter(HttpQueryInterpreter):
    def __init__(
        self,
        api_key: str,
        model: str,
        area_map: AreaMap,
        *,
        connection_factory: Callable[[], Connection] = _open_claude_connection,
        usage_recorder: LlmUsageRecorder | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(
            api_key,
            model,
            area_map,
            connection_factory=connection_factory,
            usage_reporter=LlmUsageReporter(
                LlmProvider.CLAUDE,
                usage_recorder,
                lambda raw: read_token_counts(
                    raw, "usage", "input_tokens", "output_tokens"
                ),
                clock=clock,
            ),
            path=_PATH,
            build_payload=_payload,
            parse_content=_parse,
            headers=_headers,
        )
