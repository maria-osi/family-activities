from family_culture_bot.application.answer_activity_question import QueryInterpreter
from family_culture_bot.application.llm_usage_recorder import LlmUsageRecorder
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
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    OpenAIQueryInterpreter,
)


class ProviderQueryInterpreterFactory:
    """Despacha al proveedor configurado o usa el intérprete local."""

    def __init__(
        self,
        *,
        groq_model: str,
        openai_model: str,
        claude_model: str,
        gemini_model: str,
        area_map: AreaMap,
        usage_recorder: LlmUsageRecorder | None = None,
    ) -> None:
        self._models = {
            LlmProvider.GROQ: groq_model,
            LlmProvider.OPENAI: openai_model,
            LlmProvider.CLAUDE: claude_model,
            LlmProvider.GEMINI: gemini_model,
        }
        if any(not model.strip() for model in self._models.values()):
            raise ValueError("Falta un modelo de proveedor de IA.")
        self._area_map = area_map
        self._usage_recorder = usage_recorder
        self._local = LocalQueryInterpreter(area_map)

    def create_query_interpreter(
        self,
        provider: LlmProvider | str | None,
        llm_key: str | None = None,
    ) -> QueryInterpreter:
        if isinstance(provider, str) and not isinstance(provider, LlmProvider):
            if llm_key is not None:
                raise ValueError("El proveedor de IA no es válido.")
            llm_key = provider
            provider = LlmProvider.GROQ
        if provider is None or llm_key is None:
            if provider is not None or llm_key is not None:
                raise ValueError("El proveedor y la clave deben configurarse juntos.")
            return self._local
        model = self._models[provider]
        interpreter = {
            LlmProvider.GROQ: GroqQueryInterpreter,
            LlmProvider.OPENAI: OpenAIQueryInterpreter,
            LlmProvider.CLAUDE: ClaudeQueryInterpreter,
            LlmProvider.GEMINI: GeminiQueryInterpreter,
        }[provider]
        return interpreter(
            llm_key, model, self._area_map, usage_recorder=self._usage_recorder
        )
