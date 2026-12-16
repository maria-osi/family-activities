from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from .age_band import AgeBand
from .errors import ErrorLabel, ErrorReason, domain_error
from .llm_provider import LlmProvider


class FamilyState(StrEnum):
    AWAITING_CONSENT = "awaiting_consent"
    AWAITING_AREA = "awaiting_area"
    AWAITING_AGES = "awaiting_ages"
    AWAITING_PROVIDER = "awaiting_provider"
    AWAITING_KEY = "awaiting_key"
    ACTIVE = "active"
    AWAITING_NEW_PROVIDER = "awaiting_new_provider"
    AWAITING_NEW_KEY = "awaiting_new_key"


@dataclass(frozen=True)
class FamilyAccount:
    chat_id: int
    state: FamilyState
    registered_on: date
    home_area: str | None = None
    child_ages: tuple[AgeBand, ...] = ()
    has_llm_key: bool = False
    registration_completed: bool = False
    llm_provider: LlmProvider | None = None
    pending_llm_provider: LlmProvider | None = None


def _require_state(account: FamilyAccount, *states: FamilyState) -> None:
    if account.state not in states:
        raise domain_error(ErrorLabel.FAMILY_STATE, ErrorReason.INVALID)


def open_family_account(chat_id: int, registered_on: date) -> FamilyAccount:
    return FamilyAccount(chat_id, FamilyState.AWAITING_CONSENT, registered_on)


def record_data_consent(account: FamilyAccount) -> FamilyAccount:
    _require_state(account, FamilyState.AWAITING_CONSENT)
    return replace(account, state=FamilyState.AWAITING_AREA)


def record_home_area(account: FamilyAccount, home_area: str) -> FamilyAccount:
    _require_state(account, FamilyState.AWAITING_AREA)
    if not isinstance(home_area, str) or not home_area.strip():
        raise domain_error(ErrorLabel.FILTERS_AREAS, ErrorReason.INVALID)
    return replace(
        account, state=FamilyState.AWAITING_AGES, home_area=home_area.strip()
    )


def record_child_ages(
    account: FamilyAccount, child_ages: tuple[AgeBand, ...]
) -> FamilyAccount:
    _require_state(account, FamilyState.AWAITING_AGES)
    if not child_ages:
        raise domain_error(ErrorLabel.FAMILY_CHILD_AGES, ErrorReason.INVALID)
    return replace(account, state=FamilyState.AWAITING_PROVIDER, child_ages=child_ages)


def choose_llm_provider(account: FamilyAccount, provider: LlmProvider) -> FamilyAccount:
    _require_state(
        account, FamilyState.AWAITING_PROVIDER, FamilyState.AWAITING_NEW_PROVIDER
    )
    next_state = (
        FamilyState.AWAITING_NEW_KEY
        if account.state is FamilyState.AWAITING_NEW_PROVIDER
        else FamilyState.AWAITING_KEY
    )
    return replace(account, state=next_state, pending_llm_provider=provider)


def skip_llm_key(account: FamilyAccount) -> FamilyAccount:
    _require_state(account, FamilyState.AWAITING_PROVIDER, FamilyState.AWAITING_KEY)
    return replace(
        account,
        state=FamilyState.ACTIVE,
        registration_completed=True,
        pending_llm_provider=None,
    )


def return_to_llm_provider_selection(account: FamilyAccount) -> FamilyAccount:
    """Descarta la selección pendiente y vuelve a elegir proveedor."""
    _require_state(account, FamilyState.AWAITING_KEY, FamilyState.AWAITING_NEW_KEY)
    state = (
        FamilyState.AWAITING_NEW_PROVIDER
        if account.state is FamilyState.AWAITING_NEW_KEY
        else FamilyState.AWAITING_PROVIDER
    )
    return replace(
        account,
        state=state,
        pending_llm_provider=None,
    )


def store_llm_key(
    account: FamilyAccount,
    *,
    groq_consent_given: bool | None = None,
    provider: LlmProvider | None = None,
    provider_consent_given: bool | None = None,
) -> FamilyAccount:
    """Activa la cuenta solo con proveedor y consentimiento asociados."""
    _require_state(account, FamilyState.AWAITING_KEY, FamilyState.AWAITING_NEW_KEY)
    selected_provider = provider or account.pending_llm_provider or account.llm_provider
    consent_given = (
        provider_consent_given
        if provider_consent_given is not None
        else groq_consent_given
    )
    if selected_provider is None and groq_consent_given:
        selected_provider = LlmProvider.GROQ
    if selected_provider is None or not consent_given:
        raise domain_error(ErrorLabel.FAMILY_STATE, ErrorReason.INVALID)
    return replace(
        account,
        state=FamilyState.ACTIVE,
        has_llm_key=True,
        registration_completed=True,
        llm_provider=selected_provider,
        pending_llm_provider=None,
    )


def request_new_llm_key(account: FamilyAccount) -> FamilyAccount:
    _require_state(account, FamilyState.ACTIVE)
    return replace(account, state=FamilyState.AWAITING_NEW_PROVIDER)


def request_new_profile(account: FamilyAccount) -> FamilyAccount:
    """Vuelve a pedir zona y franja (`/perfil`) y conserva la clave."""
    _require_state(account, FamilyState.ACTIVE)
    return replace(
        account, state=FamilyState.AWAITING_AREA, home_area=None, child_ages=()
    )


def cancel_new_llm_key(account: FamilyAccount) -> FamilyAccount:
    """Abandona el cambio de clave (`/clave`) y conserva la que hubiera."""
    _require_state(
        account, FamilyState.AWAITING_NEW_PROVIDER, FamilyState.AWAITING_NEW_KEY
    )
    return replace(account, state=FamilyState.ACTIVE, pending_llm_provider=None)


def drop_llm_key(account: FamilyAccount) -> FamilyAccount:
    """Quita la clave desde el cambio de clave; la cuenta sigue activa sin clave."""
    _require_state(
        account, FamilyState.AWAITING_NEW_PROVIDER, FamilyState.AWAITING_NEW_KEY
    )
    return replace(
        account,
        state=FamilyState.ACTIVE,
        has_llm_key=False,
        llm_provider=None,
        pending_llm_provider=None,
    )
