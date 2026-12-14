from dataclasses import dataclass, field

from family_culture_bot.application.profile_defaults import ProfileDefaults
from family_culture_bot.domain.family_account import FamilyAccount

_DISPLAY_NAME = "Familia"


@dataclass(frozen=True, slots=True)
class FamilyProfileSummary:
    display_name: str = field(repr=False)
    home_area: str | None = field(default=None, repr=False)
    nearby_areas: tuple[str, ...] = field(default=(), repr=False)
    child_age_bands: tuple[tuple[int, int], ...] = field(default=(), repr=False)


def find_family_search_profile(
    account: FamilyAccount, defaults: ProfileDefaults
) -> FamilyProfileSummary:
    """Combina la zona y la franja de la cuenta con los valores por defecto."""
    return FamilyProfileSummary(
        display_name=_DISPLAY_NAME,
        home_area=account.home_area,
        nearby_areas=defaults.nearby_areas,
        child_age_bands=account.child_ages,
    )
