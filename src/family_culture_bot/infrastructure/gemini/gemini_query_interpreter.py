import json
from collections.abc import Callable
from http import HTTPStatus
from http.client import HTTPSConnection
from urllib.parse import quote

from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.interpreter.http_query_interpreter import (
    INSTRUCTIONS,
    JSON_SCHEMA,
    TIMEOUT_SECONDS,
    Connection,
    HttpQueryInterpreter,
)

DEFAULT_GEMINI_MODEL = "gemini-2.0-flash-001"
_HOST = "generativelanguage.googleapis.com"


def _open_gemini_connection() -> Connection:
    return HTTPSConnection(_HOST, timeout=TIMEOUT_SECONDS)  # type: ignore[return-value]


def _payload(model: str, question: str) -> dict[str, object]:
    del model
    return {
        "systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
        "contents": [{"role": "user", "parts": [{"text": question}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseSchema": JSON_SCHEMA,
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
    ) -> None:
        path = f"/v1beta/models/{quote(model.strip(), safe='')}:generateContent"
        super().__init__(
            api_key,
            model,
            area_map,
            connection_factory=connection_factory,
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
