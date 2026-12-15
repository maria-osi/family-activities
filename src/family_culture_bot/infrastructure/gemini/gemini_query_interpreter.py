import json
import time
from collections.abc import Callable
from http import HTTPStatus
from http.client import HTTPSConnection
from urllib.parse import quote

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

DEFAULT_GEMINI_MODEL = "gemini-2.0-flash-001"
_HOST = "generativelanguage.googleapis.com"


def _open_gemini_connection() -> Connection:
    return HTTPSConnection(_HOST, timeout=TIMEOUT_SECONDS)  # type: ignore[return-value]


def _payload(
    model: str,
    instructions: str,
    question: str,
    schema: dict[str, object],
    max_tokens: int,
) -> dict[str, object]:
    del model
    return {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": question}]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
            "responseSchema": schema,
        },
    }


def _parse(raw: bytes) -> object:
    return json.loads(raw)["candidates"][0]["content"]["parts"][0]["text"]


def _headers(api_key: str) -> dict[str, str]:
    return {"x-goog-api-key": api_key, "Content-Type": "application/json"}


class GeminiQueryInterpreter(HttpQueryInterpreter):
    def __init__(
        self,
        api_key: str,
        model: str,
        area_map: AreaMap,
        *,
        connection_factory: Callable[[], Connection] = _open_gemini_connection,
        usage_recorder: LlmUsageRecorder | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        path = f"/v1beta/models/{quote(model.strip(), safe='')}:generateContent"
        super().__init__(
            api_key,
            model,
            area_map,
            connection_factory=connection_factory,
            usage_reporter=LlmUsageReporter(
                LlmProvider.GEMINI,
                usage_recorder,
                lambda raw: read_token_counts(
                    raw, "usageMetadata", "promptTokenCount", "candidatesTokenCount"
                ),
                clock=clock,
            ),
            path=path,
            build_payload=_payload,
            parse_content=_parse,
            headers=_headers,
            rejected_statuses=frozenset(
                {
                    HTTPStatus.BAD_REQUEST,
                    HTTPStatus.UNAUTHORIZED,
                    HTTPStatus.FORBIDDEN,
                }
            ),
        )
