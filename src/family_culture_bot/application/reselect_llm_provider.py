from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import return_to_llm_provider_selection


def reselect_llm_provider(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """Vuelve a elegir proveedor sin modificar la clave activa."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    try:
        account = return_to_llm_provider_selection(account)
    except DomainError:
        return
    accounts.save_family_account(account)
    send_pending_registration_step(
        account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
