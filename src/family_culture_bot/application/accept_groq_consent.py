from datetime import datetime

from family_culture_bot.application.accept_llm_consent import accept_llm_consent
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.send_weekly_recommendations import MessageSender
from family_culture_bot.domain.activity_question import AreaMap


def accept_groq_consent(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    notice: PrivacyNotice,
    area_map: AreaMap,
    sender: MessageSender,
    at: datetime,
) -> None:
    """Compatibilidad: acepta el aviso del proveedor pendiente."""
    accept_llm_consent(
        chat_id,
        accounts=accounts,
        notice=notice,
        area_map=area_map,
        sender=sender,
        at=at,
    )
