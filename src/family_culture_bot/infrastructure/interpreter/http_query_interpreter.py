import json
from collections.abc import Callable
from datetime import date
from http import HTTPStatus
from http.client import HTTPException
from math import isfinite
from typing import Any, Protocol

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.interpret_activity_question import (
    interpret_activity_question_phrases,
)
from family_culture_bot.infrastructure.interpreter.llm_usage_reporter import (
    LlmUsageReporter,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    map_activity_question_result,
)

TIMEOUT_SECONDS = 10
MAX_RESPONSE_BYTES = 64 * 1024
MAX_ATTEMPTS = 2
# Tope de tokens de salida: el JSON de respuesta ocupa unos 30 tokens. Acotarlo
# limita el gasto si una pregunta intenta provocar una respuesta larga. Se deja
# en 512 porque, con un modelo que razona (OpenAI serie o, Gemini 2.5), esos
# tokens cuentan en el tope y con menos el JSON podría cortarse.
MAX_OUTPUT_TOKENS = 512
MAX_QUESTION_CHARS = 300
MAX_FIELD_CHARS = 100

_PLACE_RULES = (
    "area: el lugar de la pregunta. Si es un barrio o distrito, escríbelo tal como "
    "lo escribe la pregunta, sin «en», «por», «cerca de» ni «zona de». Si es una "
    "calle, plaza, parque, monumento, museo, estación u otro sitio concreto de "
    "Madrid, escribe el distrito donde está, elegido solo de esta lista: {districts}. "
    "Si no sabes en cuál está, escribe el nombre tal como lo escribe la pregunta. "
    "Si la pregunta se refiere a la zona de quien pregunta, escribe «mi zona»; si "
    "no nombra ningún lugar, null. Palabras como «familia», «casa», «bici», "
    "«metro», «coche», «autobús», «tren», «grupo», «inglés», «español», «directo» "
    "o «aquí» no son una zona: en ese caso area es null. "
)
_POINT_RULES = (
    "latitude y longitude: solo si la pregunta nombra un sitio concreto de Madrid "
    "(calle, plaza, parque, monumento, museo, estación), sus coordenadas "
    "aproximadas en grados decimales. Para un barrio o distrito, para «mi zona» "
    "o si no estás seguro de dónde está, null en ambas. "
)
_AGE_RULES = (
    "age: la edad en años del niño si la pregunta la dice (número entero de 0 a "
    "17), o null. No la deduzcas si no la dice. "
)
_DATE_RULES = (
    "date_phrase: reescribe la fecha siempre en español con una de estas formas: «hoy», «mañana», "
    "«pasado mañana», «esta tarde», «mañana por la tarde», «este sábado» (o "
    "cualquier día de la semana; «el domingo» a secas es «este domingo»), «próximo sábado» o «el sábado que viene» (o "
    "cualquier día de la semana), «en N días» o «dentro de N días» (N de 1 a "
    "60), «en una semana» o «en N semanas» (N de 1 a 8), «los próximos N días» "
    "(N de 1 a 60), «este fin de semana», «el fin de semana que viene», «esta "
    "semana», «semana que viene», «este mes», «el mes que viene», un mes como "
    "«en enero» o «en enero de 2027», una fecha «d/m», «d/m/aaaa» o «15 de "
    "diciembre», o un rango como «del 20 al 22 de diciembre» o «del 28 de "
    "diciembre al 3 de enero». Si la pregunta no contiene una fecha o no encaja "
    "en estas formas, null. No inventes datos que la pregunta no diga."
)


def build_instructions(district_names: tuple[str, ...]) -> str:
    """Compone las instrucciones con los distritos del mapa de zonas."""
    return (
        "Extrae de una pregunta sobre actividades infantiles, que puede estar "
        "escrita en cualquier idioma, la zona y la fecha que menciona. Devuelve "
        "solo JSON con las claves area, latitude, longitude, age y date_phrase. "
        + _PLACE_RULES.format(districts=", ".join(district_names))
        + _POINT_RULES
        + _AGE_RULES
        + _DATE_RULES
    )


JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "area": {"type": ["string", "null"]},
        "latitude": {"type": ["number", "null"]},
        "longitude": {"type": ["number", "null"]},
        "age": {"type": ["integer", "null"]},
        "date_phrase": {"type": ["string", "null"]},
    },
    "required": ["area", "latitude", "longitude", "age", "date_phrase"],
    "additionalProperties": False,
}


class Response(Protocol):
    status: int

    def read(self, amt: int | None = None) -> bytes: ...

    def getheader(self, name: str, default: str | None = None) -> str | None: ...


class Connection(Protocol):
    def request(
        self, method: str, url: str, body: bytes, headers: dict[str, str]
    ) -> None: ...

    def getresponse(self) -> Response: ...

    def close(self) -> None: ...


class RetryableError(Exception):
    def __init__(self, failure: QueryInterpreterFailure, status: int | None = None):
        super().__init__()
        self.failure = failure
        self.status = status


