from family_culture_bot.application.compose_registration_messages import (
    compose_key_unchanged,
    compose_registration_finished,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import (
    FamilyState,
    cancel_new_llm_key,
)
from family_culture_bot.domain.family_account import (
    skip_llm_key as skip_account_llm_key,
)


def skip_llm_key(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """Omite la clave en el alta o cancela el cambio de clave de `/clave`."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    if account.state is FamilyState.AWAITING_KEY:
        accounts.save_family_account(skip_account_llm_key(account))
        sender.send_message(chat_id, compose_registration_finished())
    elif account.state is FamilyState.AWAITING_NEW_KEY:
        accounts.save_family_account(cancel_new_llm_key(account))
        sender.send_message(chat_id, compose_key_unchanged())
    else:
        send_pending_registration_step(
            account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
        )
