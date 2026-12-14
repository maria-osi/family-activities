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
from family_culture_bot.infrastructure.anthropic.claude_query_interpreter import (
    DEFAULT_CLAUDE_MODEL,
    ClaudeQueryInterpreter,
)

API_KEY = "sk-ant-fake-for-tests"
MODEL = "claude-test-model"
TODAY = date(2026, 12, 14)
AREA_MAP = AreaMap({"Retiro": ()})


def reply(content: object) -> tuple[int, bytes]:
    text = content if isinstance(content, str) else json.dumps(content)
    return 200, json.dumps({"content": [{"type": "text", "text": text}]}).encode()


def make(network: Network) -> ClaudeQueryInterpreter:
    return ClaudeQueryInterpreter(API_KEY, MODEL, AREA_MAP, connection_factory=network)


def test_claude_request_and_response_are_normalized() -> None:
    network = Network(reply({"area": "Retiro", "date_phrase": "hoy"}))

    result = make(network).interpret_activity_question("hoy en Retiro", today=TODAY)

    assert result == InterpretedActivityQuestion(TODAY, TODAY, "Retiro")
    method, path, body, headers = network.request
    assert (method, path) == ("POST", "/v1/messages")
    assert headers == {
        "x-api-key": API_KEY,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    assert API_KEY.encode() not in body
    assert network.body["model"] == MODEL
    assert network.body["max_tokens"] == 200


@pytest.mark.parametrize(
    ("outcome", "failure"),
    [
        ((401, b"private"), QueryInterpreterFailure.REJECTED_KEY),
        ((429, b"private"), QueryInterpreterFailure.QUOTA),
        ((200, b"not-json"), QueryInterpreterFailure.INVALID_SHAPE),
    ],
)
def test_claude_uses_the_common_failure_catalog(outcome, failure) -> None:
    with pytest.raises(QueryInterpreterError) as raised:
        make(Network(outcome)).interpret_activity_question("hoy", today=TODAY)

    assert raised.value.failure is failure
    assert API_KEY not in str(raised.value) + repr(raised.value)


def test_claude_default_model_is_pinned() -> None:
    assert DEFAULT_CLAUDE_MODEL == "claude-3-5-haiku-20241022"
