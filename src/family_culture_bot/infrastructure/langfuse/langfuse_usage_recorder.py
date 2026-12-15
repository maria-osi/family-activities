import base64
import json
import logging
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlparse

from family_culture_bot.application.llm_usage_recorder import LlmUsage
from family_culture_bot.infrastructure.interpreter.http_query_interpreter import (
    Connection,
)

_PATH = "/api/public/ingestion"
_TIMEOUT_SECONDS = 3
_LOGGER = logging.getLogger(__name__)


def _start_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, daemon=True).start()


class LangfuseUsageRecorder:
    """Envía a Langfuse solo metadatos de consumo: modelo, tokens y latencia."""

    def __init__(
        self,
        public_key: str,
        secret_key: str,
        host: str,
        *,
        connection_factory: Callable[[], Connection] | None = None,
        submit: Callable[[Callable[[], None]], None] = _start_thread,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not public_key.strip() or not secret_key.strip():
            raise ValueError("Faltan las claves de Langfuse.")
        parsed = urlparse(host.strip())
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("El host de Langfuse debe ser una URL https.")
        credentials = f"{public_key.strip()}:{secret_key.strip()}".encode()
        self._headers = {
            "Authorization": "Basic " + base64.b64encode(credentials).decode(),
            "Content-Type": "application/json",
        }
        hostname = parsed.hostname
        self._connection_factory = connection_factory or (
            lambda: HTTPSConnection(  # type: ignore[return-value]
                hostname, parsed.port, timeout=_TIMEOUT_SECONDS
            )
        )
        self._submit = submit
        self._now = now

    def record_llm_usage(self, usage: LlmUsage) -> None:
        body = json.dumps(self._batch(usage)).encode("utf-8")
        self._submit(lambda: self._send(body))

    def _batch(self, usage: LlmUsage) -> dict[str, object]:
        end = self._now()
        start = end - timedelta(milliseconds=usage.latency_ms)
        trace_id = str(uuid.uuid4())
        details = {
            key: value
            for key, value in (
                ("input", usage.input_tokens),
                ("output", usage.output_tokens),
            )
            if value is not None
        }
        generation: dict[str, object] = {
            "id": str(uuid.uuid4()),
            "traceId": trace_id,
            "name": "interpret_activity_question",
            "model": usage.model,
            "startTime": start.isoformat(),
            "endTime": end.isoformat(),
            "level": "DEFAULT" if usage.succeeded else "ERROR",
            "metadata": {"provider": usage.provider.value},
        }
        if details:
            generation["usageDetails"] = details
        return {
            "batch": [
                {
                    "id": str(uuid.uuid4()),
                    "type": "trace-create",
                    "timestamp": start.isoformat(),
                    "body": {"id": trace_id, "name": "interpret_activity_question"},
                },
                {
                    "id": str(uuid.uuid4()),
                    "type": "generation-create",
                    "timestamp": end.isoformat(),
                    "body": generation,
                },
            ]
        }

    def _send(self, body: bytes) -> None:
        connection = None
        try:
            connection = self._connection_factory()
            connection.request("POST", _PATH, body, self._headers)
            status = connection.getresponse().status
            if status >= 300:
                _LOGGER.warning("Langfuse rechazó el registro de consumo: %s", status)
        except (OSError, HTTPException) as error:
            _LOGGER.warning(
                "No se pudo registrar el consumo en Langfuse: %s", type(error).__name__
            )
        finally:
            if connection is not None:
                try:
                    connection.close()
                except (OSError, HTTPException):
                    _LOGGER.warning("No se pudo cerrar la conexión con Langfuse.")
