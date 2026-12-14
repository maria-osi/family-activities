from datetime import datetime

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import record_data_consent


def accept_data_consent(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    at: datetime,
) -> None:
    """Guarda el consentimiento de datos con su versión y pasa a pedir la zona."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    try:
        updated = record_data_consent(account)
    except DomainError:
        updated = account
    else:
        accounts.save_data_consent(chat_id, notice.version, at)
        accounts.save_family_account(updated)
    send_pending_registration_step(
        updated, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
