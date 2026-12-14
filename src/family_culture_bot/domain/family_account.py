from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from .age_band import AgeBand
from .errors import ErrorLabel, ErrorReason, domain_error


class FamilyState(StrEnum):
    AWAITING_CONSENT = "awaiting_consent"
    AWAITING_AREA = "awaiting_area"
    AWAITING_AGES = "awaiting_ages"
    AWAITING_KEY = "awaiting_key"
    ACTIVE = "active"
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
    return replace(account, state=FamilyState.AWAITING_KEY, child_ages=child_ages)


def skip_llm_key(account: FamilyAccount) -> FamilyAccount:
    _require_state(account, FamilyState.AWAITING_KEY)
    return replace(account, state=FamilyState.ACTIVE, registration_completed=True)


def store_llm_key(account: FamilyAccount, *, groq_consent_given: bool) -> FamilyAccount:
    """Activa la cuenta con clave; solo con el consentimiento de Groq dado."""
    _require_state(account, FamilyState.AWAITING_KEY, FamilyState.AWAITING_NEW_KEY)
    if not groq_consent_given:
        raise domain_error(ErrorLabel.FAMILY_STATE, ErrorReason.INVALID)
    return replace(
        account,
        state=FamilyState.ACTIVE,
        has_llm_key=True,
        registration_completed=True,
    )


def request_new_llm_key(account: FamilyAccount) -> FamilyAccount:
    _require_state(account, FamilyState.ACTIVE)
    return replace(account, state=FamilyState.AWAITING_NEW_KEY)


def request_new_profile(account: FamilyAccount) -> FamilyAccount:
    """Vuelve a pedir zona y franja (`/perfil`) y conserva la clave."""
    _require_state(account, FamilyState.ACTIVE)
    return replace(
        account, state=FamilyState.AWAITING_AREA, home_area=None, child_ages=()
    )


def cancel_new_llm_key(account: FamilyAccount) -> FamilyAccount:
    """Abandona el cambio de clave (`/clave`) y conserva la que hubiera."""
    _require_state(account, FamilyState.AWAITING_NEW_KEY)
    return replace(account, state=FamilyState.ACTIVE)


def drop_llm_key(account: FamilyAccount) -> FamilyAccount:
    """Quita la clave desde el cambio de clave; la cuenta sigue activa sin clave."""
    _require_state(account, FamilyState.AWAITING_NEW_KEY)
    return replace(account, state=FamilyState.ACTIVE, has_llm_key=False)
