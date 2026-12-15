"""Punto de entrada de Family Culture Bot y raíz de composición."""

import logging
import os
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

from family_culture_bot.application.accept_data_consent import accept_data_consent
from family_culture_bot.application.accept_llm_consent import accept_llm_consent
from family_culture_bot.application.answer_family_question import (
    answer_family_question,
)
from family_culture_bot.application.block_family_data import block_family_data
from family_culture_bot.application.change_plan import (
    add_activity_to_plan,
    clear_plan,
    remove_activity_from_plan,
)
from family_culture_bot.application.check_message_rate import check_message_rate
from family_culture_bot.application.choose_child_ages import choose_child_ages
from family_culture_bot.application.choose_home_area import choose_home_area
from family_culture_bot.application.choose_llm_provider import choose_llm_provider
from family_culture_bot.application.combine_activity_sources import (
    CombinedActivitySource,
)
from family_culture_bot.application.export_family_data import export_family_data
from family_culture_bot.application.find_chat_step import find_chat_step
from family_culture_bot.application.find_family_data import find_family_data
from family_culture_bot.application.find_last_update_id import find_last_update_id
from family_culture_bot.application.find_llm_usage_summary import (
    find_llm_usage_retention_days,
    find_llm_usage_summary,
)
from family_culture_bot.application.llm_usage_recorder import (
    LlmUsageRecorder,
    LlmUsageRecorderGroup,
)
from family_culture_bot.application.persist_activity_catalog import (
    PersistedActivitySource,
)
from family_culture_bot.application.privacy_notice import find_privacy_notice
from family_culture_bot.application.profile_defaults import find_profile_defaults
from family_culture_bot.application.publish_bot_description import (
    publish_bot_description,
)
from family_culture_bot.application.remove_llm_key import remove_llm_key
from family_culture_bot.application.request_llm_key_change import (
    request_llm_key_change,
)
from family_culture_bot.application.reselect_llm_provider import reselect_llm_provider
from family_culture_bot.application.restart_family_profile import (
    restart_family_profile,
)
from family_culture_bot.application.restrict_family_processing import (
    restrict_family_processing,
    resume_family_processing,
)
from family_culture_bot.application.save_last_update_id import save_last_update_id
from family_culture_bot.application.save_llm_key import save_llm_key
from family_culture_bot.application.send_chat_guide import send_chat_guide
from family_culture_bot.application.send_pending_registration_step import (
    send_pending_registration_step,
)
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.application.send_weekly_to_families import (
    send_weekly_to_families,
)
from family_culture_bot.application.show_family_configuration import (
    show_family_configuration,
)
from family_culture_bot.application.show_plan import show_plan
from family_culture_bot.application.skip_llm_key import skip_llm_key
from family_culture_bot.application.start_family_registration import (
    start_family_registration,
)
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.infrastructure.anthropic.claude_query_interpreter import (
    DEFAULT_CLAUDE_MODEL,
)
from family_culture_bot.infrastructure.crypto.aes_gcm_llm_key_cipher import (
    AesGcmLlmKeyCipher,
    MasterKeyError,
)
from family_culture_bot.infrastructure.gemini.gemini_query_interpreter import (
    DEFAULT_GEMINI_MODEL,
)
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
)
from family_culture_bot.infrastructure.langfuse.langfuse_usage_recorder import (
    LangfuseUsageRecorder,
)
from family_culture_bot.infrastructure.llm.provider_query_interpreter_factory import (
    ProviderQueryInterpreterFactory,
)
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    DEFAULT_OPENAI_MODEL,
)
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)
from family_culture_bot.infrastructure.profiles.yaml_llm_price_reader import (
    YamlLlmPriceReader,
)
from family_culture_bot.infrastructure.profiles.yaml_privacy_notice_reader import (
    YamlPrivacyNoticeReader,
)
from family_culture_bot.infrastructure.profiles.yaml_profile_defaults_reader import (
    YamlProfileDefaultsReader,
)
from family_culture_bot.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
    madrid_libraries_source,
)
from family_culture_bot.infrastructure.sqlite.activity_catalog import (
    SqliteActivityCatalog,
)
from family_culture_bot.infrastructure.sqlite.database import (
    DatabaseError,
    SqliteDatabase,
)
from family_culture_bot.infrastructure.sqlite.delivery_log import SqliteDeliveryLog
from family_culture_bot.infrastructure.sqlite.family_accounts import (
    SqliteFamilyAccounts,
)
from family_culture_bot.infrastructure.sqlite.llm_usage_log import SqliteLlmUsageLog
from family_culture_bot.infrastructure.sqlite.planned_activities import (
    SqlitePlannedActivities,
)
from family_culture_bot.infrastructure.telegram.telegram_message_sender import (
    TelegramMessageSender,
)
from family_culture_bot.presentation.cli.llm_usage_summary import (
    format_llm_usage_summary,
    parse_llm_usage_days,
)
from family_culture_bot.presentation.schedule.weekly_schedule import (
    ScheduleConfigError,
    parse_send_time,
    run_weekly_schedule,
)
from family_culture_bot.presentation.telegram.telegram_updates import (
    ChatActions,
    TelegramTokenRejectedError,
    run_telegram_updates,
)

