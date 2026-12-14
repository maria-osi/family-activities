from family_culture_bot.application.compose_registration_messages import (
    compose_family_data,
    compose_full_privacy_notice,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_weekly_recommendations import (
    DeliveryLog,
    MessageSender,
)


def find_family_data(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    log: DeliveryLog,
    notice: PrivacyNotice,
    sender: MessageSender,
) -> None:
    """`/privacidad`: envía la información completa y los datos de ese chat."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        sender.send_message(chat_id, compose_full_privacy_notice(notice))
        return
    sender.send_message(
        chat_id,
        compose_family_data(
            notice,
            state=account.state.value,
            home_area=account.home_area,
            child_ages=account.child_ages,
            has_llm_key=account.has_llm_key,
            llm_provider=account.llm_provider,
            registered_on=account.registered_on.isoformat(),
            consents=accounts.find_family_consents(chat_id),
            delivery_count=log.find_confirmed_delivery_count(chat_id),
        ),
    )
