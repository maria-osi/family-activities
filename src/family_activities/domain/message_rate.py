from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

MAX_MESSAGES_PER_MINUTE = 5
_RATE_WINDOW = timedelta(seconds=60)


class RateVerdict(Enum):
    ACCEPT = "ACCEPT"
    WARN = "WARN"
    DROP = "DROP"


@dataclass(frozen=True, slots=True)
class MessageRate:
    """Ventana de un minuto: instante en que empezó y mensajes contados."""

    window_started_at: datetime | None = None
    count: int = 0


def record_message(rate: MessageRate, now: datetime) -> tuple[MessageRate, RateVerdict]:
    """Cuenta un mensaje que llega en `now` y devuelve su veredicto.

    Los primeros `MAX_MESSAGES_PER_MINUTE` de la ventana se aceptan, el siguiente
    avisa una sola vez y el resto se descarta.
    """
    started = rate.window_started_at
    if started is None or now - started >= _RATE_WINDOW or now < started:
        return MessageRate(now, 1), RateVerdict.ACCEPT
    count = rate.count + 1
    updated = MessageRate(started, count)
    if count <= MAX_MESSAGES_PER_MINUTE:
        return updated, RateVerdict.ACCEPT
    if count == MAX_MESSAGES_PER_MINUTE + 1:
        return updated, RateVerdict.WARN
    return updated, RateVerdict.DROP
