import logging
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Protocol

from family_activities.application.advise_activity_question import (
    ActivityAdvisor,
    answer_free_question,
)
from family_activities.application.compose_chat_answer import (
    ChatAnswerKind,
    compose_activity_answer,
)
from family_activities.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySource,
    ActivitySourceError,
    find_cultural_activities,
)
from family_activities.application.find_family_search_profile import (
    FamilyProfileSummary,
)
from family_activities.application.send_weekly_recommendations import MessageSender
from family_activities.domain.activity_question import normalize_question_text
from family_activities.domain.question_age import mentions_age

__all__ = ["ChatAnswerKind"]

_LOGGER = logging.getLogger(__name__)


class ClarificationTopic(Enum):
    AREA = "AREA"
    DATE = "DATE"
    HOME_AREA = "HOME_AREA"


@dataclass(frozen=True, slots=True)
class InterpretedActivityQuestion:
    start_date: date
    end_date: date
    area: str | None = field(default=None, repr=False)
    point: tuple[float, float] | None = field(default=None, repr=False)
    age_years: int | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ClarificationRequest:
    topic: ClarificationTopic


class QueryInterpreter(Protocol):
    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None
    ) -> InterpretedActivityQuestion | ClarificationRequest: ...


class QueryInterpreterFailure(Enum):
    QUOTA = "quota"
    REJECTED_KEY = "rejected_key"
    TIMEOUT = "timeout"
    NETWORK = "network"
    HTTP_STATUS = "http_status"
    INVALID_SHAPE = "invalid_shape"
    QUESTION_TOO_LONG = "question_too_long"


class QueryInterpreterError(RuntimeError):
    def __init__(
        self,
        *,
        cause: BaseException | None = None,
        failure: QueryInterpreterFailure | None = None,
        status: int | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__("No se pudo interpretar la pregunta con el intérprete.")
        self.cause = cause
        self.failure = failure
        self.status = status
        self.retry_after = retry_after


_FALLBACK_TOPICS = frozenset({ClarificationTopic.AREA, ClarificationTopic.DATE})
# Señales de que la pregunta habla de un sitio aunque el local no lo reconozca.
_PLACE_CUES = frozenset(
    {"cerca", "alrededores", "voy", "vamos", "iremos", "estare", "estaremos"}
)


def _needs_ai(
    question: str, interpreted: InterpretedActivityQuestion | ClarificationRequest
) -> bool:
    """La IA ayuda si el local no entiende zona o fecha, o no sabe leer la edad."""
    if isinstance(interpreted, ClarificationRequest):
        return interpreted.topic in _FALLBACK_TOPICS
    tokens = normalize_question_text(question).split()
    # Sin zona reconocida pero con un sitio en la frase ("voy a Cibeles").
    if (
        interpreted.area is None
        and interpreted.point is None
        and not _PLACE_CUES.isdisjoint(tokens)
    ):
        return True
    return interpreted.age_years is None and mentions_age(tokens)


_KIND_BY_TOPIC = {
    ClarificationTopic.AREA: ChatAnswerKind.AREA_CLARIFICATION,
    ClarificationTopic.DATE: ChatAnswerKind.DATE_CLARIFICATION,
    ClarificationTopic.HOME_AREA: ChatAnswerKind.HOME_AREA_CLARIFICATION,
}


def answer_activity_question(
    question: str,
    *,
    chat_id: int,
    interpreter: QueryInterpreter,
    source: ActivitySource,
    sender: MessageSender,
    profile: FamilyProfileSummary,
    today: date,
    fallback_interpreter: QueryInterpreter | None = None,
    advisor: ActivityAdvisor | None = None,
) -> ChatAnswerKind:
    interpreted = interpreter.interpret_activity_question(
        question, today=today, home_area=profile.home_area
    )
    ai_interpreted = False
    ai_unavailable = False
    if fallback_interpreter is not None and _needs_ai(question, interpreted):
        try:
            by_ai = fallback_interpreter.interpret_activity_question(
                question, today=today, home_area=profile.home_area
            )
            # Si el local ya tenía respuesta, una aclaración de la IA no la pisa.
            if isinstance(interpreted, ClarificationRequest) or not isinstance(
                by_ai, ClarificationRequest
            ):
                interpreted = by_ai
                ai_interpreted = True
        except QueryInterpreterError as error:
            failure = error.failure.value if error.failure is not None else "unknown"
            _LOGGER.warning("event=query_interpreter_failed failure=%s", failure)
            # Con la clave rechazada ya sale el aviso propio de la clave.
            ai_unavailable = error.failure is not QueryInterpreterFailure.REJECTED_KEY
    if (
        advisor is not None
        and ai_interpreted
        and isinstance(interpreted, ClarificationRequest)
        and interpreted.topic in _FALLBACK_TOPICS
    ):
        # Ni el local ni la IA sacan zona y fecha: la IA lee la pregunta entera.
        try:
            return answer_free_question(
                question,
                chat_id=chat_id,
                advisor=advisor,
                source=source,
                sender=sender,
                profile=profile,
                today=today,
            )
        except QueryInterpreterError as error:
            failure = error.failure.value if error.failure is not None else "unknown"
            _LOGGER.warning("event=free_answer_failed failure=%s", failure)
            ai_interpreted = False
            ai_unavailable = error.failure is not QueryInterpreterFailure.REJECTED_KEY
    if isinstance(interpreted, ClarificationRequest):
        kind = _KIND_BY_TOPIC[interpreted.topic]
        sender.send_message(
            chat_id,
            compose_activity_answer(
                kind,
                (),
                today,
                today,
                ai_interpreted=ai_interpreted,
                ai_unavailable=ai_unavailable,
            ),
        )
        return kind

    start_date, end_date = interpreted.start_date, interpreted.end_date
    activities = ()
    partial_failure = False
    # Con un sitio concreto manda la distancia andando, no el distrito. Si la
    # pregunta nombra una zona, las etiquetas de cercanía a casa no aportan.
    names_place = interpreted.area is not None or interpreted.point is not None
    try:
        result = find_cultural_activities(
            source,
            ActivitySearchFilters(
                areas=(interpreted.area,)
                if interpreted.area is not None and interpreted.point is None
                else (),
                near=interpreted.point,
                start_date=start_date,
                end_date=end_date,
                # La edad escrita en la pregunta sustituye a la del perfil.
                age_years=interpreted.age_years,
                age_bands=()
                if interpreted.age_years is not None
                else profile.child_age_bands,
                home_area=None if names_place else profile.home_area,
                nearby_areas=() if names_place else profile.nearby_areas,
            ),
            reference_date=today,
        )
    except ActivitySourceError:
        kind = ChatAnswerKind.SOURCE_FAILURE
    else:
        partial_failure = result.failed_source_count > 0
        activities = result.activities
        if activities:
            kind = ChatAnswerKind.ACTIVITIES
        elif result.agenda_was_empty:
            kind = ChatAnswerKind.EMPTY_AGENDA
        else:
            kind = ChatAnswerKind.NO_MATCHES
    sender.send_message(
        chat_id,
        compose_activity_answer(
            kind,
            activities,
            start_date,
            end_date,
            partial_failure=partial_failure,
            ai_interpreted=ai_interpreted,
            walking=interpreted.point is not None,
            requested_age=interpreted.age_years,
            area=interpreted.area,
        ),
    )
    return kind
