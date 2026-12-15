import base64
import threading
import time as clock_time
from datetime import date, datetime, time
from pathlib import Path
from types import SimpleNamespace

import pytest

from family_culture_bot import __main__ as root
from family_culture_bot.application.compose_chat_answer import ChatGuide
from family_culture_bot.application.find_chat_step import ChatStep
from family_culture_bot.infrastructure.sqlite.database import DatabaseError
from family_culture_bot.presentation.telegram.telegram_updates import (
    TelegramTokenRejectedError,
)

ROOT = Path(__file__).parent.parent
TOKEN = "987654:SECRET-token-value"
MASTER_KEY = base64.b64encode(bytes(range(32))).decode()
CONTACT = "responsable@example.org"
CHAT_ID = 424242
OTHER_CHAT_ID = 535353
FRIDAY = date(2026, 12, 11)
WAIT_SECONDS = 5.0
QUESTION = "¿Hay algo en Zona-Privada-Delta este jueves? pregunta-privada"


class Recorder:
    """Sustituye los adaptadores de red y anota cómo se construyen."""

    def __init__(self) -> None:
        self.built: list[str] = []
        self.sender_token: str | None = None
        self.schedule: dict | None = None
        self.updates: dict | None = None
        self.weekly: dict | None = None
        self.stop_at_schedule_start: bool | None = None
        self.updates_started = threading.Event()
        self.sent: list[tuple[int, object]] = []
        self.descriptions: list[tuple[str, str]] = []

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        recorder = self

        class FakeSource:
            def __init__(self) -> None:
                recorder.built.append("source")

        class FakeLibrariesSource:
            def __init__(self) -> None:
                recorder.built.append("libraries")

        class FakeSender:
            def __init__(self, token, *, sleep) -> None:
                recorder.built.append("sender")
                recorder.sender_token = token

            def send_message(self, chat_id, message) -> None:
                recorder.sent.append((chat_id, message))

            def delete_message(self, chat_id, message_id) -> None:
                recorder.sent.append((chat_id, ("deleted", message_id)))

            def publish_bot_description(self, description, short_description) -> None:
                recorder.descriptions.append((description, short_description))

        def fake_schedule(deliver, **kwargs) -> None:
            recorder.built.append("schedule")
            recorder.schedule = {"deliver": deliver, **kwargs}
            recorder.stop_at_schedule_start = kwargs["should_stop"]()
            # Termina cuando la recepción ya arrancó: así ambos hilos se ven.
            recorder.updates_started.wait(WAIT_SECONDS)

        def fake_updates(actions, **kwargs) -> None:
            recorder.built.append("updates")
            recorder.updates = {"actions": actions, **kwargs}
            recorder.updates_started.set()
            block_until_stop(kwargs["should_stop"])

        def fake_weekly(friday, **kwargs) -> None:
            recorder.weekly = {"friday": friday, **kwargs}

        monkeypatch.setattr(root, "MadridActivitySource", FakeSource)
        monkeypatch.setattr(root, "madrid_libraries_source", FakeLibrariesSource)
        monkeypatch.setattr(root, "TelegramMessageSender", FakeSender)
        monkeypatch.setattr(root, "run_weekly_schedule", fake_schedule)
        monkeypatch.setattr(root, "run_telegram_updates", fake_updates)
        monkeypatch.setattr(root, "send_weekly_to_families", fake_weekly)


def block_until_stop(should_stop) -> None:
    deadline = clock_time.monotonic() + WAIT_SECONDS
    while not should_stop() and clock_time.monotonic() < deadline:
        clock_time.sleep(0.005)


@pytest.fixture(autouse=True)
def repository_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    recorder = Recorder()
    recorder.install(monkeypatch)
    return recorder