_TOKEN = "TELEGRAM_BOT_TOKEN"
_MASTER_KEY = "LLM_KEY_MASTER_KEY"
_CONTROLLER_CONTACT = "CONTROLLER_CONTACT"
_DATABASE_PATH = "DATABASE_PATH"
_MAX_USERS = "MAX_USERS"
_SEND_TIME = "WEEKLY_SEND_TIME"
_GROQ_MODEL = "GROQ_MODEL"
_OPENAI_MODEL = "OPENAI_MODEL"
_CLAUDE_MODEL = "CLAUDE_MODEL"
_GEMINI_MODEL = "GEMINI_MODEL"
_LANGFUSE_PUBLIC_KEY = "LANGFUSE_PUBLIC_KEY"
_LANGFUSE_SECRET_KEY = "LANGFUSE_SECRET_KEY"
_LANGFUSE_BASE_URL = "LANGFUSE_BASE_URL"
_LANGFUSE = (_LANGFUSE_PUBLIC_KEY, _LANGFUSE_SECRET_KEY, _LANGFUSE_BASE_URL)
_LLM_USAGE_COMMAND = "llm-usage"
_LLM_USAGE_USAGE = (
    f"Uso: python -m family_culture_bot [{_LLM_USAGE_COMMAND} [--days N]]"
)
_REQUIRED = (_TOKEN, _MASTER_KEY, _CONTROLLER_CONTACT, _DATABASE_PATH)
_DEFAULT_SEND_TIME = "09:00"
_DEFAULT_MAX_USERS = 4
_CONFIG_ERROR_EXIT = 2
_FAILURE_EXIT = 1
_MADRID = ZoneInfo("Europe/Madrid")
_UNEXPECTED_FAILURE = "El proceso se detiene por un fallo inesperado."
_TOKEN_REJECTED = f"Telegram ha rechazado el valor de {_TOKEN}."
_STOP_POLL_SECONDS = 1.0


def _fail(message: str, code: int) -> int:
    print(message, file=sys.stderr)
    return code


def _read_variable(environ: Mapping[str, str], name: str) -> str:
    return environ.get(name, "").strip()


def _build_usage_recorder(
    environ: Mapping[str, str],
) -> LangfuseUsageRecorder | None:
    """Langfuse es opcional: sin ninguna variable no se registra el consumo."""
    values = [_read_variable(environ, name) for name in _LANGFUSE]
    if not any(values):
        return None
    missing = [name for name, value in zip(_LANGFUSE, values, strict=True) if not value]
    if missing:
        raise ValueError(f"Falta la variable de entorno {', '.join(missing)}.")
    return LangfuseUsageRecorder(*values)


def _parse_max_users(text: str) -> int | None:
    if not text:
        return _DEFAULT_MAX_USERS
    if not (text.isascii() and text.isdigit()) or int(text) < 1:
        return None
    return int(text)


def _show_llm_usage(environ: Mapping[str, str], args: Sequence[str]) -> int:
    """Imprime el resumen de consumo de IA; solo necesita la base de datos."""
    days = parse_llm_usage_days(args, find_llm_usage_retention_days())
    if days is None:
        return _fail(_LLM_USAGE_USAGE, _CONFIG_ERROR_EXIT)
    if not _read_variable(environ, _DATABASE_PATH):
        return _fail(
            f"Falta la variable de entorno {_DATABASE_PATH}.", _CONFIG_ERROR_EXIT
        )
    try:
        database = SqliteDatabase(Path(_read_variable(environ, _DATABASE_PATH)))
        rows = find_llm_usage_summary(
            log=SqliteLlmUsageLog(database, {}, now=lambda: datetime.now(_MADRID)),
            today=datetime.now(_MADRID).date(),
            days=days,
        )
    except DatabaseError as error:
        return _fail(str(error), _FAILURE_EXIT)
    print(format_llm_usage_summary(rows, days))
    return 0


