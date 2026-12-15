import json
from datetime import date
from http.client import HTTPException

import pytest
from provider_interpreter_support import Network

from family_culture_bot.application.answer_activity_question import (
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.application.llm_usage_recorder import (
    LlmUsage,
    LlmUsageRecorderGroup,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.infrastructure.anthropic.claude_query_interpreter import (
    ClaudeQueryInterpreter,
)
from family_culture_bot.infrastructure.gemini.gemini_query_interpreter import (
    GeminiQueryInterpreter,
)
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    GroqQueryInterpreter,
)
from family_culture_bot.infrastructure.interpreter.llm_usage_reporter import (
    read_token_counts,
)
from family_culture_bot.infrastructure.llm.provider_query_interpreter_factory import (
    ProviderQueryInterpreterFactory,
)
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    OpenAIQueryInterpreter,
)

TODAY = date(2026, 12, 14)
AREA_MAP = AreaMap({"Centro": ("Sol",)})
FIELDS = json.dumps({"area": "Sol", "date_phrase": "hoy"})
Failure = QueryInterpreterFailure


def _openai_like(tokens: dict | None) -> bytes:
    body: dict = {"choices": [{"message": {"content": FIELDS}}]}
    if tokens is not None:
        body["usage"] = {
            "prompt_tokens": tokens["in"],
            "completion_tokens": tokens["out"],
        }
    return json.dumps(body).encode()


def _claude(tokens: dict | None) -> bytes:
    body: dict = {"content": [{"type": "text", "text": FIELDS}]}
    if tokens is not None:
        body["usage"] = {"input_tokens": tokens["in"], "output_tokens": tokens["out"]}
    return json.dumps(body).encode()


def _gemini(tokens: dict | None) -> bytes:
    body: dict = {"candidates": [{"content": {"parts": [{"text": FIELDS}]}}]}
    if tokens is not None:
        body["usageMetadata"] = {
            "promptTokenCount": tokens["in"],
            "candidatesTokenCount": tokens["out"],
        }
    return json.dumps(body).encode()


PROVIDERS = [
    (GroqQueryInterpreter, LlmProvider.GROQ, _openai_like),
    (OpenAIQueryInterpreter, LlmProvider.OPENAI, _openai_like),
    (ClaudeQueryInterpreter, LlmProvider.CLAUDE, _claude),
    (GeminiQueryInterpreter, LlmProvider.GEMINI, _gemini),
]
EVERY_PROVIDER = pytest.mark.parametrize(
    ("cls", "provider", "build"), PROVIDERS, ids=[p.value for _, p, _ in PROVIDERS]
)


class Spy:
    def __init__(self) -> None:
        self.seen: list[LlmUsage] = []

    def record_llm_usage(self, usage: LlmUsage) -> None:
        self.seen.append(usage)


def run(cls, network: Network, spy: Spy, question: str = "hoy en Sol") -> None:
    interpreter = cls(
        "key-ficticia",
        "modelo",
        AREA_MAP,
        connection_factory=network,
        usage_recorder=spy,
    )
    interpreter.interpret_activity_question(question, today=TODAY)


def run_failing(cls, network: Network, spy: Spy) -> QueryInterpreterError:
    with pytest.raises(QueryInterpreterError) as raised:
        run(cls, network, spy)
    return raised.value


@EVERY_PROVIDER
def test_successful_attempt_reports_tokens_without_failure(
    cls, provider, build
) -> None:
    spy = Spy()

    run(cls, Network((200, build({"in": 120, "out": 30}))), spy)

    assert [(u.provider, u.input_tokens, u.output_tokens) for u in spy.seen] == [
        (provider, 120, 30)
    ]
    assert spy.seen[0].failure is None and spy.seen[0].succeeded


@EVERY_PROVIDER
def test_rejected_key_attempt_records_rejected_key_failure(
    cls, provider, build
) -> None:
    spy = Spy()

    error = run_failing(cls, Network((401, b"privado")), spy)

    assert error.failure is Failure.REJECTED_KEY
    assert [(u.failure, u.succeeded) for u in spy.seen] == [
        (Failure.REJECTED_KEY, False)
    ]
    assert spy.seen[0].input_tokens is None


