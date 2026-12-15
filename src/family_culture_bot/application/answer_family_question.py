import logging
from datetime import date

from family_culture_bot.application.advise_activity_question import (
    ActivityAdvice,
    ActivityAdvisor,
    AdvisorCandidate,
)
from family_culture_bot.application.answer_activity_question import (
    ChatAnswerKind,
    ClarificationRequest,
    InterpretedActivityQuestion,
    QueryInterpreter,
    QueryInterpreterError,
    QueryInterpreterFailure,
    answer_activity_question,
)
from family_culture_bot.application.compose_registration_messages import (
    compose_key_problem_notice,
    compose_processing_is_restricted,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.find_cultural_activities import ActivitySource
from family_culture_bot.application.find_family_search_profile import (
    find_family_search_profile,
)
from family_culture_bot.application.llm_key_cipher import (
    LlmKeyCipher,
    LlmKeyUnreadableError,
)
from family_culture_bot.application.profile_defaults import ProfileDefaults
from family_culture_bot.application.query_interpreter_factory import (
    QueryInterpreterFactory,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender

_LOGGER = logging.getLogger(__name__)


class _KeyWatchingInterpreter:
    """Anota si el proveedor rechazó la clave, sin cambiar su resultado."""

    def __init__(self, inner: QueryInterpreter) -> None:
        self._inner = inner
        self.key_rejected = False

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None
    ) -> InterpretedActivityQuestion | ClarificationRequest:
        try:
            return self._inner.interpret_activity_question(
                question, today=today, home_area=home_area
            )
        except QueryInterpreterError as error:
            if error.failure is QueryInterpreterFailure.REJECTED_KEY:
                self.key_rejected = True
            raise

    def advise_activity_question(
        self,
        question: str,
        *,
        today: date,
        candidates: tuple[AdvisorCandidate, ...],
    ) -> ActivityAdvice:
        if not isinstance(self._inner, ActivityAdvisor):
            raise QueryInterpreterError(failure=QueryInterpreterFailure.INVALID_SHAPE)
        try:
            return self._inner.advise_activity_question(
                question, today=today, candidates=candidates
            )
        except QueryInterpreterError as error:
            if error.failure is QueryInterpreterFailure.REJECTED_KEY:
                self.key_rejected = True
            raise


def answer_family_question(
    chat_id: int,
    question: str,
    *,
    accounts: FamilyAccounts,
    cipher: LlmKeyCipher,
    interpreter_factory: QueryInterpreterFactory,
    source: ActivitySource,
    sender: MessageSender,
    profile_defaults: ProfileDefaults,
    today: date,
) -> ChatAnswerKind | None:
    """Responde con el perfil y usa IA solo con proveedor y clave coherentes."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return None
    if accounts.find_processing_restricted(chat_id):
        sender.send_message(chat_id, compose_processing_is_restricted())
        return None
    fallback: _KeyWatchingInterpreter | None = None
    sealed_key = accounts.find_sealed_llm_key(chat_id)
    provider_configured = account.llm_provider is not None
    key_configured = sealed_key is not None
    key_problem = provider_configured != key_configured
    if provider_configured and sealed_key is not None:
        try:
            llm_key = cipher.open_llm_key(chat_id, sealed_key)
        except LlmKeyUnreadableError:
            key_problem = True
            _LOGGER.warning("event=llm_key_unreadable")
        else:
            fallback = _KeyWatchingInterpreter(
                interpreter_factory.create_query_interpreter(
                    account.llm_provider, llm_key
                )
            )
            del llm_key
    kind = answer_activity_question(
        question,
        chat_id=chat_id,
        interpreter=interpreter_factory.create_query_interpreter(None),
        fallback_interpreter=fallback,
        advisor=fallback,
        source=source,
        sender=sender,
        profile=find_family_search_profile(account, profile_defaults),
        today=today,
    )
    if key_problem or (fallback is not None and fallback.key_rejected):
        sender.send_message(chat_id, compose_key_problem_notice(account.llm_provider))
    return kind
