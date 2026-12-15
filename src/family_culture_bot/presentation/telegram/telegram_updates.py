import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from typing import Protocol

from family_culture_bot.application.chat_examples import find_chat_example_question
from family_culture_bot.application.check_message_rate import RateVerdict
from family_culture_bot.application.find_chat_step import ChatStep
from family_culture_bot.application.plan_buttons import (
    ADD_TO_PLAN_PREFIX,
    CLEAR_PLAN_KEY,
    REMOVE_FROM_PLAN_PREFIX,
)
from family_culture_bot.application.recognize_plan_request import (
    is_clear_plan_request,
    is_show_plan_request,
)
from family_culture_bot.application.registration_buttons import (
    AREA_KEY_PREFIX,
    CHANGE_PROFILE_KEY,
    CHANGE_PROVIDER_KEY,
    CONSENT_DATA_KEY,
    CONSENT_GROQ_KEY,
    CONSENT_LLM_KEY,
    PROVIDER_KEY_PREFIX,
    REMOVE_KEY_KEY,
    SKIP_KEY_KEY,
)
from family_culture_bot.application.send_chat_guide import ChatGuide
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)

MAX_QUESTION_LENGTH = 300
_LOGGER = logging.getLogger(__name__)
_CONFLICT_WAIT_SECONDS = 5.0
_HOST = "api.telegram.org"
_POLL_TIMEOUT_SECONDS = 30
_SOCKET_TIMEOUT_SECONDS = 40
_MAX_BACKOFF_SECONDS = 60.0
_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_RESPONSE_BYTES = 1024 * 1024


class TelegramTokenRejectedError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Telegram ha rechazado el valor de TELEGRAM_BOT_TOKEN.")


class _Response(Protocol):
    status: int

    def read(self, amt: int | None = None) -> bytes: ...


class _Connection(Protocol):
    def request(
        self, method: str, url: str, body: bytes, headers: dict[str, str]
    ) -> None: ...

    def getresponse(self) -> _Response: ...

    def close(self) -> None: ...


def _open_telegram_connection() -> _Connection:
    return HTTPSConnection(_HOST, timeout=_SOCKET_TIMEOUT_SECONDS)  # type: ignore[return-value]


class _TransientError(Exception):
    def __init__(self, retry_after: float | None = None) -> None:
        super().__init__()
        self.retry_after = retry_after


def _decode(payload: bytes) -> object:
    try:
        return json.loads(payload)
    except ValueError:
        return None


def _retry_after(payload: bytes) -> float | None:
    data = _decode(payload)
    if not isinstance(data, dict):
        return None
    parameters = data.get("parameters")
    if not isinstance(parameters, dict):
        return None
    value = parameters.get("retry_after")
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _parse_updates(payload: bytes) -> list[dict[str, object]]:
    data = _decode(payload)
    if not isinstance(data, dict) or data.get("ok") is not True:
        raise _TransientError
    result = data.get("result")
    if not isinstance(result, list):
        raise _TransientError
    return [item for item in result if isinstance(item, dict)]


def _update_id(update: dict[str, object]) -> int | None:
    value = update.get("update_id")
    if type(value) is not int:
        return None
    return value


class _UpdatesClient:
    def __init__(
        self, token: str, connection_factory: Callable[[], _Connection]
    ) -> None:
        self._path = f"/bot{token}/getUpdates"
        self._answer_path = f"/bot{token}/answerCallbackQuery"
        self._connection_factory = connection_factory

    def get_updates(
        self, offset: int, timeout: int, *, allowed: bool = True
    ) -> list[dict[str, object]]:
        parameters: dict[str, object] = {"offset": offset, "timeout": timeout}
        if allowed:
            parameters["allowed_updates"] = ["message", "callback_query"]
        body = json.dumps(parameters).encode("utf-8")
        try:
            connection = self._connection_factory()
            try:
                connection.request(
                    "POST", self._path, body, {"Content-Type": "application/json"}
                )
                response = connection.getresponse()
                status = response.status
                payload = response.read(_MAX_RESPONSE_BYTES)
            finally:
                connection.close()
        except (OSError, HTTPException):
            raise _TransientError from None
        if status == HTTPStatus.OK:
            return _parse_updates(payload)
        if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.NOT_FOUND):
            raise TelegramTokenRejectedError from None
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            raise _TransientError(_retry_after(payload))
        if status == HTTPStatus.CONFLICT:
            # Durante un redespliegue otro proceso pide actualizaciones a la vez.
            raise _TransientError(_CONFLICT_WAIT_SECONDS)
        raise _TransientError

    def answer_callback_query(self, callback_query_id: str) -> None:
        """Confirma una pulsación con un solo intento; ignora cualquier fallo."""
        body = json.dumps({"callback_query_id": callback_query_id}).encode("utf-8")
        try:
            connection = self._connection_factory()
            try:
                connection.request(
                    "POST",
                    self._answer_path,
                    body,
                    {"Content-Type": "application/json"},
                )
                response = connection.getresponse()
                response.read(_MAX_RESPONSE_BYTES)
            finally:
                connection.close()
        except (OSError, HTTPException):
            return


