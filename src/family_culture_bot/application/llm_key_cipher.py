from typing import Protocol

from family_culture_bot.application.family_accounts import SealedLlmKey


class LlmKeyUnreadableError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo leer la clave guardada.")
        self.cause = cause


class LlmKeyCipher(Protocol):
    def seal_llm_key(self, chat_id: int, key: str) -> SealedLlmKey: ...

    def open_llm_key(self, chat_id: int, sealed_key: SealedLlmKey) -> str:
        """Descifra la clave; un fallo sale como `LlmKeyUnreadableError`."""
        ...
