from family_culture_bot.application.compose_registration_messages import (
    compose_family_configuration,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.family_account import FamilyState


def show_family_configuration(
    chat_id: int, *, accounts: FamilyAccounts, sender: MessageSender
) -> None:
    """Muestra el perfil activo y ofrece cambiarlo o cambiar de proveedor."""
    account = accounts.find_family_account(chat_id)
    if account is None or account.state is not FamilyState.ACTIVE:
        return
    sender.send_message(
        chat_id,
        compose_family_configuration(
            home_area=account.home_area,
            child_ages=account.child_ages,
            provider=account.llm_provider,
            has_llm_key=account.has_llm_key,
        ),
    )
