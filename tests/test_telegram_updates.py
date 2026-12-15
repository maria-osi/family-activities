import json
from http.client import RemoteDisconnected
from traceback import format_exception

import pytest

from family_culture_bot.application.check_message_rate import RateVerdict
from family_culture_bot.application.compose_chat_answer import ChatGuide
from family_culture_bot.application.find_chat_step import ChatStep
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.presentation.telegram import telegram_updates
from family_culture_bot.presentation.telegram.telegram_updates import (
    MAX_QUESTION_LENGTH,
    ChatActions,
    TelegramTokenRejectedError,
    run_telegram_updates,
)

TOKEN = "987654:SECRET-token-value"
CHAT = 424242


def ok(*updates: dict) -> tuple[int, bytes]:
    return 200, json.dumps({"ok": True, "result": list(updates)}).encode()


def message(
    update_id: int,
    text: str | None = "hola",
    chat: int = CHAT,
    kind: str = "private",
    **extra: object,
) -> dict:
    body: dict = {"chat": {"id": chat, "type": kind}, "message_id": 70, **extra}
    if text is not None:
        body["text"] = text
    return {"update_id": update_id, "message": body}


def callback(
    update_id: int,
    data: object = "weekend_home",
    chat: int | None = CHAT,
    query_id: object = "cb-1",
    kind: str = "private",
) -> dict:
    query: dict = {"from": {"id": 777, "username": "persona-ficticia"}}
    if query_id is not None:
        query["id"] = query_id
    if data is not None:
        query["data"] = data
    if chat is not None:
        query["message"] = {"chat": {"id": chat, "type": kind}}
    return {"update_id": update_id, "callback_query": query}


class FakeTelegram:
    """Conexión falsa: cada petición consume un paso; al agotarlos, el bucle para."""

    def __init__(self, *steps: object) -> None:
        self.steps = list(steps)
        self.requests: list[dict] = []
        self.acks: list[dict] = []
        self.ack_failure: BaseException | None = None
        self.closed = 0
        self.read_limits: list[int | None] = []
        self._status = 200
        self._payload = b""

    def __call__(self) -> "FakeTelegram":
        return self

    def should_stop(self) -> bool:
        return len(self.requests) >= len(self.steps)

    def request(self, method, url, body, headers) -> None:
        if url.endswith("/answerCallbackQuery"):
            self.acks.append(json.loads(body))
            if self.ack_failure is not None:
                raise self.ack_failure
            self._status, self._payload = 200, b"{}"
            return
        self.requests.append(
            {
                "method": method,
                "url": url,
                "body": json.loads(body),
                "headers": headers,
            }
        )
        step = self.steps[len(self.requests) - 1]
        if callable(step):
            step = step()
        if isinstance(step, BaseException):
            raise step
        self._status, self._payload = step

    @property
    def status(self) -> int:
        return self._status

    def getresponse(self) -> "FakeTelegram":
        return self

    def read(self, amt: int | None = None) -> bytes:
        self.read_limits.append(amt)
        return self._payload

    def close(self) -> None:
        self.closed += 1