@EVERY_PROVIDER
@pytest.mark.parametrize(
    ("outcome", "failure"),
    [
        (TimeoutError(), Failure.TIMEOUT),
        (OSError(), Failure.NETWORK),
        (HTTPException(), Failure.NETWORK),
    ],
)
def test_attempt_without_response_records_timeout_or_network_failure(
    cls, provider, build, outcome, failure
) -> None:
    spy = Spy()

    run_failing(cls, Network(outcome, outcome), spy)

    # Cada reintento cuenta como un intento, sin tokens.
    assert [(u.failure, u.input_tokens, u.output_tokens) for u in spy.seen] == [
        (failure, None, None)
    ] * 2


@EVERY_PROVIDER
def test_each_retry_is_one_attempt_with_its_own_failure(cls, provider, build) -> None:
    spy = Spy()

    run_failing(cls, Network((503, b"x"), (503, b"x")), spy)

    assert [u.failure for u in spy.seen] == [Failure.HTTP_STATUS] * 2


@EVERY_PROVIDER
def test_quota_attempt_records_quota_failure(cls, provider, build) -> None:
    spy = Spy()

    run_failing(cls, Network((429, b"x", {"retry-after": "1"})), spy)

    assert [u.failure for u in spy.seen] == [Failure.QUOTA]


@EVERY_PROVIDER
def test_retry_then_success_records_failure_then_ok(cls, provider, build) -> None:
    spy = Spy()

    run(cls, Network(TimeoutError(), (200, build({"in": 1, "out": 2}))), spy)

    assert [u.failure for u in spy.seen] == [Failure.TIMEOUT, None]


@EVERY_PROVIDER
def test_unexpected_content_or_oversized_body_is_invalid_shape(
    cls, provider, build
) -> None:
    for body in (b"{}", b"x" * (64 * 1024 + 1)):
        spy = Spy()

        run_failing(cls, Network((200, body)), spy)

        assert [u.failure for u in spy.seen] == [Failure.INVALID_SHAPE]


@EVERY_PROVIDER
def test_response_without_token_counts_reports_none(cls, provider, build) -> None:
    spy = Spy()

    run(cls, Network((200, build(None))), spy)

    assert (spy.seen[0].input_tokens, spy.seen[0].output_tokens) == (None, None)
    assert spy.seen[0].failure is None


@EVERY_PROVIDER
def test_too_long_question_does_not_call_provider_or_record(
    cls, provider, build
) -> None:
    spy = Spy()
    network = Network()

    with pytest.raises(QueryInterpreterError) as raised:
        run(cls, network, spy, question="x" * 301)

    assert raised.value.failure is Failure.QUESTION_TOO_LONG
    assert network.connections == [] and spy.seen == []


def test_local_interpreter_records_nothing() -> None:
    spy = Spy()
    factory = ProviderQueryInterpreterFactory(
        groq_model="g",
        openai_model="o",
        claude_model="c",
        gemini_model="m",
        area_map=AREA_MAP,
        usage_recorder=spy,
    )

    factory.create_query_interpreter(None).interpret_activity_question(
        "hoy en Sol", today=TODAY
    )

    assert spy.seen == []


@pytest.mark.parametrize(
    "usage",
    [
        {"p": -1, "c": 2},
        {"p": "5", "c": 2},
        {"p": 1.5, "c": 2},
        {"p": True, "c": 2},
        {"p": None, "c": 2},
    ],
)
def test_token_count_that_is_not_a_non_negative_int_is_absent(usage) -> None:
    raw = json.dumps(
        {"usage": {"prompt_tokens": usage["p"], "completion_tokens": usage["c"]}}
    ).encode()

    assert read_token_counts(raw, "usage", "prompt_tokens", "completion_tokens") == (
        None,
        2,
    )


def test_recorder_group_delivers_to_each_recorder_in_order() -> None:
    first, second = Spy(), Spy()
    usage = LlmUsage(LlmProvider.OPENAI, "m", 1, 2, 3, True)

    LlmUsageRecorderGroup((first, second)).record_llm_usage(usage)

    assert first.seen == [usage] and second.seen == [usage]
