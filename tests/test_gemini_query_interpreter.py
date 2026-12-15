import json
from datetime import date

import pytest
from provider_interpreter_support import Network

from family_culture_bot.application.answer_activity_question import (
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.gemini.gemini_query_interpreter import (
    DEFAULT_GEMINI_MODEL,
    GeminiQueryInterpreter,
)

API_KEY = "AIza-fake-for-tests"
MODEL = "gemini/test model"
TODAY = date(2026, 12, 14)
AREA_MAP = AreaMap({"Centro": ()})


def reply(content: object) -> tuple[int, bytes]:
    text = content if isinstance(content, str) else json.dumps(content)
    payload = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    return 200, json.dumps(payload).encode()


def make(network: Network) -> GeminiQueryInterpreter:
    return GeminiQueryInterpreter(API_KEY, MODEL, AREA_MAP, connection_factory=network)


def test_gemini_request_and_response_are_normalized() -> None:
    network = Network(reply({"area": "Centro", "date_phrase": "hoy"}))

    result = make(network).interpret_activity_question("hoy en Centro", today=TODAY)

    assert result == InterpretedActivityQuestion(TODAY, TODAY, "Centro")
    method, path, body, headers = network.request
    assert (method, path) == (
        "POST",
        "/v1beta/models/gemini%2Ftest%20model:generateContent",
    )
    assert headers == {"x-goog-api-key": API_KEY, "Content-Type": "application/json"}
    assert API_KEY not in path and API_KEY.encode() not in body
    config = network.body["generationConfig"]
    assert config["maxOutputTokens"] == 512
    assert config["responseMimeType"] == "application/json"
    assert config["responseSchema"]["additionalProperties"] is False


@pytest.mark.parametrize(
    ("outcome", "failure"),
    [
        ((400, b"private"), QueryInterpreterFailure.REJECTED_KEY),
        ((403, b"private"), QueryInterpreterFailure.REJECTED_KEY),
        ((429, b"private"), QueryInterpreterFailure.QUOTA),
        ((200, b"{}"), QueryInterpreterFailure.INVALID_SHAPE),
    ],
)
def test_gemini_uses_the_common_failure_catalog(outcome, failure) -> None:
    with pytest.raises(QueryInterpreterError) as raised:
        make(Network(outcome)).interpret_activity_question("hoy", today=TODAY)

    assert raised.value.failure is failure
    assert API_KEY not in str(raised.value) + repr(raised.value)


def test_gemini_default_model_is_pinned() -> None:
    assert DEFAULT_GEMINI_MODEL == "gemini-2.0-flash-001"