class Harness:
    """Anota qué caso de uso recibe cada actualización."""

    def __init__(
        self,
        *steps: object,
        step: ChatStep = ChatStep.ACTIVE,
        verdicts: list[RateVerdict] | None = None,
        last_update_id: int | None = None,
        failure: BaseException | None = None,
    ) -> None:
        self.telegram = FakeTelegram(*steps)
        self.sleeps: list[float] = []
        self.calls: list[tuple] = []
        self.saved: list[int] = []
        self.step = step
        self.verdicts = verdicts or []
        self.last_update_id = last_update_id
        self.failure = failure

    def action(self, name: str):
        def record(*args: object) -> None:
            self.calls.append((name, *args))
            if self.failure is not None and name == "answer_question":
                raise self.failure

        return record

    def actions(self) -> ChatActions:
        def check_rate(chat_id: int) -> RateVerdict:
            self.calls.append(("check_rate", chat_id))
            return self.verdicts.pop(0) if self.verdicts else RateVerdict.ACCEPT

        return ChatActions(
            check_rate=check_rate,
            find_step=lambda chat_id: self.step,
            start_registration=self.action("start_registration"),
            accept_data_consent=self.action("accept_data_consent"),
            accept_groq_consent=self.action("accept_groq_consent"),
            choose_area=self.action("choose_area"),
            choose_ages=self.action("choose_ages"),
            skip_key=self.action("skip_key"),
            save_key=self.action("save_key"),
            request_key_change=self.action("request_key_change"),
            reselect_provider=self.action("reselect_provider"),
            remove_key=self.action("remove_key"),
            restart_profile=self.action("restart_profile"),
            erase_data=self.action("erase_data"),
            export_data=self.action("export_data"),
            restrict_processing=self.action("restrict_processing"),
            resume_processing=self.action("resume_processing"),
            show_privacy=self.action("show_privacy"),
            show_configuration=self.action("show_configuration"),
            show_plan=self.action("show_plan"),
            add_to_plan=self.action("add_to_plan"),
            remove_from_plan=self.action("remove_from_plan"),
            clear_plan=self.action("clear_plan"),
            repeat_step=self.action("repeat_step"),
            answer_question=self.action("answer_question"),
            send_guide=self.action("send_guide"),
            find_last_update_id=lambda: self.last_update_id,
            save_last_update_id=self.saved.append,
            choose_provider=self.action("choose_provider"),
        )

    def run(self) -> None:
        run_telegram_updates(
            self.actions(),
            token=TOKEN,
            connection_factory=self.telegram,
            sleep=self.sleeps.append,
            should_stop=self.telegram.should_stop,
        )

    @property
    def effects(self) -> list[tuple]:
        return [call for call in self.calls if call[0] != "check_rate"]


def test_starts_at_offset_zero_without_a_saved_update_id() -> None:
    harness = Harness(ok())

    harness.run()

    assert harness.telegram.requests[0]["body"]["offset"] == 0


def test_resumes_after_the_saved_update_id() -> None:
    harness = Harness(ok(message(8, "repetida"), message(9, "nueva")), last_update_id=8)

    harness.run()

    assert harness.telegram.requests[0]["body"]["offset"] == 9
    assert harness.effects == [("answer_question", CHAT, "nueva")]
    assert harness.saved == [9]


def test_polls_with_long_polling_parameters() -> None:
    harness = Harness(ok())

    harness.run()

    poll = harness.telegram.requests[0]
    assert poll["method"] == "POST"
    assert poll["url"] == f"/bot{TOKEN}/getUpdates"
    assert poll["body"] == {
        "offset": 0,
        "timeout": 30,
        "allowed_updates": ["message", "callback_query"],
    }
    assert poll["headers"] == {"Content-Type": "application/json"}
    assert harness.telegram.closed == 1
    assert set(harness.telegram.read_limits) == {1024 * 1024}


def test_socket_timeout_is_longer_than_the_poll_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}

    class Recording:
        def __init__(self, host: str, *, timeout: float) -> None:
            captured.update(host=host, timeout=timeout)

    monkeypatch.setattr(telegram_updates, "HTTPSConnection", Recording)

    telegram_updates._open_telegram_connection()

    assert captured["host"] == "api.telegram.org"
    assert captured["timeout"] > 30


def test_offset_and_saved_id_advance_after_each_update() -> None:
    harness = Harness(ok(message(10, "uno"), message(12, "dos")), ok())

    harness.run()

    assert [call[2] for call in harness.effects] == ["uno", "dos"]
    assert harness.saved == [10, 12]
    assert harness.telegram.requests[1]["body"]["offset"] == 13


def test_updates_without_valid_id_are_skipped() -> None:
    update = {"message": {"chat": {"id": CHAT, "type": "private"}, "text": "sin id"}}
    harness = Harness(ok(update, message(4, "ok")))

    harness.run()

    assert harness.effects == [("answer_question", CHAT, "ok")]
    assert harness.saved == [4]


@pytest.mark.parametrize("kind", ["group", "supergroup", "channel"])
def test_only_private_chats_are_served(kind: str) -> None:
    harness = Harness(
        ok(
            message(1, "hola", chat=-1001, kind=kind),
            message(2, "/start", chat=-1001, kind=kind),
            callback(3, "consent_data", chat=-1001, kind=kind),
        )
    )

    harness.run()

    assert harness.calls == []
    assert harness.saved == [1, 2, 3]


