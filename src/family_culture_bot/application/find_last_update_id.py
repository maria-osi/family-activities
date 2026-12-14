from family_culture_bot.application.family_accounts import FamilyAccounts


def find_last_update_id(*, accounts: FamilyAccounts) -> int | None:
    return accounts.find_last_update_id()
