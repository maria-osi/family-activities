from datetime import date

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import request_new_profile


def restart_family_profile(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    today: date,
) -> None:
    """`/perfil`: vuelve a pedir zona y franja; las anteriores se bloquean."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    try:
        account = request_new_profile(account)
    except DomainError:
        pass
    else:
        accounts.replace_family_profile(account, today)
    send_pending_registration_step(
        account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
