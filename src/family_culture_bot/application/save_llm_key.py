from datetime import date

from family_culture_bot.application.compose_registration_messages import (
    compose_key_invalid,
    compose_registration_finished,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.llm_key_cipher import LlmKeyCipher
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.registration_buttons import MAX_LLM_KEY_LENGTH
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
    MessageSender,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import FamilyState, store_llm_key

_KEY_STATES = (FamilyState.AWAITING_KEY, FamilyState.AWAITING_NEW_KEY)


def _is_valid_key(key: str) -> bool:
    return (
        bool(key)
        and len(key) <= MAX_LLM_KEY_LENGTH
        and not any(c.isspace() for c in key)
    )


def save_llm_key(
    chat_id: int,
    message_id: int,
    text: str,
    *,
    accounts: FamilyAccounts,
    cipher: LlmKeyCipher,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    today: date,
) -> None:
    """Guarda cifrada la clave recibida, borra su mensaje y confirma sin repetirla."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    consents = accounts.find_family_consents(chat_id)
    provider = account.pending_llm_provider
    consented = (
        provider is not None
        and consents.pending_llm_provider is provider
        and consents.pending_llm_version is not None
        and consents.pending_llm_given_at is not None
    )
    if account.state not in _KEY_STATES or not consented or provider is None:
        send_pending_registration_step(
            account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
        )
        return
    key = text.strip()
    if not _is_valid_key(key):
        sender.send_message(chat_id, compose_key_invalid())
        return
    updated = store_llm_key(account, provider=provider, provider_consent_given=True)
    accounts.replace_llm_key(
        updated,
        cipher.seal_llm_key(chat_id, key),
        today,
        provider=provider,
        consent_version=consents.pending_llm_version,
        consented_at=consents.pending_llm_given_at,
    )
    try:
        sender.delete_message(chat_id, message_id)
    except MessageDeliveryError:
        message_deleted = False
    else:
        message_deleted = True
    sender.send_message(
        chat_id,
        compose_registration_finished(
            home_area=updated.home_area,
            child_ages=updated.child_ages,
            provider=updated.llm_provider,
            has_llm_key=updated.has_llm_key,
            message_deleted=message_deleted,
        ),
    )
