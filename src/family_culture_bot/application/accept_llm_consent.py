from datetime import datetime

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import FamilyState

_KEY_STATES = (FamilyState.AWAITING_KEY, FamilyState.AWAITING_NEW_KEY)


def accept_llm_consent(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    at: datetime,
) -> None:
    """Confirma cuenta comercial con DPA y registra el aviso del proveedor."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    provider = account.pending_llm_provider
    if account.state in _KEY_STATES and provider is not None:
        accounts.save_llm_consent(chat_id, provider, notice.version, at)
    send_pending_registration_step(
        account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