@dataclass(frozen=True, slots=True)
class ChatActions:
    """Casos de uso que el long polling reparte; el chat llega siempre primero."""

    check_rate: Callable[[int], RateVerdict]
    find_step: Callable[[int], ChatStep]
    start_registration: Callable[[int], object]
    accept_data_consent: Callable[[int], object]
    accept_groq_consent: Callable[[int], object]
    choose_area: Callable[[int, str], object]
    choose_ages: Callable[[int, str], object]
    skip_key: Callable[[int], object]
    save_key: Callable[[int, int, str], object]
    request_key_change: Callable[[int], object]
    reselect_provider: Callable[[int], object]
    remove_key: Callable[[int], object]
    restart_profile: Callable[[int], object]
    erase_data: Callable[[int], object]
    show_privacy: Callable[[int], object]
    repeat_step: Callable[[int], object]
    answer_question: Callable[[int, str], object]
    send_guide: Callable[[int, ChatGuide], object]
    find_last_update_id: Callable[[], int | None]
    save_last_update_id: Callable[[int], object]
    choose_provider: Callable[[int, str], object] = lambda _chat_id, _provider: None
    show_configuration: Callable[[int], object] = lambda _chat_id: None
    show_plan: Callable[[int], object] = lambda _chat_id: None
    add_to_plan: Callable[[int, str], object] = lambda _chat_id, _reference: None
    remove_from_plan: Callable[[int, str], object] = lambda _chat_id, _reference: None
    clear_plan: Callable[[int], object] = lambda _chat_id: None
    export_data: Callable[[int], object] = lambda _chat_id: None
    restrict_processing: Callable[[int], object] = lambda _chat_id: None
    resume_processing: Callable[[int], object] = lambda _chat_id: None


def run_telegram_updates(
    actions: ChatActions,
    *,
    token: str,
    connection_factory: Callable[[], _Connection] = _open_telegram_connection,
    sleep: Callable[[float], None],
    should_stop: Callable[[], bool],
) -> None:
    """Atiende por long polling los chats privados hasta `should_stop`.

    Retoma desde el último `update_id` guardado y lo avanza tras atender cada
    actualización, también si su proceso falla.
    """
    client = _UpdatesClient(token, connection_factory)
    backoff = _INITIAL_BACKOFF_SECONDS

    def wait(error: _TransientError) -> None:
        nonlocal backoff
        if error.retry_after is None:
            delay = backoff
            backoff = min(backoff * 2, _MAX_BACKOFF_SECONDS)
        else:
            delay = min(max(error.retry_after, 0.0), _MAX_BACKOFF_SECONDS)
        sleep(delay)

    last_update_id = actions.find_last_update_id()
    offset = 0 if last_update_id is None else last_update_id + 1
    while not should_stop():
        try:
            updates = client.get_updates(offset, _POLL_TIMEOUT_SECONDS)
        except _TransientError as error:
            wait(error)
            continue
        backoff = _INITIAL_BACKOFF_SECONDS
        for update in updates:
            update_id = _update_id(update)
            if update_id is None or update_id < offset:
                continue
            try:
                _dispatch_update(update, client, actions)
            except MessageDeliveryError:
                _LOGGER.warning("event=reply_delivery_failed")
            except Exception:  # noqa: BLE001
                # Un fallo no debe atascar la cola: se anota sin datos y sigue.
                _LOGGER.warning("event=update_failed")
            offset = update_id + 1
            actions.save_last_update_id(update_id)


def _private_chat_id(message: object) -> int | None:
    """Devuelve el chat de un mensaje de chat privado, o `None` si es otro tipo."""
    if not isinstance(message, dict):
        return None
    chat = message.get("chat")
    if not isinstance(chat, dict) or chat.get("type") != "private":
        return None
    value = chat.get("id")
    return value if type(value) is int and value > 0 else None


def _dispatch_update(
    update: dict[str, object], client: _UpdatesClient, actions: ChatActions
) -> None:
    message = update.get("message")
    if isinstance(message, dict):
        chat_id = _private_chat_id(message)
        if chat_id is not None:
            _dispatch_message(message, chat_id, actions)
        return
    callback_query = update.get("callback_query")
    if isinstance(callback_query, dict):
        chat_id = _private_chat_id(callback_query.get("message"))
        if chat_id is not None:
            _dispatch_callback_query(callback_query, chat_id, client, actions)


def _command(text: str) -> str | None:
    """Devuelve el comando de un texto que empieza por «/», sin `@bot`."""
    if not text.startswith("/"):
        return None
    return text.split(maxsplit=1)[0].split("@", 1)[0].lower()


