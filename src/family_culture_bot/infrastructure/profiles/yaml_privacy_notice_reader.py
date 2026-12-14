from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error

_CONTACT_PLACEHOLDER = "{controller_contact}"
_KEYS = frozenset({"version", "basic", "full", "groq", "openai", "claude", "gemini"})


class _UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ConstructorError(problem="El YAML contiene claves duplicadas.")
        return mapping


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


class YamlPrivacyNoticeReader:
    """Lee los textos de información y pone el contacto del responsable."""

    def __init__(
        self,
        controller_contact: str,
        path: Path = Path("config/privacy_notice.yml"),
    ) -> None:
        self._contact = controller_contact.strip()
        self._path = path

    def find_privacy_notice(self) -> PrivacyNotice:
        try:
            document = self._path.read_text(encoding="utf-8")
        except FileNotFoundError as cause:
            raise domain_error(
                ErrorLabel.PRIVACY_NOTICE, ErrorReason.MISSING, cause=cause
            ) from None
        except (UnicodeDecodeError, OSError) as cause:
            raise domain_error(
                ErrorLabel.PRIVACY_NOTICE, ErrorReason.UNREADABLE, cause=cause
            ) from None
        try:
            notice = yaml.load(document, Loader=_UniqueKeySafeLoader)
        except (yaml.YAMLError, RecursionError, ValueError) as cause:
            raise domain_error(
                ErrorLabel.PRIVACY_NOTICE, ErrorReason.INVALID_YAML, cause=cause
            ) from None
        if (
            not isinstance(notice, dict)
            or set(notice) != _KEYS
            or not all(_is_text(value) for value in notice.values())
        ):
            raise domain_error(ErrorLabel.PRIVACY_NOTICE, ErrorReason.INVALID_SHAPE)

        def fill(text: str) -> str:
            return text.strip().replace(_CONTACT_PLACEHOLDER, self._contact)

        return PrivacyNotice(
            version=notice["version"].strip(),
            basic=fill(notice["basic"]),
            full=fill(notice["full"]),
            groq=fill(notice["groq"]),
            openai=fill(notice["openai"]),
            claude=fill(notice["claude"]),
            gemini=fill(notice["gemini"]),
        )
