from family_culture_bot.application.answer_activity_question import QueryInterpreter
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    GroqQueryInterpreter,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)


class GroqQueryInterpreterFactory:
    """Crea el intérprete de Groq con la clave de una familia, o el local sin ella."""

    def __init__(self, model: str, area_map: AreaMap) -> None:
        self._model = model
        self._area_map = area_map
        self._local = LocalQueryInterpreter(area_map)

    def create_query_interpreter(self, llm_key: str | None) -> QueryInterpreter:
        if llm_key is None:
            return self._local
        return GroqQueryInterpreter(llm_key, self._model, self._area_map)
