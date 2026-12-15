import base64
import json
import logging
import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlparse

from family_culture_bot.application.llm_usage_recorder import LlmUsage
from family_culture_bot.infrastructure.interpreter.http_query_interpreter import (
    Connection,
)

_PATH = "/api/public/otel/v1/traces"
_INGESTION_VERSION = "4"
_SPAN_NAME = "interpret_activity_question"
_TIMEOUT_SECONDS = 3
_LOGGER = logging.getLogger(__name__)


def _nanoseconds(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) * 1_000


def _value(value: str | int) -> dict[str, str]:
    if isinstance(value, int):
        return {"intValue": str(value)}
    return {"stringValue": value}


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
            "x-langfuse-ingestion-version": _INGESTION_VERSION,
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
        body = json.dumps(self._payload(usage)).encode("utf-8")
        self._submit(lambda: self._send(body))

    def _payload(self, usage: LlmUsage) -> dict[str, object]:
        """Un span OTLP/HTTP JSON de tipo generation; Langfuse ya no acepta /ingestion."""
        end = self._now()
        start = end - timedelta(milliseconds=usage.latency_ms)
        usage_details = {
            key: value
            for key, value in (
                ("input", usage.input_tokens),
                ("output", usage.output_tokens),
            )
            if value is not None
        }
        attributes: dict[str, str | int] = {
            "langfuse.trace.name": _SPAN_NAME,
            "langfuse.observation.type": "generation",
            "langfuse.observation.model.name": usage.model,
            "langfuse.observation.metadata.provider": usage.provider.value,
            "gen_ai.request.model": usage.model,
        }
        if usage_details:
            attributes["langfuse.observation.usage_details"] = json.dumps(usage_details)
        if usage.input_tokens is not None:
            attributes["gen_ai.usage.input_tokens"] = usage.input_tokens
        if usage.output_tokens is not None:
            attributes["gen_ai.usage.output_tokens"] = usage.output_tokens
        if not usage.succeeded:
            attributes["langfuse.observation.level"] = "ERROR"
        span = {
            "traceId": secrets.token_hex(16),
            "spanId": secrets.token_hex(8),
            "name": _SPAN_NAME,
            "kind": 1,
            "startTimeUnixNano": str(_nanoseconds(start)),
            "endTimeUnixNano": str(_nanoseconds(end)),
            "attributes": [
                {"key": key, "value": _value(value)}
                for key, value in attributes.items()
            ],
            "status": {"code": 1 if usage.succeeded else 2},
        }
        return {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {
                                "key": "service.name",
                                "value": {"stringValue": "family-culture-bot"},
                            }
                        ]
                    },
                    "scopeSpans": [
                        {"scope": {"name": "family-culture-bot"}, "spans": [span]}
                    ],
                }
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