def _dispatch_message(
    message: dict[str, object], chat_id: int, actions: ChatActions
) -> None:
    step = actions.find_step(chat_id)
    raw_text = message.get("text")
    text = raw_text.strip() if isinstance(raw_text, str) else None
    command = None if text is None else _command(text)
    if command == "/borrar":
        actions.erase_data(chat_id)
    elif command == "/privacidad":
        actions.show_privacy(chat_id)
    elif command == "/exportar":
        actions.export_data(chat_id)
    elif command == "/limitar":
        actions.restrict_processing(chat_id)
    elif command == "/reanudar":
        actions.resume_processing(chat_id)
    elif command == "/configuracion":
        actions.show_configuration(chat_id)
    elif command == "/agenda":
        actions.show_plan(chat_id)
    elif step is ChatStep.NEW:
        actions.start_registration(chat_id)
    elif text is None:
        actions.send_guide(chat_id, ChatGuide.TEXT_ONLY)
    elif step is not ChatStep.ACTIVE:
        _dispatch_pending_step(message, chat_id, step, text, command, actions)
    elif command == "/clave":
        actions.request_key_change(chat_id)
    elif command == "/perfil":
        actions.restart_profile(chat_id)
    elif command is None and is_show_plan_request(text):
        actions.show_plan(chat_id)
    elif command is None and is_clear_plan_request(text):
        actions.clear_plan(chat_id)
    elif command is None and len(text) > MAX_QUESTION_LENGTH:
        actions.send_guide(chat_id, ChatGuide.TOO_LONG)
    elif command is None and _question_is_allowed(chat_id, actions):
        actions.answer_question(chat_id, text)


def _question_is_allowed(chat_id: int, actions: ChatActions) -> bool:
    verdict = actions.check_rate(chat_id)
    if verdict is RateVerdict.WARN:
        actions.send_guide(chat_id, ChatGuide.RATE_LIMITED)
    return verdict is RateVerdict.ACCEPT


def _dispatch_pending_step(
    message: dict[str, object],
    chat_id: int,
    step: ChatStep,
    text: str,
    command: str | None,
    actions: ChatActions,
) -> None:
    if command is None and step is ChatStep.AWAITING_AGES:
        actions.choose_ages(chat_id, text)
        return
    message_id = message.get("message_id")
    if (
        command is None
        and step in (ChatStep.AWAITING_KEY, ChatStep.AWAITING_NEW_KEY)
        and type(message_id) is int
    ):
        actions.save_key(chat_id, message_id, text)
        return
    actions.repeat_step(chat_id)


def _dispatch_callback_query(
    callback_query: dict[str, object],
    chat_id: int,
    client: _UpdatesClient,
    actions: ChatActions,
) -> None:
    callback_query_id = callback_query.get("id")
    if isinstance(callback_query_id, str):
        client.answer_callback_query(callback_query_id)
    data = callback_query.get("data")
    if not isinstance(data, str):
        actions.send_guide(chat_id, ChatGuide.HELP)
    elif data == CONSENT_DATA_KEY:
        actions.accept_data_consent(chat_id)
    elif data in (CONSENT_LLM_KEY, CONSENT_GROQ_KEY):
        actions.accept_groq_consent(chat_id)
    elif data == SKIP_KEY_KEY:
        actions.skip_key(chat_id)
    elif data == REMOVE_KEY_KEY:
        actions.remove_key(chat_id)
    elif data == CHANGE_PROFILE_KEY:
        actions.restart_profile(chat_id)
    elif data == CHANGE_PROVIDER_KEY:
        if actions.find_step(chat_id) is ChatStep.AWAITING_NEW_KEY:
            actions.reselect_provider(chat_id)
        else:
            actions.request_key_change(chat_id)
    elif data == CLEAR_PLAN_KEY:
        actions.clear_plan(chat_id)
    elif data.startswith(ADD_TO_PLAN_PREFIX):
        actions.add_to_plan(chat_id, data[len(ADD_TO_PLAN_PREFIX) :])
    elif data.startswith(REMOVE_FROM_PLAN_PREFIX):
        actions.remove_from_plan(chat_id, data[len(REMOVE_FROM_PLAN_PREFIX) :])
    elif data.startswith(AREA_KEY_PREFIX):
        actions.choose_area(chat_id, data[len(AREA_KEY_PREFIX) :])
    elif data.startswith(PROVIDER_KEY_PREFIX):
        actions.choose_provider(chat_id, data[len(PROVIDER_KEY_PREFIX) :])
    else:
        _dispatch_example(data, chat_id, actions)


def _dispatch_example(data: str, chat_id: int, actions: ChatActions) -> None:
    question = find_chat_example_question(data)
    if question is None:
        actions.send_guide(chat_id, ChatGuide.HELP)
    elif actions.find_step(chat_id) is ChatStep.ACTIVE:
        if _question_is_allowed(chat_id, actions):
            actions.answer_question(chat_id, question)
    else:
        actions.repeat_step(chat_id)
