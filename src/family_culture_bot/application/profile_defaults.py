from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ProfileDefaults:
    """Valores del perfil que el alta no pregunta."""

    nearby_areas: tuple[str, ...] = ()


class ProfileDefaultsReader(Protocol):
    def find_profile_defaults(self) -> ProfileDefaults: ...


def find_profile_defaults(reader: ProfileDefaultsReader) -> ProfileDefaults:
    return reader.find_profile_defaults()
