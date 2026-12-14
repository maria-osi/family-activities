import math
from collections.abc import Callable
from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from family_culture_bot.application.profile_defaults import ProfileDefaults
from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error


class _UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ConstructorError(problem="El YAML contiene claves duplicadas.")
        return mapping


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_positive_number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _is_non_negative_number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _is_positive_integer(value: object) -> bool:
    return type(value) is int and value > 0


def _is_boolean(value: object) -> bool:
    return type(value) is bool


def _list_of_text(value: object) -> bool:
    return isinstance(value, list) and all(_is_text(item) for item in value)


_Schema = dict[str, "Callable[[object], bool] | _Schema"]

# Claves admitidas: las del perfil salvo lo que da cada familia en el alta.
_DEFAULTS_SCHEMA: _Schema = {
    "nearby_areas": _list_of_text,
    "search_radius_km": _is_positive_number,
    "lookahead_days": _is_positive_integer,
    "budget": {
        "prefer_free": _is_boolean,
        "max_price_eur": _is_non_negative_number,
    },
    "interests": _list_of_text,
    "delivery": {
        "weekly_digest_day": _is_text,
        "urgent_registration_alerts": _is_boolean,
    },
    "filters": {
        "require_reliable_age_match": _is_boolean,
        "require_future_date": _is_boolean,
        "require_location": _is_boolean,
        "require_official_or_verifiable_link": _is_boolean,
        "exclude_seen_events": _is_boolean,
        "include_commercial_fallback": _is_boolean,
    },
}


def _conforms(value: object, schema: _Schema) -> bool:
    if not isinstance(value, dict) or not set(value) <= set(schema):
        return False
    for key, item in value.items():
        rule = schema[key]
        if isinstance(rule, dict):
            if not _conforms(item, rule):
                return False
        elif not rule(item):
            return False
    return True


class YamlProfileDefaultsReader:
    def __init__(self, path: Path = Path("config/profile_defaults.yml")) -> None:
        self._path = path

    def find_profile_defaults(self) -> ProfileDefaults:
        try:
            document = self._path.read_text(encoding="utf-8")
        except FileNotFoundError as cause:
            raise domain_error(
                ErrorLabel.PROFILE_DEFAULTS, ErrorReason.MISSING, cause=cause
            ) from None
        except (UnicodeDecodeError, OSError) as cause:
            raise domain_error(
                ErrorLabel.PROFILE_DEFAULTS, ErrorReason.UNREADABLE, cause=cause
            ) from None
        try:
            defaults = yaml.load(document, Loader=_UniqueKeySafeLoader)
        except (yaml.YAMLError, RecursionError, ValueError) as cause:
            raise domain_error(
                ErrorLabel.PROFILE_DEFAULTS, ErrorReason.INVALID_YAML, cause=cause
            ) from None
        if not _conforms(defaults, _DEFAULTS_SCHEMA):
            raise domain_error(ErrorLabel.PROFILE_DEFAULTS, ErrorReason.INVALID_SHAPE)
        return ProfileDefaults(
            nearby_areas=tuple(
                area.strip() for area in defaults.get("nearby_areas", [])
            )
        )
