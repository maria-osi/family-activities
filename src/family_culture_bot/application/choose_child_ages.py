from family_culture_bot.application.compose_registration_messages import (
    compose_ages_invalid,
    compose_profile_updated,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.age_band import parse_age_bands
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.family_account import (
    FamilyState,
    record_child_ages,
    skip_llm_key,
)


def choose_child_ages(
    chat_id: int,
    text: str,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """Guarda la franja de edad; una inválida se explica y se vuelve a pedir."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    if account.state is not FamilyState.AWAITING_AGES:
        send_pending_registration_step(
            account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
        )
        return
    try:
        updated = record_child_ages(account, parse_age_bands(text))
    except DomainError:
        sender.send_message(chat_id, compose_ages_invalid())
        return
    if account.registration_completed:
        # `/perfil` de una familia ya dada de alta: no se vuelve a pedir la clave.
        accounts.save_family_account(skip_llm_key(updated))
        sender.send_message(chat_id, compose_profile_updated())
        return
    accounts.save_family_account(updated)
    send_pending_registration_step(
        updated, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
