from datetime import date

from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.send_weekly_recommendations import DeliveryLog
from family_culture_bot.domain.retention import (
    find_blocked_data_cutoff,
    find_delivery_cutoff,
    find_unfinished_registration_cutoff,
)


def purge_expired_records(
    *, accounts: FamilyAccounts, log: DeliveryLog, today: date
) -> None:
    """Destruye lo que llegó al fin de su conservación, sin pasar por el bloqueo."""
    log.purge_expired_deliveries(find_delivery_cutoff(today))
    accounts.delete_expired_registrations(find_unfinished_registration_cutoff(today))
    accounts.destroy_blocked_data(find_blocked_data_cutoff(today))
