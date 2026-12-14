from datetime import date

from family_culture_bot.application.compose_registration_messages import (
    compose_data_erased,
    compose_no_data,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.send_weekly_recommendations import MessageSender


def block_family_data(
    chat_id: int, *, accounts: FamilyAccounts, sender: MessageSender, today: date
) -> None:
    """`/borrar`: retira el consentimiento y suprime los datos del chat."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        sender.send_message(chat_id, compose_no_data())
        return
    provider = account.llm_provider
    accounts.block_family_data(chat_id, today)
    sender.send_message(chat_id, compose_data_erased(provider))
