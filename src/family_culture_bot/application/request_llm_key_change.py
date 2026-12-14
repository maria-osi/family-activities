from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import request_new_llm_key


def request_llm_key_change(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """`/clave`: pide una clave nueva o permite quitar la actual."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    try:
        account = request_new_llm_key(account)
    except DomainError:
        pass
    else:
        accounts.save_family_account(account)
    send_pending_registration_step(
        account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