@pytest.mark.parametrize(
    "update",
    [
        {"update_id": 5, "edited_message": {"chat": {"id": CHAT}, "text": "x"}},
        {"update_id": 5, "channel_post": {"chat": {"id": CHAT}, "text": "x"}},
        {"update_id": 5, "callback_query": {"id": "1"}},
        {"update_id": 5, "message": "no es un objeto"},
        {"update_id": 5, "message": {"text": "sin chat"}},
        {"update_id": 5, "message": {"chat": {"type": "private"}, "text": "sin id"}},
        {
            "update_id": 5,
            "message": {"chat": {"id": str(CHAT), "type": "private"}, "text": "x"},
        },
        {
            "update_id": 5,
            "message": {"chat": {"id": True, "type": "private"}, "text": "bool"},
        },
    ],
)
def test_invalid_updates_are_ignored_and_the_id_advances(update: dict) -> None:
    harness = Harness(ok(update))

    harness.run()

    assert harness.calls == []
    assert harness.saved == [5]


def test_new_chat_starts_the_registration_with_any_message() -> None:
    harness = Harness(
        ok(message(1, "hola"), message(2, None, sticker={"file_id": "x"})),
        step=ChatStep.NEW,
    )

    harness.run()

    assert harness.effects == [("start_registration", CHAT)] * 2


@pytest.mark.parametrize("step", list(ChatStep))
def test_borrar_and_privacidad_work_in_every_step(step: ChatStep) -> None:
    harness = Harness(
        ok(message(1, "/borrar"), message(2, "/privacidad@mi_bot")), step=step
    )

    harness.run()

    assert harness.effects == [("erase_data", CHAT), ("show_privacy", CHAT)]


@pytest.mark.parametrize("step", list(ChatStep))
def test_data_rights_commands_work_in_every_step(step: ChatStep) -> None:
    harness = Harness(
        ok(message(1, "/exportar"), message(2, "/limitar"), message(3, "/reanudar")),
        step=step,
    )

    harness.run()

    assert harness.effects == [
        ("export_data", CHAT),
        ("restrict_processing", CHAT),
        ("resume_processing", CHAT),
    ]


def test_pending_steps_take_their_answer_and_repeat_otherwise() -> None:
    cases = [
        (ChatStep.AWAITING_CONSENT, "hola", ("repeat_step", CHAT)),
        (ChatStep.AWAITING_AREA, "hola", ("repeat_step", CHAT)),
        (ChatStep.AWAITING_AGES, "3-5", ("choose_ages", CHAT, "3-5")),
        (ChatStep.AWAITING_KEY, "gsk_x", ("save_key", CHAT, 70, "gsk_x")),
        (ChatStep.AWAITING_NEW_KEY, "gsk_y", ("save_key", CHAT, 70, "gsk_y")),
        (ChatStep.AWAITING_AGES, "/perfil", ("repeat_step", CHAT)),
        (ChatStep.AWAITING_KEY, "/clave", ("repeat_step", CHAT)),
    ]
    for step, text, expected in cases:
        harness = Harness(ok(message(1, text)), step=step)

        harness.run()

        assert harness.effects == [expected], (step, text)
        assert not any(call[0] == "check_rate" for call in harness.calls)


def test_a_pending_step_with_a_non_text_message_gets_the_text_only_guide() -> None:
    harness = Harness(ok(message(1, None, photo=[{"file_id": "x"}])))
    harness.step = ChatStep.AWAITING_KEY

    harness.run()

    assert harness.effects == [("send_guide", CHAT, ChatGuide.TEXT_ONLY)]


def test_active_chat_commands_and_questions() -> None:
    harness = Harness(
        ok(
            message(1, "/clave"),
            message(2, "/perfil"),
            message(3, "/start"),
            message(4, "/help@family_bot"),
            message(5, "/configuracion"),
            message(6, "  ¿Qué hay mañana?  "),
        )
    )

    harness.run()

    assert harness.effects == [
        ("request_key_change", CHAT),
        ("restart_profile", CHAT),
        ("show_configuration", CHAT),
        ("answer_question", CHAT, "¿Qué hay mañana?"),
    ]


def test_long_question_gets_too_long_guide_and_exact_limit_is_answered() -> None:
    long_text = "a" * (MAX_QUESTION_LENGTH + 1)
    exact = "b" * MAX_QUESTION_LENGTH
    harness = Harness(ok(message(1, long_text), message(2, f"  {exact}  ")))

    harness.run()

    assert harness.effects == [
        ("send_guide", CHAT, ChatGuide.TOO_LONG),
        ("answer_question", CHAT, exact),
    ]


