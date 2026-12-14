from enum import Enum

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.domain.family_account import FamilyState


class ChatStep(Enum):
    NEW = "NEW"
    AWAITING_CONSENT = "AWAITING_CONSENT"
    AWAITING_AREA = "AWAITING_AREA"
    AWAITING_AGES = "AWAITING_AGES"
    AWAITING_PROVIDER = "AWAITING_PROVIDER"
    AWAITING_KEY = "AWAITING_KEY"
    AWAITING_NEW_PROVIDER = "AWAITING_NEW_PROVIDER"
    AWAITING_NEW_KEY = "AWAITING_NEW_KEY"
    ACTIVE = "ACTIVE"


_STEP_BY_STATE = {
    FamilyState.AWAITING_CONSENT: ChatStep.AWAITING_CONSENT,
    FamilyState.AWAITING_AREA: ChatStep.AWAITING_AREA,
    FamilyState.AWAITING_AGES: ChatStep.AWAITING_AGES,
    FamilyState.AWAITING_PROVIDER: ChatStep.AWAITING_PROVIDER,
    FamilyState.AWAITING_KEY: ChatStep.AWAITING_KEY,
    FamilyState.AWAITING_NEW_KEY: ChatStep.AWAITING_NEW_KEY,
    FamilyState.AWAITING_NEW_PROVIDER: ChatStep.AWAITING_NEW_PROVIDER,
    FamilyState.ACTIVE: ChatStep.ACTIVE,
}


def find_chat_step(chat_id: int, *, accounts: FamilyAccounts) -> ChatStep:
    account = accounts.find_family_account(chat_id)
    return ChatStep.NEW if account is None else _STEP_BY_STATE[account.state]
