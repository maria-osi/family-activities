import json
from datetime import date
from http.client import HTTPException

import pytest
from provider_interpreter_support import Network

from family_culture_bot.application.answer_activity_question import (
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    DEFAULT_OPENAI_MODEL,
    OpenAIQueryInterpreter,
)

API_KEY = "sk-openai-fake-for-tests"
MODEL = "openai-test-model"
TODAY = date(2026, 12, 14)
AREA_MAP = AreaMap({"Centro": ("Sol",)})


def reply(content: object) -> tuple[int, bytes]:
    text = content if isinstance(content, str) else json.dumps(content)
    return 200, json.dumps({"choices": [{"message": {"content": text}}]}).encode()


def make(network: Network) -> OpenAIQueryInterpreter:
    return OpenAIQueryInterpreter(API_KEY, MODEL, AREA_MAP, connection_factory=network)


def test_openai_request_and_response_are_normalized() -> None:
    network = Network(reply({"area": "Sol", "date_phrase": "hoy"}))

    result = make(network).interpret_activity_question("hoy en Sol", today=TODAY)

    assert result == InterpretedActivityQuestion(TODAY, TODAY, "Centro")
    method, path, body, headers = network.request
    assert (method, path) == ("POST", "/v1/chat/completions")
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert API_KEY.encode() not in body
    assert network.body["model"] == MODEL
    assert network.body["max_completion_tokens"] == 512
    assert network.body["response_format"]["json_schema"]["strict"] is True
    assert network.connections[0].closed


@pytest.mark.parametrize(
    ("outcomes", "failure"),
    [
        (((401, b"private"),), QueryInterpreterFailure.REJECTED_KEY),
        (((429, b"private", {"retry-after": "7"}),), QueryInterpreterFailure.QUOTA),
        (((503, b"private"), (503, b"private")), QueryInterpreterFailure.HTTP_STATUS),
        ((TimeoutError(), TimeoutError()), QueryInterpreterFailure.TIMEOUT),
    ],
)
def test_openai_uses_the_common_failure_catalog(outcomes, failure) -> None:
    with pytest.raises(QueryInterpreterError) as raised:
        make(Network(*outcomes)).interpret_activity_question("hoy", today=TODAY)

    assert raised.value.failure is failure
    assert API_KEY not in str(raised.value) + repr(raised.value)


def test_openai_rejects_an_invalid_or_oversized_shape() -> None:
    oversized = b"x" * (64 * 1024 + 1)

    with pytest.raises(QueryInterpreterError) as raised:
        make(Network((200, oversized))).interpret_activity_question("hoy", today=TODAY)

    assert raised.value.failure is QueryInterpreterFailure.INVALID_SHAPE


@pytest.mark.parametrize(
    ("error_type", "failure"),
    [
        (TimeoutError, QueryInterpreterFailure.TIMEOUT),
        (OSError, QueryInterpreterFailure.NETWORK),
        (HTTPException, QueryInterpreterFailure.NETWORK),
    ],
)
def test_openai_preserves_the_transport_cause(error_type, failure) -> None:
    network = Network(error_type("first"), error_type("last"))

    with pytest.raises(QueryInterpreterError) as raised:
        make(network).interpret_activity_question("hoy", today=TODAY)

    assert raised.value.failure is failure
    assert isinstance(raised.value.cause, error_type)
    assert raised.value.__cause__ is not None


def test_openai_translates_connection_close_failures() -> None:
    network = Network(
        reply({"area": None, "date_phrase": "hoy"}),
        reply({"area": None, "date_phrase": "hoy"}),
        close_error=OSError("synthetic close failure"),
    )

    with pytest.raises(QueryInterpreterError) as raised:
        make(network).interpret_activity_question("hoy", today=TODAY)

    assert raised.value.failure is QueryInterpreterFailure.NETWORK
    assert isinstance(raised.value.cause, OSError)


def test_openai_default_model_is_versioned_by_the_project() -> None:
    assert DEFAULT_OPENAI_MODEL == "gpt-4o-mini"
