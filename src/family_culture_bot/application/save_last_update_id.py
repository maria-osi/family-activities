from family_culture_bot.application.family_accounts import FamilyAccounts


def save_last_update_id(update_id: int, *, accounts: FamilyAccounts) -> None:
    accounts.save_last_update_id(update_id)
