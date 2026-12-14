import re

from .errors import ErrorLabel, ErrorReason, domain_error

AgeBand = tuple[int, int]

_BAND = re.compile(r"[0-9]+(-[0-9]+)?")


def is_age_band(value: object) -> bool:
    """Indica si `value` es una edad entera o un rango `a-b` con `a <= b`."""
    if type(value) is int:
        return value >= 0
    if not isinstance(value, str) or _BAND.fullmatch(value) is None:
        return False
    lower, upper = _to_age_band(value)
    return lower <= upper


def to_age_band(value: int | str) -> AgeBand:
    """Convierte una franja ya validada con `is_age_band` en su par (mínima, máxima)."""
    return _to_age_band(value)


def parse_age_bands(text: str) -> tuple[AgeBand, ...]:
    """Lee franjas separadas por comas, por ejemplo `3, 5-7`."""
    tokens = (
        [token.strip() for token in text.split(",")] if isinstance(text, str) else []
    )
    if not tokens or not all(is_age_band(token) for token in tokens):
        raise domain_error(ErrorLabel.FAMILY_CHILD_AGES, ErrorReason.INVALID)
    return tuple(_to_age_band(token) for token in tokens)


def _to_age_band(value: int | str) -> AgeBand:
    if type(value) is int:
        return (value, value)
    lower, _, upper = value.partition("-")
    return (int(lower), int(upper or lower))
