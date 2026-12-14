from typing import Protocol

from family_culture_bot.application.answer_activity_question import QueryInterpreter
from family_culture_bot.domain.llm_provider import LlmProvider


class QueryInterpreterFactory(Protocol):
    def create_query_interpreter(
        self,
        provider: LlmProvider | str | None,
        llm_key: str | None = None,
    ) -> QueryInterpreter:
        """Sin proveedor y clave devuelve el intérprete local.

        El valor ``str`` conserva temporalmente la llamada histórica con una
        única clave de Groq mientras el flujo de chat migra al nuevo contrato.
        """
        ...