def complete(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {
        "TELEGRAM_BOT_TOKEN": TOKEN,
        "LLM_KEY_MASTER_KEY": MASTER_KEY,
        "CONTROLLER_CONTACT": CONTACT,
        "DATABASE_PATH": str(tmp_path / "bot.db"),
        **extra,
    }


def test_main_wiring(recorder: Recorder, tmp_path: Path) -> None:
    code = root.main(complete(tmp_path, WEEKLY_SEND_TIME="08:15"))

    assert code == 0
    assert recorder.built.count("schedule") == 1
    assert recorder.sender_token == TOKEN
    assert len(recorder.descriptions) == 1
    assert "planes culturales para peques" in recorder.descriptions[0][0]
    schedule = recorder.schedule
    assert schedule["send_time"] == time(8, 15)
    assert recorder.stop_at_schedule_start is False
    assert isinstance(schedule["clock"](), datetime)
    assert schedule["clock"]().tzinfo is not None
    assert callable(schedule["sleep"])
    assert (tmp_path / "bot.db").exists()

    schedule["deliver"](FRIDAY)

    weekly = recorder.weekly
    assert weekly["friday"] == FRIDAY
    assert type(weekly["source"]).__name__ == "CombinedActivitySource"
    persisted = weekly["source"]._sources
    assert [type(inner).__name__ for inner in persisted] == [
        "PersistedActivitySource",
        "PersistedActivitySource",
    ]
    assert [type(inner._source).__name__ for inner in persisted] == [
        "FakeSource",
        "FakeLibrariesSource",
    ]
    assert type(weekly["sender"]).__name__ == "FakeSender"
    assert type(weekly["accounts"]).__name__ == "SqliteFamilyAccounts"
    assert type(weekly["log"]).__name__ == "SqliteDeliveryLog"
    assert weekly["profile_defaults"].nearby_areas == ()


def test_main_uses_the_default_send_time(recorder: Recorder, tmp_path: Path) -> None:
    assert root.main(complete(tmp_path)) == 0

    assert recorder.schedule["send_time"] == time(9, 0)


def test_main_reads_os_environ_by_default(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name, value in complete(tmp_path).items():
        monkeypatch.setenv(name, value)

    assert root.main() == 0
    assert recorder.schedule is not None


@pytest.mark.parametrize(
    "variable",
    ["TELEGRAM_BOT_TOKEN", "LLM_KEY_MASTER_KEY", "CONTROLLER_CONTACT", "DATABASE_PATH"],
)
@pytest.mark.parametrize("blank", [None, "  "])
def test_missing_variable_fails_closed_and_names_it(
    recorder: Recorder, tmp_path: Path, capsys, variable: str, blank: str | None
) -> None:
    environ = complete(tmp_path)
    if blank is None:
        del environ[variable]
    else:
        environ[variable] = blank

    assert root.main(environ) == 2

    captured = capsys.readouterr()
    assert variable in captured.err
    for secret in (TOKEN, MASTER_KEY, CONTACT):
        assert secret not in captured.err + captured.out
    assert recorder.built == []
    assert not (tmp_path / "bot.db").exists()


def test_empty_environment_names_every_variable(
    recorder: Recorder, capsys: pytest.CaptureFixture[str]
) -> None:
    assert root.main({}) == 2

    err = capsys.readouterr().err
    for variable in ("TELEGRAM_BOT_TOKEN", "LLM_KEY_MASTER_KEY", "DATABASE_PATH"):
        assert variable in err
    assert recorder.built == []


@pytest.mark.parametrize("value", ["9am", "24:00", "09:60", "9:00", "mañana"])
def test_invalid_send_time_names_variable(
    recorder: Recorder, tmp_path: Path, capsys, value: str
) -> None:
    code = root.main(complete(tmp_path, WEEKLY_SEND_TIME=value))

    captured = capsys.readouterr()
    assert code == 2
    assert "WEEKLY_SEND_TIME" in captured.err
    assert value not in captured.err
    assert TOKEN not in captured.err + captured.out
    assert recorder.built == []


@pytest.mark.parametrize("value", ["0", "-1", "abc", "2.5", "١٢"])
def test_invalid_max_users_names_variable(
    recorder: Recorder, tmp_path: Path, capsys, value: str
) -> None:
    assert root.main(complete(tmp_path, MAX_USERS=value)) == 2

    captured = capsys.readouterr()
    assert "MAX_USERS" in captured.err
    assert value not in captured.err
    assert recorder.built == []


@pytest.mark.parametrize("value", ["no-es-base64", "c2hvcnQ="])
def test_invalid_master_key_names_variable_without_its_value(
    recorder: Recorder, tmp_path: Path, capsys, value: str
) -> None:
    assert root.main(complete(tmp_path, LLM_KEY_MASTER_KEY=value)) == 2

    captured = capsys.readouterr()
    assert "LLM_KEY_MASTER_KEY" in captured.err
    assert value not in captured.err
    assert recorder.built == []


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ("areas.yml", "mapa de zonas"),
        ("profile_defaults.yml", "valores por defecto"),
        ("privacy_notice.yml", "información de protección de datos"),
        ("llm_prices.yml", "precios de los proveedores de IA"),
    ],
)
@pytest.mark.parametrize("document", [None, "a: [sin cerrar", "- lista\n"])
def test_invalid_configuration_file_exits_with_2(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    config: str,
    expected: str,
    document: str | None,
) -> None:
    folder = tmp_path / "config"
    folder.mkdir()
    for name in (
        "areas.yml",
        "profile_defaults.yml",
        "privacy_notice.yml",
        "llm_prices.yml",
    ):
        (folder / name).write_text(
            (ROOT / "config" / name).read_text(encoding="utf-8"), encoding="utf-8"
        )
    if document is None:
        (folder / config).unlink()
    else:
        (folder / config).write_text(document, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert root.main(complete(tmp_path)) == 2

    captured = capsys.readouterr()
    assert expected in captured.err
    assert str(tmp_path) not in captured.err
    assert "sin cerrar" not in captured.err
    assert recorder.built == []
    assert not (tmp_path / "bot.db").exists()


def test_missing_volume_exits_with_1_and_creates_no_database(
    recorder: Recorder, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "sin-volumen" / "bot.db"

    assert root.main(complete(tmp_path, DATABASE_PATH=str(missing))) == 1

    captured = capsys.readouterr()
    assert captured.err.strip()
    assert "sin-volumen" not in captured.err
    assert not missing.parent.exists()
    assert recorder.built == []


def test_database_failure_while_running_exits_with_1(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def failing_schedule(deliver, **kwargs):
        raise DatabaseError()

    monkeypatch.setattr(root, "run_weekly_schedule", failing_schedule)

    assert root.main(complete(tmp_path)) == 1
    assert TOKEN not in capsys.readouterr().err


class InterruptedMainWait(threading.Event):
    """Evento cuya espera lanza Ctrl+C en el hilo principal."""

    def wait(self, timeout: float | None = None) -> bool:
        if threading.current_thread() is threading.main_thread():
            raise KeyboardInterrupt
        return super().wait(timeout)


def test_keyboard_interrupt_stops_both_loops_and_exits_with_0(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    finished = threading.Event()
    stopped: list[bool] = []

    def waiting_schedule(deliver, **kwargs) -> None:
        recorder.schedule = kwargs
        block_until_stop(kwargs["should_stop"])
        stopped.append(kwargs["should_stop"]())
        finished.set()

    monkeypatch.setattr(root, "run_weekly_schedule", waiting_schedule)
    monkeypatch.setattr(
        root,
        "threading",
        SimpleNamespace(Event=InterruptedMainWait, Thread=threading.Thread),
    )

    assert root.main(complete(tmp_path)) == 0
    assert finished.wait(WAIT_SECONDS)
    assert stopped == [True]
    assert recorder.updates is not None
    block_until_stop(recorder.updates["should_stop"])
    assert recorder.updates["should_stop"]() is True


def test_both_loops_share_the_stop_signal(recorder: Recorder, tmp_path: Path) -> None:
    assert root.main(complete(tmp_path)) == 0

    assert recorder.schedule["sleep"].__name__ == "wait"
    assert recorder.updates["sleep"].__name__ == "wait"
    assert recorder.updates["token"] == TOKEN
    assert recorder.updates["should_stop"]() is True
    assert recorder.schedule["should_stop"]() is True


def test_actions_register_a_family_and_stop_at_the_cap(
    recorder: Recorder, tmp_path: Path
) -> None:
    assert root.main(complete(tmp_path, MAX_USERS="1")) == 0
    actions = recorder.updates["actions"]

    assert actions.find_step(CHAT_ID) is ChatStep.NEW
    actions.start_registration(CHAT_ID)
    actions.start_registration(OTHER_CHAT_ID)

    assert actions.find_step(CHAT_ID) is ChatStep.AWAITING_CONSENT
    assert actions.find_step(OTHER_CHAT_ID) is ChatStep.NEW
    assert [chat for chat, _ in recorder.sent] == [CHAT_ID, OTHER_CHAT_ID]
    assert "completo" in recorder.sent[1][1].plain_text
    assert CONTACT in recorder.sent[0][1].plain_text


def test_actions_complete_the_registration_and_erase_it(
    recorder: Recorder, tmp_path: Path
) -> None:
    assert root.main(complete(tmp_path)) == 0
    actions = recorder.updates["actions"]

    actions.start_registration(CHAT_ID)
    actions.accept_data_consent(CHAT_ID)
    actions.choose_area(CHAT_ID, "Centro")
    actions.choose_ages(CHAT_ID, "3-5")
    actions.skip_key(CHAT_ID)
    assert actions.find_step(CHAT_ID) is ChatStep.ACTIVE
    actions.erase_data(CHAT_ID)

    assert actions.find_step(CHAT_ID) is ChatStep.NEW
    assert actions.find_last_update_id() is None
    actions.save_last_update_id(7)
    assert actions.find_last_update_id() == 7


def test_actions_show_the_current_configuration_with_change_buttons(
    recorder: Recorder, tmp_path: Path
) -> None:
    assert root.main(complete(tmp_path)) == 0
    actions = recorder.updates["actions"]
    actions.start_registration(CHAT_ID)
    actions.accept_data_consent(CHAT_ID)
    actions.choose_area(CHAT_ID, "Centro")
    actions.choose_ages(CHAT_ID, "3-5")
    actions.skip_key(CHAT_ID)

    actions.show_configuration(CHAT_ID)

    message = recorder.sent[-1][1]
    assert "Distrito: Centro" in message.plain_text
    assert "Edad: 3-5" in message.plain_text
    assert [button.key for button in message.buttons] == [
        "change_profile",
        "change_provider",
    ]


def test_actions_answer_with_the_family_profile(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[dict] = []

    def fake_answer(chat_id, question, **kwargs):
        calls.append({"chat_id": chat_id, "question": question, **kwargs})

    monkeypatch.setattr(root, "answer_family_question", fake_answer)
    assert root.main(complete(tmp_path)) == 0
    actions = recorder.updates["actions"]

    actions.answer_question(CHAT_ID, QUESTION)
    actions.send_guide(CHAT_ID, ChatGuide.HELP)

    (call,) = calls
    assert (call["chat_id"], call["question"]) == (CHAT_ID, QUESTION)
    assert call["today"] == datetime.now(root._MADRID).date()
    assert type(call["interpreter_factory"]).__name__ == (
        "ProviderQueryInterpreterFactory"
    )
    assert recorder.sent[0][1].plain_text.startswith("💡 Cómo preguntar")


def test_provider_models_come_from_the_environment(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    built: list[dict[str, object]] = []

    class FakeFactory:
        def __init__(self, **kwargs) -> None:
            built.append(kwargs)

    monkeypatch.setattr(root, "ProviderQueryInterpreterFactory", FakeFactory)

    assert (
        root.main(
            complete(
                tmp_path,
                GROQ_MODEL=" groq-x ",
                OPENAI_MODEL=" openai-x ",
                CLAUDE_MODEL=" claude-x ",
                GEMINI_MODEL=" gemini-x ",
            )
        )
        == 0
    )
    assert root.main(complete(tmp_path)) == 0

    assert built[0] | {"area_map": None, "usage_recorder": None} == {
        "groq_model": "groq-x",
        "openai_model": "openai-x",
        "claude_model": "claude-x",
        "gemini_model": "gemini-x",
        "area_map": None,
        "usage_recorder": None,
    }
    assert built[1]["groq_model"] == "openai/gpt-oss-20b"
    assert built[1]["openai_model"] == "gpt-4o-mini"
    assert built[1]["claude_model"] == "claude-3-5-haiku-20241022"
    assert built[1]["gemini_model"] == "gemini-2.0-flash-001"


def blocking_schedule(deliver, **kwargs) -> None:
    block_until_stop(kwargs["should_stop"])


def test_rejected_token_exits_with_2(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def rejected(actions, **kwargs) -> None:
        raise TelegramTokenRejectedError

    monkeypatch.setattr(root, "run_telegram_updates", rejected)
    monkeypatch.setattr(root, "run_weekly_schedule", blocking_schedule)

    assert root.main(complete(tmp_path)) == 2

    captured = capsys.readouterr()
    assert "TELEGRAM_BOT_TOKEN" in captured.err
    assert TOKEN not in captured.err + captured.out


@pytest.mark.parametrize("failing", ["updates", "schedule"])
def test_unexpected_thread_failure_exits_with_1(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    failing: str,
) -> None:
    detail = f"detalle-privado {QUESTION} {TOKEN} {MASTER_KEY}"

    def broken(*args, **kwargs) -> None:
        raise RuntimeError(detail)

    def blocking_updates(*args, **kwargs) -> None:
        block_until_stop(kwargs["should_stop"])

    if failing == "updates":
        monkeypatch.setattr(root, "run_telegram_updates", broken)
        monkeypatch.setattr(root, "run_weekly_schedule", blocking_schedule)
    else:
        monkeypatch.setattr(root, "run_telegram_updates", blocking_updates)
        monkeypatch.setattr(root, "run_weekly_schedule", broken)

    assert root.main(complete(tmp_path)) == 1

    captured = capsys.readouterr()
    assert captured.err.strip()
    for private in ("detalle-privado", QUESTION, TOKEN, MASTER_KEY):
        assert private not in captured.err + captured.out


def test_main_does_not_emit_question_token_or_master_key(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def failing_answer(chat_id, question, **kwargs):
        raise RuntimeError(f"{question} {TOKEN} {MASTER_KEY}")

    def asking_updates(actions, **kwargs) -> None:
        actions.answer_question(CHAT_ID, QUESTION)

    monkeypatch.setattr(root, "answer_family_question", failing_answer)
    monkeypatch.setattr(root, "run_telegram_updates", asking_updates)
    monkeypatch.setattr(root, "run_weekly_schedule", blocking_schedule)
    caplog.set_level("DEBUG")

    code = root.main(complete(tmp_path))

    captured = capsys.readouterr()
    written = "".join(
        path.read_bytes().decode("utf-8", "replace")
        for path in tmp_path.rglob("*")
        if path.is_file()
    )
    assert code == 1
    for private in ("pregunta-privada", "Zona-Privada-Delta", TOKEN, MASTER_KEY):
        assert private not in captured.out
        assert private not in captured.err
        assert private not in caplog.text
        assert private not in written


def capture_factory(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    built: list[dict[str, object]] = []

    class FakeFactory:
        def __init__(self, **kwargs) -> None:
            built.append(kwargs)

    monkeypatch.setattr(root, "ProviderQueryInterpreterFactory", FakeFactory)
    return built


def test_usage_reaches_local_log_and_langfuse_when_configured(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import sqlite3

    from family_culture_bot.application.llm_usage_recorder import LlmUsage
    from family_culture_bot.domain.llm_provider import LlmProvider

    seen: list[LlmUsage] = []

    class FakeLangfuse:
        def __init__(self, *credentials: str) -> None:
            seen.append(credentials)  # type: ignore[arg-type]

        def record_llm_usage(self, usage: LlmUsage) -> None:
            seen.append(usage)

    monkeypatch.setattr(root, "LangfuseUsageRecorder", FakeLangfuse)
    built = capture_factory(monkeypatch)
    langfuse = {
        "LANGFUSE_PUBLIC_KEY": "pk",
        "LANGFUSE_SECRET_KEY": "sk",
        "LANGFUSE_BASE_URL": "https://langfuse.example",
    }

    assert root.main(complete(tmp_path, **langfuse)) == 0

    usage = LlmUsage(LlmProvider.OPENAI, "gpt-4o-mini", 10, 5, 100, True)
    built[0]["usage_recorder"].record_llm_usage(usage)
    assert usage in seen
    with sqlite3.connect(tmp_path / "bot.db") as connection:
        assert connection.execute("SELECT calls FROM llm_usage_daily").fetchall() == [
            (1,)
        ]


def test_usage_reaches_only_the_local_log_without_langfuse(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import sqlite3

    from family_culture_bot.application.llm_usage_recorder import LlmUsage
    from family_culture_bot.domain.llm_provider import LlmProvider

    built = capture_factory(monkeypatch)

    assert root.main(complete(tmp_path)) == 0

    group = built[0]["usage_recorder"]
    assert len(group._recorders) == 1
    group.record_llm_usage(LlmUsage(LlmProvider.GROQ, "m", None, None, 7, True))
    with sqlite3.connect(tmp_path / "bot.db") as connection:
        assert connection.execute(
            "SELECT provider, calls, calls_without_cost FROM llm_usage_daily"
        ).fetchall() == [("groq", 1, 1)]
