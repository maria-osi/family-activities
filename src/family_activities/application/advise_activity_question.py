import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol, runtime_checkable

from family_activities.application.compose_chat_answer import (
    ChatAnswerKind,
    compose_activity_answer,
    compose_free_answer,
)
from family_activities.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySource,
    ActivitySourceError,
    CulturalActivitySummary,
    find_cultural_activities,
)
from family_activities.application.find_family_search_profile import (
    FamilyProfileSummary,
)
from family_activities.application.send_weekly_recommendations import MessageSender
from family_activities.domain.activity_question import normalize_question_text
from family_activities.domain.question_age import find_question_age

_LOGGER = logging.getLogger(__name__)

# Sin fecha en la pregunta se mira un par de semanas hacia delante.
ADVICE_WINDOW_DAYS = 14
# Tope de fichas que ve la IA: acota el gasto de tokens de cada pregunta.
MAX_CANDIDATES = 40
# Tope de fichas que se enseñan debajo de la respuesta.
MAX_RECOMMENDED = 5


@dataclass(frozen=True, slots=True)
class AdvisorCandidate:
    id: str
    activity: CulturalActivitySummary


@dataclass(frozen=True, slots=True)
class ActivityAdvice:
    text: str
    activity_ids: tuple[str, ...]


@runtime_checkable
class ActivityAdvisor(Protocol):
    def advise_activity_question(
        self,
        question: str,
        *,
        today: date,
        candidates: tuple[AdvisorCandidate, ...],
    ) -> ActivityAdvice:
        """Responde en texto libre usando solo las fichas recibidas.

        Lanza `QueryInterpreterError` si el proveedor falla.
        """
        ...


def _spread_by_day(
    activities: tuple[CulturalActivitySummary, ...], limit: int
) -> tuple[CulturalActivitySummary, ...]:
    """Reparte el cupo entre los días, para que no lo copen los primeros."""
    by_day: dict[date, list[CulturalActivitySummary]] = {}
    for activity in activities:
        by_day.setdefault(activity.day, []).append(activity)
    spread: list[CulturalActivitySummary] = []
    depth = 0
    while len(spread) < limit and any(len(day) > depth for day in by_day.values()):
        for day in by_day.values():
            if depth < len(day) and len(spread) < limit:
                spread.append(day[depth])
        depth += 1
    return tuple(sorted(spread, key=lambda activity: activity.day))


def answer_free_question(
    question: str,
    *,
    chat_id: int,
    advisor: ActivityAdvisor,
    source: ActivitySource,
    sender: MessageSender,
    profile: FamilyProfileSummary,
    today: date,
) -> ChatAnswerKind:
    """Contesta una pregunta abierta con fichas reales de la agenda.

    El perfil solo filtra aquí las fichas: la IA recibe la pregunta y datos
    públicos de la agenda. Lanza `QueryInterpreterError` si la IA falla.
    """
    end_date = today + timedelta(days=ADVICE_WINDOW_DAYS)
    # La edad escrita en la pregunta sustituye a la del perfil.
    age_years = find_question_age(normalize_question_text(question).split())
    try:
        result = find_cultural_activities(
            source,
            ActivitySearchFilters(
                start_date=today,
                end_date=end_date,
                age_years=age_years,
                age_bands=() if age_years is not None else profile.child_age_bands,
            ),
            reference_date=today,
        )
    except ActivitySourceError:
        kind = ChatAnswerKind.SOURCE_FAILURE
        sender.send_message(chat_id, compose_activity_answer(kind, (), today, end_date))
        return kind
    if not result.activities:
        kind = (
            ChatAnswerKind.EMPTY_AGENDA
            if result.agenda_was_empty
            else ChatAnswerKind.NO_MATCHES
        )
        sender.send_message(chat_id, compose_activity_answer(kind, (), today, end_date))
        return kind
    shown = _spread_by_day(result.activities, MAX_CANDIDATES)
    candidates = tuple(
        AdvisorCandidate(f"A{position}", activity)
        for position, activity in enumerate(shown, 1)
    )
    advice = advisor.advise_activity_question(
        question, today=today, candidates=candidates
    )
    by_id = {candidate.id: candidate.activity for candidate in candidates}
    chosen: list[CulturalActivitySummary] = []
    for activity_id in advice.activity_ids:
        activity = by_id.get(activity_id)
        if activity is None:
            _LOGGER.warning("event=advisor_unknown_activity")
        elif activity not in chosen:
            chosen.append(activity)
    # Las de edad sin confirmar van juntas y al final, como en cualquier respuesta.
    recommended = sorted(
        chosen[:MAX_RECOMMENDED], key=lambda activity: activity.age_unconfirmed
    )
    answer = compose_free_answer(
        advice.text, tuple(recommended), requested_age=age_years
    )
    sender.send_message(chat_id, answer)
    return ChatAnswerKind.FREE_ANSWER
