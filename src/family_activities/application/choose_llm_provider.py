from family_activities.application.family_accounts import FamilyAccounts
from family_activities.application.privacy_notice import PrivacyNotice
from family_activities.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_activities.application.send_weekly_recommendations import MessageSender
from family_activities.domain.activity_question import AreaMap
from family_activities.domain.errors import DomainError
from family_activities.domain.family_account import (
    choose_llm_provider as choose_provider,
)
from family_activities.domain.llm_provider import LlmProvider


def choose_llm_provider(
    chat_id: int,
    provider_value: str,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
) -> None:
    """Guarda una selección pendiente sin alterar el proveedor activo."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        return
    try:
        provider = LlmProvider(provider_value)
        updated = choose_provider(account, provider)
    except (DomainError, ValueError):
        send_pending_registration_step(
            account, accounts=accounts, notice=notice, area_map=area_map, sender=sender
        )
        return
    accounts.save_family_account(updated)
    send_pending_registration_step(
        updated, accounts=accounts, notice=notice, area_map=area_map, sender=sender
    )
