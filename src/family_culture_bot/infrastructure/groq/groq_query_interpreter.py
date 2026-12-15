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

DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"

_HOST = "api.groq.com"
_PATH = "/openai/v1/chat/completions"
# gpt-oss razona antes de responder y esos tokens cuentan en el tope. Con esfuerzo
# por defecto gasta casi todos y Groq responde 400 json_validate_failed. Otros
# modelos no aceptan el parámetro.
_REASONING_MODEL_PREFIX = "openai/gpt-oss"
_REASONING_EFFORT = "low"


def _open_groq_connection() -> Connection:
    return HTTPSConnection(_HOST, timeout=TIMEOUT_SECONDS)  # type: ignore[return-value]


def _payload(
    model: str,
    instructions: str,
    question: str,
    schema: dict[str, object],
    max_tokens: int,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": question},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "activity_question",
                "strict": True,
                "schema": schema,
            },
        },
        "temperature": 0,
        "max_completion_tokens": max_tokens,
    }
    if model.startswith(_REASONING_MODEL_PREFIX):
        payload["reasoning_effort"] = _REASONING_EFFORT
    return payload


def _parse(raw: bytes) -> object:
    return json.loads(raw)["choices"][0]["message"]["content"]


def _headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


class GroqQueryInterpreter(HttpQueryInterpreter):
    def __init__(
        self,
        api_key: str,
        model: str,
        area_map: AreaMap,
        *,
        connection_factory: Callable[[], Connection] = _open_groq_connection,
        usage_recorder: LlmUsageRecorder | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(
            api_key,
            model,
            area_map,
            connection_factory=connection_factory,
            usage_reporter=LlmUsageReporter(
                LlmProvider.GROQ,
                usage_recorder,
                lambda raw: read_token_counts(
                    raw, "usage", "prompt_tokens", "completion_tokens"
                ),
                clock=clock,
            ),
            path=_PATH,
            build_payload=_payload,
            parse_content=_parse,
            headers=_headers,
            chain_cause=False,
        )
