from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import record_home_area


def choose_home_area(
    chat_id: int,
    area: str,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """Guarda el distrito elegido; uno que no está en el mapa se vuelve a pedir."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    if area in area_map.find_district_names():
        try:
            updated = record_home_area(account, area)
        except DomainError:
            pass
        else:
            accounts.save_family_account(updated)
            account = updated
    send_pending_registration_step(
        account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
