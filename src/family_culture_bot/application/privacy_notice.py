from dataclasses import dataclass
from typing import Protocol

from family_culture_bot.domain.llm_provider import LlmProvider


@dataclass(frozen=True, slots=True)
class PrivacyNotice:
    """Textos de información y su versión, que se guarda con cada consentimiento."""

    version: str
    basic: str
    full: str
    groq: str
    openai: str = ""
    claude: str = ""
    gemini: str = ""

    def for_provider(self, provider: LlmProvider) -> str:
        text = {
            LlmProvider.GROQ: self.groq,
            LlmProvider.OPENAI: self.openai,
            LlmProvider.CLAUDE: self.claude,
            LlmProvider.GEMINI: self.gemini,
        }[provider]
        return text or self.groq


class PrivacyNoticeReader(Protocol):
    def find_privacy_notice(self) -> PrivacyNotice: ...


def find_privacy_notice(reader: PrivacyNoticeReader) -> PrivacyNotice:
    return reader.find_privacy_notice()
