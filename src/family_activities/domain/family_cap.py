from .errors import ErrorLabel, ErrorReason, domain_error


def can_register_family(family_count: int, max_users: int) -> bool:
    """Indica si cabe una familia más con `family_count` ya registradas."""
    return family_count < max_users


def require_family_capacity(family_count: int, max_users: int) -> None:
    if not can_register_family(family_count, max_users):
        raise domain_error(ErrorLabel.FAMILY_CAP, ErrorReason.LIMIT_REACHED)
