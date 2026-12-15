from family_culture_bot.application.compose_registration_messages import (
    compose_no_data,
    compose_processing_restricted,
    compose_processing_resumed,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.send_weekly_recommendations import MessageSender


def restrict_family_processing(
    chat_id: int, *, accounts: FamilyAccounts, sender: MessageSender
) -> None:
    """`/limitar`: conserva los datos sin usarlos hasta `/reanudar`."""
    _change(chat_id, True, accounts, sender)


def resume_family_processing(
    chat_id: int, *, accounts: FamilyAccounts, sender: MessageSender
) -> None:
    """`/reanudar`: levanta la limitación del tratamiento."""
    _change(chat_id, False, accounts, sender)


def _change(
    chat_id: int, restricted: bool, accounts: FamilyAccounts, sender: MessageSender
) -> None:
    if accounts.find_family_account(chat_id) is None:
        sender.send_message(chat_id, compose_no_data())
        return
    accounts.save_processing_restriction(chat_id, restricted)
    sender.send_message(
        chat_id,
        compose_processing_restricted() if restricted else compose_processing_resumed(),
    )
