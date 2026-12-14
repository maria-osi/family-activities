import pytest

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
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)
from family_culture_bot.infrastructure.llm.provider_query_interpreter_factory import (
    ProviderQueryInterpreterFactory,
)
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    OpenAIQueryInterpreter,
)

AREA_MAP = AreaMap({"Centro": ()})
MODELS = {
    "groq_model": "groq-test",
    "openai_model": "openai-test",
    "claude_model": "claude-test",
    "gemini_model": "gemini-test",
}


def factory(**models: str) -> ProviderQueryInterpreterFactory:
    return ProviderQueryInterpreterFactory(
        **(MODELS | models),
        area_map=AREA_MAP,
    )


@pytest.mark.parametrize(
    ("provider", "expected"),
    [
        (LlmProvider.GROQ, GroqQueryInterpreter),
        (LlmProvider.OPENAI, OpenAIQueryInterpreter),
        (LlmProvider.CLAUDE, ClaudeQueryInterpreter),
        (LlmProvider.GEMINI, GeminiQueryInterpreter),
    ],
)
def test_factory_dispatches_to_the_selected_provider(provider, expected) -> None:
    assert isinstance(
        factory().create_query_interpreter(provider, "fake-key"), expected
    )


def test_factory_uses_local_interpreter_without_provider_or_key() -> None:
    assert isinstance(factory().create_query_interpreter(None), LocalQueryInterpreter)


def test_factory_keeps_the_historical_single_groq_key_call() -> None:
    assert isinstance(
        factory().create_query_interpreter("legacy-key"), GroqQueryInterpreter
    )


@pytest.mark.parametrize(
    ("provider", "key"),
    [(LlmProvider.OPENAI, None), (None, "key")],
)
def test_factory_rejects_incomplete_provider_configuration(provider, key) -> None:
    with pytest.raises(ValueError):
        factory().create_query_interpreter(provider, key)


def test_factory_rejects_a_blank_model() -> None:
    with pytest.raises(ValueError):
        factory(openai_model=" ")
