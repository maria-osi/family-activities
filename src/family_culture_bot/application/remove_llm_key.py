from datetime import date

from family_culture_bot.application.compose_registration_messages import (
    compose_key_removed,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import drop_llm_key


def remove_llm_key(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    today: date,
) -> None:
    """Quita la clave y retira el consentimiento del proveedor de IA."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    try:
        updated = drop_llm_key(account)
    except DomainError:
        send_pending_registration_step(
            account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
        )
        return
    previous_provider = account.llm_provider
    accounts.remove_llm_key(updated, today)
    sender.send_message(chat_id, compose_key_removed(previous_provider))
