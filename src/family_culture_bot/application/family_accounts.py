from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from family_culture_bot.domain.family_account import FamilyAccount
from family_culture_bot.domain.message_rate import MessageRate


@dataclass(frozen=True, slots=True)
class SealedLlmKey:
    """Clave de Groq cifrada: texto cifrado con su vector de inicialización."""

    ciphertext: bytes = b""
    iv: bytes = b""

    def __repr__(self) -> str:
        return "SealedLlmKey()"


@dataclass(frozen=True, slots=True)
class FamilyConsents:
    data_version: str | None = None
    data_given_at: datetime | None = None
    groq_version: str | None = None
    groq_given_at: datetime | None = None


class FamilyAccounts(Protocol):
    def find_family_account(self, chat_id: int) -> FamilyAccount | None: ...

    def find_family_count(self) -> int: ...

    def find_active_chat_ids(self) -> tuple[int, ...]: ...

    def find_family_consents(self, chat_id: int) -> FamilyConsents: ...

    def find_sealed_llm_key(self, chat_id: int) -> SealedLlmKey | None: ...

    def find_message_rate(self, chat_id: int) -> MessageRate: ...

    def find_last_update_id(self) -> int | None: ...

    def save_family_account(self, account: FamilyAccount) -> None: ...

    def save_data_consent(self, chat_id: int, version: str, at: datetime) -> None: ...

    def save_groq_consent(self, chat_id: int, version: str, at: datetime) -> None: ...

    def save_message_rate(self, chat_id: int, rate: MessageRate) -> None: ...

    def save_last_update_id(self, update_id: int) -> None: ...

    def replace_family_profile(self, account: FamilyAccount, blocked_on: date) -> None:
        """Guarda la cuenta con el perfil vacío y bloquea el perfil anterior."""
        ...

    def replace_llm_key(
        self, account: FamilyAccount, sealed_key: SealedLlmKey, blocked_on: date
    ) -> None:
        """Guarda la cuenta con la clave nueva y bloquea la anterior, si había."""
        ...

    def remove_llm_key(self, account: FamilyAccount, blocked_on: date) -> None:
        """Guarda la cuenta sin clave y bloquea la clave y el consentimiento de Groq."""
        ...

    def block_family_data(self, chat_id: int, blocked_on: date) -> None:
        """Bloquea y suprime los datos del chat en una sola transacción."""
        ...

    def delete_expired_registrations(self, before: date) -> None: ...

    def destroy_blocked_data(self, before: date) -> None: ...