def test_plan_commands_and_natural_questions_are_routed_before_search() -> None:
    harness = Harness(
        ok(
            message(1, "/agenda"),
            message(2, "¿Qué hay en mi agenda?"),
            message(3, "¿Qué tengo en mi plan?"),
            message(4, "Vaciar mi agenda"),
        )
    )

    harness.run()

    assert harness.effects == [
        ("show_plan", CHAT),
        ("show_plan", CHAT),
        ("show_plan", CHAT),
        ("clear_plan", CHAT),
    ]


def test_non_text_message_gets_text_only_guide() -> None:
    update = {"update_id": 1, "message": {"chat": {"id": CHAT, "type": "private"}}}
    harness = Harness(ok(update, message(2, None, voice={"file_id": "x"})))

    harness.run()

    assert harness.effects == [("send_guide", CHAT, ChatGuide.TEXT_ONLY)] * 2


def test_rate_verdicts_warn_once_and_drop() -> None:
    harness = Harness(
        ok(message(1), message(2), message(3), callback(4)),
        verdicts=[
            RateVerdict.ACCEPT,
            RateVerdict.WARN,
            RateVerdict.DROP,
            RateVerdict.DROP,
        ],
    )

    harness.run()

    assert harness.effects == [
        ("answer_question", CHAT, "hola"),
        ("send_guide", CHAT, ChatGuide.RATE_LIMITED),
    ]
    assert [request["url"] for request in harness.telegram.requests] == [
        f"/bot{TOKEN}/getUpdates"
    ]


def test_configuration_and_plan_actions_do_not_consume_question_rate() -> None:
    harness = Harness(
        ok(
            message(1, "/configuracion"),
            message(2, "/clave"),
            callback(3, "provider:openai"),
            callback(4, "consent_llm"),
            callback(5, "plan:clear"),
            message(6, "¿Qué hay mañana?"),
        )
    )

    harness.run()

    assert [call for call in harness.calls if call[0] == "check_rate"] == [
        ("check_rate", CHAT)
    ]
    assert harness.effects[-1] == ("answer_question", CHAT, "¿Qué hay mañana?")


@pytest.mark.parametrize(
    "failure",
    [
        RemoteDisconnected("fallo"),
        (500, b"{}"),
        (200, b"no es json"),
        (200, json.dumps({"ok": False}).encode()),
        (200, json.dumps({"ok": True, "result": "x"}).encode()),
    ],
)
def test_transient_failures_back_off_and_retry(failure: object) -> None:
    harness = Harness(failure, ok())

    harness.run()

    assert harness.sleeps == [1.0]
    assert len(harness.telegram.requests) == 2


def test_backoff_is_capped_and_resets_after_success() -> None:
    boom = RemoteDisconnected("fallo")
    harness = Harness(*([boom] * 8), ok(), boom, ok())

    harness.run()

    assert harness.sleeps == [1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 60.0, 60.0, 1.0]


def test_conflict_waits_and_retries_without_dropping() -> None:
    harness = Harness((409, b"{}"), ok(message(3, "una vez")))

    harness.run()

    assert harness.sleeps == [5.0]
    assert harness.effects == [("answer_question", CHAT, "una vez")]
    assert harness.saved == [3]


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (json.dumps({"parameters": {"retry_after": 7}}).encode(), 7.0),
        (json.dumps({"parameters": {"retry_after": 500}}).encode(), 60.0),
        (b"{}", 1.0),
        (b"no es json", 1.0),
    ],
)
def test_rate_limit_response_uses_retry_after_with_cap(
    payload: bytes, expected: float
) -> None:
    harness = Harness((429, payload), ok())

    harness.run()

    assert harness.sleeps == [expected]


@pytest.mark.parametrize("status", [401, 404])
def test_rejected_token_raises(status: int) -> None:
    harness = Harness((status, b"{}"))

    with pytest.raises(TelegramTokenRejectedError):
        harness.run()


def test_errors_do_not_contain_token(capsys: pytest.CaptureFixture[str]) -> None:
    harness = Harness((401, b"{}"))

    with pytest.raises(TelegramTokenRejectedError) as error:
        harness.run()

    text = "".join(format_exception(error.value))
    assert TOKEN not in text + str(error.value)
    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err


def test_delivery_failure_keeps_polling_and_saves_the_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG")
    harness = Harness(
        ok(message(1, "uno"), message(2, "dos")), failure=MessageDeliveryError()
    )

    harness.run()

    assert [call[2] for call in harness.effects] == ["uno", "dos"]
    assert harness.saved == [1, 2]
    assert "uno" not in caplog.text and str(CHAT) not in caplog.text


