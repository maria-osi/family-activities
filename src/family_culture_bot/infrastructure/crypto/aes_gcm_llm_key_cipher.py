import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from family_culture_bot.application.family_accounts import SealedLlmKey
from family_culture_bot.application.llm_key_cipher import LlmKeyUnreadableError

_KEY_BYTES = 32
_IV_BYTES = 12


class MasterKeyError(ValueError):
    def __init__(self) -> None:
        super().__init__("La clave maestra debe ser 32 bytes en base64.")


def _chat_data(chat_id: int) -> bytes:
    return str(chat_id).encode("ascii")


class AesGcmLlmKeyCipher:
    """Cifra la clave de Groq con AES-GCM de 256 bits atada al chat que la guarda."""

    def __init__(self, master_key_base64: str) -> None:
        try:
            master_key = base64.b64decode(master_key_base64.strip(), validate=True)
        except (binascii.Error, ValueError, AttributeError):
            raise MasterKeyError from None
        if len(master_key) != _KEY_BYTES:
            raise MasterKeyError
        self._aead = AESGCM(master_key)

    def seal_llm_key(self, chat_id: int, key: str) -> SealedLlmKey:
        iv = os.urandom(_IV_BYTES)
        ciphertext = self._aead.encrypt(iv, key.encode("utf-8"), _chat_data(chat_id))
        return SealedLlmKey(ciphertext, iv)

    def open_llm_key(self, chat_id: int, sealed_key: SealedLlmKey) -> str:
        try:
            plain = self._aead.decrypt(
                sealed_key.iv, sealed_key.ciphertext, _chat_data(chat_id)
            )
            return plain.decode("utf-8")
        except (InvalidTag, ValueError) as error:
            raise LlmKeyUnreadableError(cause=error) from None
