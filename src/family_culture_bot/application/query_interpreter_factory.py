from typing import Protocol

from family_culture_bot.application.answer_activity_question import QueryInterpreter


class QueryInterpreterFactory(Protocol):
    def create_query_interpreter(self, llm_key: str | None) -> QueryInterpreter:
        """Sin clave devuelve el intérprete local."""
        ...
