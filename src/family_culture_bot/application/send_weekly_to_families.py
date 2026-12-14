import logging
from datetime import date

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.find_cultural_activities import ActivitySource
from family_culture_bot.application.find_family_search_profile import (
    find_family_search_profile,
)
from family_culture_bot.application.profile_defaults import ProfileDefaults
from family_culture_bot.application.purge_expired_records import purge_expired_records
from family_culture_bot.application.read_once_activity_source import (
    ReadOnceActivitySource,
)
from family_culture_bot.application.send_weekly_recommendations import (
    DeliveryLog,
    MessageDeliveryError,
    MessageSender,
    send_weekly_recommendations,
)

_LOGGER = logging.getLogger(__name__)


def send_weekly_to_families(
    delivery_date: date,
    *,
    accounts: FamilyAccounts,
    source: ActivitySource,
    sender: MessageSender,
    log: DeliveryLog,
    profile_defaults: ProfileDefaults,
) -> None:
    """Envía el resumen a cada familia activa sin envío confirmado ese viernes.

    Un rechazo permanente de una familia no se reintenta. Si alguna familia falla
    de forma transitoria, lanza `MessageDeliveryError` tras atender a las demás.
    """
    purge_expired_records(accounts=accounts, log=log, today=delivery_date)
    agenda = ReadOnceActivitySource(source)
    retry = False
    for chat_id in accounts.find_active_chat_ids():
        account = accounts.find_family_account(chat_id)
        if account is None:
            continue
        profile = find_family_search_profile(account, profile_defaults)
        try:
            send_weekly_recommendations(
                agenda,
                sender,
                log,
                delivery_date,
                chat_id=chat_id,
                home_area=profile.home_area,
                nearby_areas=profile.nearby_areas,
                child_age_bands=profile.child_age_bands,
            )
        except MessageDeliveryError as error:
            if error.permanent:
                _LOGGER.warning("event=weekly_delivery_rejected")
            else:
                _LOGGER.warning("event=weekly_delivery_failed")
                retry = True
    if retry:
        raise MessageDeliveryError()
