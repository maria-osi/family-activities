from family_culture_bot.application.compose_registration_messages import (
    compose_ages_request,
    compose_area_request,
    compose_data_consent_request,
    compose_groq_consent_request,
    compose_key_request,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import FamilyAccount, FamilyState


def send_pending_registration_step(
    account: FamilyAccount,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """Envía la petición del paso que la cuenta tiene pendiente."""
    chat_id = account.chat_id
    state = account.state
    if state is FamilyState.AWAITING_CONSENT:
        sender.send_message(chat_id, compose_data_consent_request(notice))
    elif state is FamilyState.AWAITING_AREA:
        sender.send_message(
            chat_id, compose_area_request(area_map.find_district_names())
        )
    elif state is FamilyState.AWAITING_AGES:
        sender.send_message(chat_id, compose_ages_request())
    elif state in (FamilyState.AWAITING_KEY, FamilyState.AWAITING_NEW_KEY):
        replacing = state is FamilyState.AWAITING_NEW_KEY
        if accounts.find_family_consents(chat_id).groq_version is None:
            sender.send_message(
                chat_id, compose_groq_consent_request(notice, can_cancel=replacing)
            )
        else:
            sender.send_message(
                chat_id,
                compose_key_request(replacing=replacing, has_key=account.has_llm_key),
            )