class FatalError(Exception):
    def __init__(
        self,
        failure: QueryInterpreterFailure,
        *,
        status: int | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__()
        self.failure = failure
        self.status = status
        self.retry_after = retry_after


class HttpQueryInterpreter:
    def __init__(
        self,
        api_key: str,
        model: str,
        area_map: AreaMap,
        *,
        connection_factory: Callable[[], Connection],
        usage_reporter: LlmUsageReporter,
        path: str,
        build_payload: Callable[[str, str, str], dict[str, object]],
        parse_content: Callable[[bytes], object],
        headers: Callable[[str], dict[str, str]],
        rejected_statuses: frozenset[int] = frozenset(
            {HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN}
        ),
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Falta la clave del proveedor de IA.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Falta el modelo del proveedor de IA.")
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._area_map = area_map
        self._connection_factory = connection_factory
        self._usage_reporter = usage_reporter
        self._path = path
        self._build_payload = build_payload
        self._instructions = build_instructions(area_map.find_district_names())
        self._parse_content = parse_content
        self._headers = headers
        self._rejected_statuses = rejected_statuses

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None = None
    ) -> InterpretedActivityQuestion | ClarificationRequest:
        text = question.strip()
        if len(text) > MAX_QUESTION_CHARS:
            raise QueryInterpreterError(
                failure=QueryInterpreterFailure.QUESTION_TOO_LONG
            )
        body = json.dumps(
            self._build_payload(self._model, self._instructions, text)
        ).encode("utf-8")
        fields = self._request_fields(body)
        result = interpret_activity_question_phrases(
            text,
            area_phrase=fields["area"],
            date_phrase=fields["date_phrase"],
            latitude=fields["latitude"],
            longitude=fields["longitude"],
            age_years=fields["age"],
            today=today,
            area_map=self._area_map,
            home_area=home_area,
        )
        return map_activity_question_result(result)

    def _request_fields(self, body: bytes) -> dict[str, Any]:
        retryable: RetryableError | None = None
        for _ in range(MAX_ATTEMPTS):
            try:
                return self._post(body)
            except RetryableError as error:
                retryable = error
            except FatalError as error:
                raise QueryInterpreterError(
                    cause=error.__cause__,
                    failure=error.failure,
                    status=error.status,
                    retry_after=error.retry_after,
                ) from error
        assert retryable is not None
        raise QueryInterpreterError(
            cause=retryable.__cause__,
            failure=retryable.failure,
            status=retryable.status,
        ) from retryable

    def _post(self, body: bytes) -> dict[str, Any]:
        started = self._usage_reporter.start()
        received: list[bytes] = []
        try:
            fields = self._exchange(body, received)
        except (RetryableError, FatalError) as error:
            self._report(started, received, error.failure)
            raise
        self._report(started, received, None)
        return fields

    def _report(
        self,
        started: float,
        received: list[bytes],
        failure: QueryInterpreterFailure | None,
    ) -> None:
        self._usage_reporter.report(
            self._model, started, received[0] if received else None, failure
        )

    def _exchange(self, body: bytes, received: list[bytes]) -> dict[str, Any]:
        connection = None
        try:
            connection = self._connection_factory()
            connection.request("POST", self._path, body, self._headers(self._api_key))
            response = connection.getresponse()
            status = response.status
            retry_after = (
                parse_retry_after(response.getheader("retry-after"))
                if status == HTTPStatus.TOO_MANY_REQUESTS
                else None
            )
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        except TimeoutError as error:
            raise RetryableError(QueryInterpreterFailure.TIMEOUT) from error
        except (OSError, HTTPException) as error:
            raise RetryableError(QueryInterpreterFailure.NETWORK) from error
        finally:
            if connection is not None:
                try:
                    connection.close()
                except (OSError, HTTPException) as error:
                    raise RetryableError(QueryInterpreterFailure.NETWORK) from error
        received.append(raw)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise FatalError(QueryInterpreterFailure.INVALID_SHAPE)
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            raise FatalError(QueryInterpreterFailure.QUOTA, retry_after=retry_after)
        if status in self._rejected_statuses:
            raise FatalError(QueryInterpreterFailure.REJECTED_KEY)
        if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise RetryableError(QueryInterpreterFailure.HTTP_STATUS, status)
        if status != HTTPStatus.OK:
            raise FatalError(QueryInterpreterFailure.HTTP_STATUS, status=status)
        try:
            return normalize_fields(self._parse_content(raw))
        except (
            TypeError,
            ValueError,
            KeyError,
            IndexError,
            UnicodeDecodeError,
        ) as error:
            raise FatalError(QueryInterpreterFailure.INVALID_SHAPE) from error


def parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None
    text = value.strip()
    if not text.isascii() or not text.isdigit():
        return None
    return int(text)


_TEXT_FIELDS = ("area", "date_phrase")
_NUMBER_FIELDS = ("latitude", "longitude")
_AGE_FIELD = "age"


def normalize_fields(content: object) -> dict[str, Any]:
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            raise ValueError("Respuesta con forma inválida.") from None
    if (
        not isinstance(content, dict)
        or not set(_TEXT_FIELDS) <= set(content)
        or not set(content) <= {*_TEXT_FIELDS, *_NUMBER_FIELDS, _AGE_FIELD}
    ):
        raise ValueError("Respuesta con forma inválida.")
    for name in _TEXT_FIELDS:
        value = content[name]
        if value is not None and (
            not isinstance(value, str) or len(value) > MAX_FIELD_CHARS
        ):
            raise ValueError("Respuesta con forma inválida.")
    for name in _NUMBER_FIELDS:
        value = content.get(name)
        if value is not None and (
            type(value) not in (int, float) or not isfinite(value)
        ):
            raise ValueError("Respuesta con forma inválida.")
    age = content.get(_AGE_FIELD)
    if age is not None and type(age) is not int:
        raise ValueError("Respuesta con forma inválida.")
    fields = {name: content.get(name) for name in (*_TEXT_FIELDS, *_NUMBER_FIELDS)}
    return {**fields, _AGE_FIELD: age}
