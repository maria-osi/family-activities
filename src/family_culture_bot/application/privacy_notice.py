from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class PrivacyNotice:
    """Textos de información y su versión, que se guarda con cada consentimiento."""

    version: str
    basic: str
    full: str
    groq: str


class PrivacyNoticeReader(Protocol):
    def find_privacy_notice(self) -> PrivacyNotice: ...


def find_privacy_notice(reader: PrivacyNoticeReader) -> PrivacyNotice:
    return reader.find_privacy_notice()
