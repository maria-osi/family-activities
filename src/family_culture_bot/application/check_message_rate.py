from datetime import datetime

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.domain.message_rate import RateVerdict, record_message

__all__ = ["RateVerdict", "check_message_rate"]


def check_message_rate(
    chat_id: int, *, accounts: FamilyAccounts, now: datetime
) -> RateVerdict:
    """Cuenta un mensaje de una familia registrada; un chat sin cuenta no se limita."""
    if accounts.find_family_account(chat_id) is None:
        return RateVerdict.ACCEPT
    rate, verdict = record_message(accounts.find_message_rate(chat_id), now)
    accounts.save_message_rate(chat_id, rate)
    return verdict