def main(environ: Mapping[str, str] | None = None, argv: Sequence[str] = ()) -> int:
    """Arranca el programador semanal y el long polling para varias familias."""
    environ = os.environ if environ is None else environ
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    if argv:
        if argv[0] != _LLM_USAGE_COMMAND:
            return _fail(_LLM_USAGE_USAGE, _CONFIG_ERROR_EXIT)
        return _show_llm_usage(environ, argv[1:])
    missing = [name for name in _REQUIRED if not _read_variable(environ, name)]
    if missing:
        return _fail(
            f"Falta la variable de entorno {', '.join(missing)}."
            if len(missing) == 1
            else f"Faltan las variables de entorno {', '.join(missing)}.",
            _CONFIG_ERROR_EXIT,
        )
    token = _read_variable(environ, _TOKEN)
    max_users = _parse_max_users(_read_variable(environ, _MAX_USERS))
    if max_users is None:
        return _fail(
            f"La variable de entorno {_MAX_USERS} debe ser un entero positivo.",
            _CONFIG_ERROR_EXIT,
        )
    try:
        send_time = parse_send_time(
            _read_variable(environ, _SEND_TIME) or _DEFAULT_SEND_TIME
        )
    except ScheduleConfigError:
        return _fail(
            f"La variable de entorno {_SEND_TIME} debe tener el formato HH:MM.",
            _CONFIG_ERROR_EXIT,
        )
    try:
        cipher = AesGcmLlmKeyCipher(_read_variable(environ, _MASTER_KEY))
    except MasterKeyError:
        return _fail(
            f"La variable de entorno {_MASTER_KEY} debe ser una clave de 32 bytes "
            "en base64.",
            _CONFIG_ERROR_EXIT,
        )
    try:
        usage_recorder = _build_usage_recorder(environ)
    except ValueError as error:
        return _fail(str(error), _CONFIG_ERROR_EXIT)
    try:
        area_map = YamlAreaMapReader().find_area_map()
        profile_defaults = find_profile_defaults(YamlProfileDefaultsReader())
        notice = find_privacy_notice(
            YamlPrivacyNoticeReader(_read_variable(environ, _CONTROLLER_CONTACT))
        )
        llm_prices = YamlLlmPriceReader().find_llm_prices()
    except DomainError as error:
        return _fail(str(error), _CONFIG_ERROR_EXIT)

    try:
        database = SqliteDatabase(Path(_read_variable(environ, _DATABASE_PATH)))
    except DatabaseError as error:
        return _fail(str(error), _FAILURE_EXIT)
    llm_usage_log = SqliteLlmUsageLog(
        database, llm_prices, now=lambda: datetime.now(_MADRID)
    )
    recorders: list[LlmUsageRecorder] = [llm_usage_log]
    if usage_recorder is not None:
        recorders.append(usage_recorder)
    accounts = SqliteFamilyAccounts(database)
    log = SqliteDeliveryLog(database)
    plans = SqlitePlannedActivities(database)
    catalog = SqliteActivityCatalog(database)

    def today() -> date:
        return datetime.now(_MADRID).date()

    source = CombinedActivitySource(
        (
            PersistedActivitySource(
                MadridActivitySource(),
                catalog,
                source_key="madrid_agenda",
                today=today,
            ),
            PersistedActivitySource(
                madrid_libraries_source(),
                catalog,
                source_key="madrid_libraries",
                today=today,
            ),
        )
    )
    sender = TelegramMessageSender(token, sleep=time.sleep)
    try:
        publish_bot_description(sender)
    except MessageDeliveryError:
        return _fail(_UNEXPECTED_FAILURE, _FAILURE_EXIT)
    interpreter_factory = ProviderQueryInterpreterFactory(
        groq_model=_read_variable(environ, _GROQ_MODEL) or DEFAULT_GROQ_MODEL,
        openai_model=_read_variable(environ, _OPENAI_MODEL) or DEFAULT_OPENAI_MODEL,
        claude_model=_read_variable(environ, _CLAUDE_MODEL) or DEFAULT_CLAUDE_MODEL,
        gemini_model=_read_variable(environ, _GEMINI_MODEL) or DEFAULT_GEMINI_MODEL,
        area_map=area_map,
        usage_recorder=LlmUsageRecorderGroup(tuple(recorders)),
    )

    failures: list[BaseException] = []
    stop = threading.Event()

    def run_guarded(work: Callable[[], None]) -> Callable[[], None]:
        def guarded() -> None:
            try:
                work()
            except BaseException as error:  # noqa: BLE001
                failures.append(error)
            finally:
                stop.set()

        return guarded

    def wait(seconds: float) -> None:
        stop.wait(seconds)

    def now() -> datetime:
        return datetime.now(_MADRID)

    step_context = {
        "accounts": accounts,
        "notice": notice,
        "area_map": area_map,
        "sender": sender,
    }
    actions = ChatActions(
        check_rate=lambda chat_id: check_message_rate(
            chat_id, accounts=accounts, now=now()
        ),
        find_step=lambda chat_id: find_chat_step(chat_id, accounts=accounts),
        start_registration=lambda chat_id: start_family_registration(
            chat_id, max_users=max_users, today=now().date(), **step_context
        ),
        accept_data_consent=lambda chat_id: accept_data_consent(
            chat_id, at=now(), **step_context
        ),
        accept_groq_consent=lambda chat_id: accept_llm_consent(
            chat_id, at=now(), **step_context
        ),
        choose_provider=lambda chat_id, provider: choose_llm_provider(
            chat_id, provider, **step_context
        ),
        choose_area=lambda chat_id, area: choose_home_area(
            chat_id, area, **step_context
        ),
        choose_ages=lambda chat_id, text: choose_child_ages(
            chat_id, text, **step_context
        ),
        skip_key=lambda chat_id: skip_llm_key(chat_id, **step_context),
        save_key=lambda chat_id, message_id, text: save_llm_key(
            chat_id,
            message_id,
            text,
            cipher=cipher,
            today=now().date(),
            **step_context,
        ),
        request_key_change=lambda chat_id: request_llm_key_change(
            chat_id, **step_context
        ),
        reselect_provider=lambda chat_id: reselect_llm_provider(
            chat_id, **step_context
        ),
        remove_key=lambda chat_id: remove_llm_key(
            chat_id, today=now().date(), **step_context
        ),
        restart_profile=lambda chat_id: restart_family_profile(
            chat_id, today=now().date(), **step_context
        ),
        erase_data=lambda chat_id: block_family_data(
            chat_id, accounts=accounts, sender=sender, today=now().date()
        ),
        export_data=lambda chat_id: export_family_data(
            chat_id, accounts=accounts, plans=plans, log=log, sender=sender
        ),
        restrict_processing=lambda chat_id: restrict_family_processing(
            chat_id, accounts=accounts, sender=sender
        ),
        resume_processing=lambda chat_id: resume_family_processing(
            chat_id, accounts=accounts, sender=sender
        ),
        show_privacy=lambda chat_id: find_family_data(
            chat_id, accounts=accounts, log=log, notice=notice, sender=sender
        ),
        show_configuration=lambda chat_id: show_family_configuration(
            chat_id, accounts=accounts, sender=sender
        ),
        show_plan=lambda chat_id: show_plan(chat_id, plans=plans, sender=sender),
        add_to_plan=lambda chat_id, reference: add_activity_to_plan(
            chat_id,
            reference,
            source=source,
            plans=plans,
            sender=sender,
        ),
        remove_from_plan=lambda chat_id, reference: remove_activity_from_plan(
            chat_id, reference, plans=plans, sender=sender
        ),
        clear_plan=lambda chat_id: clear_plan(chat_id, plans=plans, sender=sender),
        repeat_step=lambda chat_id: _repeat_pending_step(chat_id, **step_context),
        answer_question=lambda chat_id, question: answer_family_question(
            chat_id,
            question,
            accounts=accounts,
            cipher=cipher,
            interpreter_factory=interpreter_factory,
            source=source,
            sender=sender,
            profile_defaults=profile_defaults,
            today=now().date(),
        ),
        send_guide=lambda chat_id, guide: send_chat_guide(
            guide, chat_id=chat_id, sender=sender
        ),
        find_last_update_id=partial(find_last_update_id, accounts=accounts),
        save_last_update_id=lambda update_id: save_last_update_id(
            update_id, accounts=accounts
        ),
    )

    def run_schedule() -> None:
        run_weekly_schedule(
            lambda friday: send_weekly_to_families(
                friday,
                accounts=accounts,
                source=source,
                sender=sender,
                log=log,
                profile_defaults=profile_defaults,
            ),
            send_time=send_time,
            clock=lambda: datetime.now().astimezone(),
            sleep=wait,
            should_stop=stop.is_set,
        )

    def run_updates() -> None:
        run_telegram_updates(actions, token=token, sleep=wait, should_stop=stop.is_set)

    threads = [
        threading.Thread(target=run_guarded(run_schedule), daemon=True),
        threading.Thread(target=run_guarded(run_updates), daemon=True),
    ]
    for thread in threads:
        thread.start()
    try:
        while not stop.wait(_STOP_POLL_SECONDS):
            pass
    except KeyboardInterrupt:
        stop.set()
        return 0
    return _exit_code(failures)


def _repeat_pending_step(chat_id: int, **context) -> None:
    account = context["accounts"].find_family_account(chat_id)
    if account is not None:
        send_pending_registration_step(account, **context)


def _exit_code(failures: list[BaseException]) -> int:
    if not failures:
        return 0
    error = failures[0]
    if isinstance(error, DatabaseError):
        return _fail(str(error), _FAILURE_EXIT)
    if isinstance(error, TelegramTokenRejectedError):
        return _fail(_TOKEN_REJECTED, _CONFIG_ERROR_EXIT)
    return _fail(_UNEXPECTED_FAILURE, _FAILURE_EXIT)


if __name__ == "__main__":
    raise SystemExit(main(argv=sys.argv[1:]))
