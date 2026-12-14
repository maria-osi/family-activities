from datetime import date
from enum import Enum

from family_culture_bot.application.compose_registration_messages import (
    compose_data_consent_request,
    compose_family_cap_reached,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import open_family_account
from family_culture_bot.domain.family_cap import can_register_family


class RegistrationStart(Enum):
    STARTED = "STARTED"
    RESUMED = "RESUMED"
    FULL = "FULL"


def start_family_registration(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    max_users: int,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    today: date,
) -> RegistrationStart:
    """Abre el alta de un chat nuevo si cabe; si ya hay cuenta, repite su paso."""
    existing = accounts.find_family_account(chat_id)
    if existing is not None:
        send_pending_registration_step(
            existing,
            accounts=accounts,
            notice=notice,
            area_map=area_map,
            sender=sender,
        )
        return RegistrationStart.RESUMED
    if not can_register_family(accounts.find_family_count(), max_users):
        sender.send_message(chat_id, compose_family_cap_reached())
        return RegistrationStart.FULL
    accounts.save_family_account(open_family_account(chat_id, today))
    sender.send_message(chat_id, compose_data_consent_request(notice))
    return RegistrationStart.STARTED
