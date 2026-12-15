import json
from datetime import UTC, datetime

import pytest
from provider_interpreter_support import Network

from family_culture_bot import __main__ as root
from family_culture_bot.application.llm_usage_recorder import LlmUsage
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.infrastructure.langfuse.langfuse_usage_recorder import (
    LangfuseUsageRecorder,
)
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    OpenAIQueryInterpreter,
)

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
USAGE = LlmUsage(LlmProvider.OPENAI, "gpt-test", 12, 5, 250, True)


def make(network: Network) -> LangfuseUsageRecorder:
    return LangfuseUsageRecorder(
        "pk-fake",
        "sk-fake",
        "https://langfuse.example",
        connection_factory=network,
        submit=lambda work: work(),
        now=lambda: NOW,
    )


def test_recorder_sends_only_metadata_with_basic_auth() -> None:
    network = Network((207, b"{}"))

    make(network).record_llm_usage(USAGE)

    method, path, _, headers = network.request
    assert (method, path) == ("POST", "/api/public/ingestion")
    assert headers["Authorization"].startswith("Basic ")
    assert "sk-fake" not in json.dumps(network.body)
    generation = network.body["batch"][1]["body"]
    assert generation["model"] == "gpt-test"
    assert generation["usageDetails"] == {"input": 12, "output": 5}
    assert generation["metadata"] == {"provider": "openai"}
    assert generation["level"] == "DEFAULT"


def test_recorder_never_raises_when_langfuse_fails(caplog) -> None:
    make(Network(OSError())).record_llm_usage(USAGE)
    make(Network((500, b""))).record_llm_usage(USAGE)

    assert "Langfuse" in caplog.text


@pytest.mark.parametrize("host", ["http://langfuse.example", "langfuse.example", ""])
def test_recorder_requires_an_https_host(host) -> None:
    with pytest.raises(ValueError):
        LangfuseUsageRecorder("pk", "sk", host)


def test_interpreter_reports_token_usage_to_the_recorder() -> None:
    seen: list[LlmUsage] = []

    class Spy:
        def record_llm_usage(self, usage: LlmUsage) -> None:
            seen.append(usage)

    body = json.dumps(
        {
            "choices": [{"message": {"content": '{"area":null,"date_phrase":"hoy"}'}}],
            "usage": {"prompt_tokens": 30, "completion_tokens": 7},
        }
    ).encode()
    interpreter = OpenAIQueryInterpreter(
        "key",
        "gpt-test",
        AreaMap({"Centro": ()}),
        connection_factory=Network((200, body)),
        usage_recorder=Spy(),
    )

    interpreter.interpret_activity_question("hoy", today=NOW.date())

    assert [(u.provider, u.model, u.input_tokens, u.output_tokens) for u in seen] == [
        (LlmProvider.OPENAI, "gpt-test", 30, 7)
    ]
    assert seen[0].succeeded


def test_partial_langfuse_configuration_fails_closed(tmp_path) -> None:
    environ = {
        "TELEGRAM_BOT_TOKEN": "t",
        "LLM_KEY_MASTER_KEY": "k",
        "CONTROLLER_CONTACT": "c",
        "DATABASE_PATH": str(tmp_path / "db"),
        "LANGFUSE_PUBLIC_KEY": "pk",
    }
    with pytest.raises(ValueError, match="LANGFUSE_SECRET_KEY"):
        root._build_usage_recorder(environ)
    assert root._build_usage_recorder({}) is None
