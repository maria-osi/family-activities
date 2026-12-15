from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from family_culture_bot.domain.family_account import FamilyAccount
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.message_rate import MessageRate


@dataclass(frozen=True, slots=True)
class SealedLlmKey:
    """Clave de proveedor cifrada con su vector de inicialización."""

    ciphertext: bytes = b""
    iv: bytes = b""

    def __repr__(self) -> str:
        return "SealedLlmKey()"


@dataclass(frozen=True, slots=True)
class FamilyConsents:
    data_version: str | None = None
    data_given_at: datetime | None = None
    llm_provider: LlmProvider | None = None
    llm_version: str | None = None
    llm_given_at: datetime | None = None
    pending_llm_provider: LlmProvider | None = None
    pending_llm_version: str | None = None
    pending_llm_given_at: datetime | None = None

    @property
    def groq_version(self) -> str | None:
        return self.llm_version if self.llm_provider is LlmProvider.GROQ else None

    @property
    def groq_given_at(self) -> datetime | None:
        return self.llm_given_at if self.llm_provider is LlmProvider.GROQ else None


class FamilyAccounts(Protocol):
    def find_family_account(self, chat_id: int) -> FamilyAccount | None: ...

    def find_family_count(self) -> int: ...

    def find_active_chat_ids(self) -> tuple[int, ...]: ...

    def find_family_consents(self, chat_id: int) -> FamilyConsents: ...

    def find_sealed_llm_key(self, chat_id: int) -> SealedLlmKey | None: ...

    def find_message_rate(self, chat_id: int) -> MessageRate: ...

    def find_processing_restricted(self, chat_id: int) -> bool: ...

    def find_last_update_id(self) -> int | None: ...

    def save_family_account(self, account: FamilyAccount) -> None: ...

    def save_data_consent(self, chat_id: int, version: str, at: datetime) -> None: ...

    def save_groq_consent(self, chat_id: int, version: str, at: datetime) -> None: ...

    def save_llm_consent(
        self,
        chat_id: int,
        provider: LlmProvider,
        version: str,
        at: datetime,
    ) -> None: ...

    def save_message_rate(self, chat_id: int, rate: MessageRate) -> None: ...

    def save_processing_restriction(self, chat_id: int, restricted: bool) -> None: ...

    def save_last_update_id(self, update_id: int) -> None: ...

    def replace_family_profile(self, account: FamilyAccount, blocked_on: date) -> None:
        """Guarda la cuenta con el perfil vacío y bloquea el perfil anterior."""
        ...

    def replace_llm_key(
        self,
        account: FamilyAccount,
        sealed_key: SealedLlmKey,
        blocked_on: date,
        *,
        provider: LlmProvider | None = None,
        consent_version: str | None = None,
        consented_at: datetime | None = None,
    ) -> None:
        """Sustituye de forma atómica proveedor, consentimiento y clave."""
        ...

    def remove_llm_key(self, account: FamilyAccount, blocked_on: date) -> None:
        """Destruye la clave y bloquea solo su huella y evidencia."""
        ...

    def block_family_data(self, chat_id: int, blocked_on: date) -> None:
        """Bloquea y suprime los datos del chat en una sola transacción."""
        ...

    def delete_expired_registrations(self, before: date) -> None: ...

    def destroy_blocked_data(self, before: date) -> None: ...