def test_unexpected_failure_is_logged_without_data_and_does_not_stall(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG")
    harness = Harness(
        ok(message(1, "pregunta-privada"), message(2, "otra")),
        failure=RuntimeError(f"pregunta-privada {TOKEN} {CHAT}"),
    )

    harness.run()

    assert harness.saved == [1, 2]
    assert "event=update_failed" in caplog.text
    for private in ("pregunta-privada", TOKEN, str(CHAT)):
        assert private not in caplog.text


def test_stops_before_polling_when_asked() -> None:
    harness = Harness()

    run_telegram_updates(
        harness.actions(),
        token=TOKEN,
        connection_factory=harness.telegram,
        sleep=harness.sleeps.append,
        should_stop=lambda: True,
    )

    assert harness.telegram.requests == []


def test_callback_buttons_route_to_their_use_case_and_are_acknowledged() -> None:
    harness = Harness(
        ok(
            callback(1, "consent_data"),
            callback(2, "consent_groq"),
            callback(3, "skip_key"),
            callback(4, "remove_key"),
            callback(5, "area:Centro"),
            callback(6, "weekend_home"),
            callback(7, "provider:openai"),
            callback(8, "change_profile"),
            callback(9, "change_provider"),
        )
    )

    harness.run()

    assert harness.effects == [
        ("accept_data_consent", CHAT),
        ("accept_groq_consent", CHAT),
        ("skip_key", CHAT),
        ("remove_key", CHAT),
        ("choose_area", CHAT, "Centro"),
        ("answer_question", CHAT, "Este finde en mi zona"),
        ("choose_provider", CHAT, "openai"),
        ("restart_profile", CHAT),
        ("request_key_change", CHAT),
    ]
    assert harness.telegram.acks[0] == {"callback_query_id": "cb-1"}
    assert len(harness.telegram.acks) == 9


def test_all_provider_buttons_route_in_the_displayed_order() -> None:
    providers = ("openai", "gemini", "claude", "groq")
    harness = Harness(
        ok(
            *(
                callback(index, f"provider:{provider}")
                for index, provider in enumerate(providers, 1)
            )
        )
    )

    harness.run()

    assert harness.effects == [
        ("choose_provider", CHAT, provider) for provider in providers
    ]
    assert len(harness.telegram.acks) == 4


def test_change_provider_from_key_request_returns_to_provider_selection() -> None:
    harness = Harness(
        ok(callback(1, "change_provider")), step=ChatStep.AWAITING_NEW_KEY
    )

    harness.run()

    assert harness.effects == [("reselect_provider", CHAT)]


def test_plan_buttons_add_remove_and_clear() -> None:
    harness = Harness(
        ok(
            callback(1, "plan:add:abc123"),
            callback(2, "plan:remove:def456"),
            callback(3, "plan:clear"),
        )
    )

    harness.run()

    assert harness.effects == [
        ("add_to_plan", CHAT, "abc123"),
        ("remove_from_plan", CHAT, "def456"),
        ("clear_plan", CHAT),
    ]


def test_example_button_outside_the_active_step_repeats_the_pending_step() -> None:
    harness = Harness(ok(callback(1, "weekend_home")), step=ChatStep.AWAITING_AREA)

    harness.run()

    assert harness.effects == [("repeat_step", CHAT)]


@pytest.mark.parametrize("data", ["otra-cosa", 42, None])
def test_unknown_callback_data_gets_help(data: object) -> None:
    harness = Harness(ok(callback(1, data)))

    harness.run()

    assert harness.effects == [("send_guide", CHAT, ChatGuide.HELP)]


@pytest.mark.parametrize("query_id", [None, 5])
def test_callback_without_a_text_id_is_served_without_acknowledgement(
    query_id: object,
) -> None:
    harness = Harness(ok(callback(1, "weekend_home", query_id=query_id)))

    harness.run()

    assert harness.effects == [("answer_question", CHAT, "Este finde en mi zona")]
    assert harness.telegram.acks == []


def test_failed_acknowledgement_is_not_retried() -> None:
    harness = Harness(ok(callback(1, "weekend_home")))
    harness.telegram.ack_failure = RemoteDisconnected("fallo")

    harness.run()

    assert len(harness.telegram.acks) == 1
    assert harness.effects == [("answer_question", CHAT, "Este finde en mi zona")]
    assert harness.sleeps == []
