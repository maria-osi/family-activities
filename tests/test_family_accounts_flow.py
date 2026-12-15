import base64
import hashlib
import json
import logging
import sqlite3
from dataclasses import replace
from datetime import date, datetime, time
from importlib import resources

import pytest

from family_culture_bot.application.accept_data_consent import accept_data_consent
from family_culture_bot.application.accept_groq_consent import accept_groq_consent
from family_culture_bot.application.advise_activity_question import ActivityAdvice
from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.application.answer_family_question import answer_family_question
from family_culture_bot.application.block_family_data import block_family_data
from family_culture_bot.application.choose_child_ages import choose_child_ages
from family_culture_bot.application.choose_home_area import choose_home_area
from family_culture_bot.application.choose_llm_provider import choose_llm_provider
from family_culture_bot.application.family_accounts import SealedLlmKey
from family_culture_bot.application.find_chat_step import ChatStep, find_chat_step
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_culture_bot.application.llm_key_cipher import LlmKeyUnreadableError
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.profile_defaults import ProfileDefaults
from family_culture_bot.application.request_llm_key_change import (
    request_llm_key_change,
)
from family_culture_bot.application.reselect_llm_provider import reselect_llm_provider
from family_culture_bot.application.restart_family_profile import (
    restart_family_profile,
)
from family_culture_bot.application.rich_message import RichMessage
from family_culture_bot.application.save_llm_key import save_llm_key
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.application.send_weekly_to_families import (
    send_weekly_to_families,
)
from family_culture_bot.application.skip_llm_key import skip_llm_key
from family_culture_bot.application.start_family_registration import (
    RegistrationStart,
    start_family_registration,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import FamilyAccount, FamilyState
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.retention import find_blocked_data_cutoff
from family_culture_bot.infrastructure.crypto.aes_gcm_llm_key_cipher import (
    AesGcmLlmKeyCipher,
)
from family_culture_bot.infrastructure.profiles.yaml_privacy_notice_reader import (
    YamlPrivacyNoticeReader,
)
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase
from family_culture_bot.infrastructure.sqlite.delivery_log import SqliteDeliveryLog
from family_culture_bot.infrastructure.sqlite.family_accounts import (
    SqliteFamilyAccounts,
)

CHAT = 1001
OTHER = 2002
TODAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 11, 9, 0)
SECRET = "gsk_clave_ficticia_0123456789"
MASTER = base64.b64encode(bytes(range(32))).decode("ascii")
NOTICE = PrivacyNotice("v1", "basico", "groq")
MULTI_NOTICE = PrivacyNotice(
    "v1",
    "basico",
    "aviso-groq",
    "aviso-openai",
    "aviso-claude",
    "aviso-gemini",
)
AREAS = AreaMap({"Centro": ("Sol",), "Retiro": ()})
DEFAULTS = ProfileDefaults()


def test_shipped_provider_notices_are_short_and_friendly() -> None:
    notice = YamlPrivacyNoticeReader("responsable@example.org").find_privacy_notice()

    for provider in LlmProvider:
        text = notice.for_provider(provider)
        assert "🤖" in text and "🔐" in text
        assert "texto de las preguntas" in text
        assert "sin añadir datos personales" in text
        assert "clave cifrada" in text
        assert "DPA" not in text and "cuenta comercial" not in text


class Sender:
    def __init__(self, *, fail_for: int | None = None) -> None:
        self.sent: list[tuple[int, RichMessage]] = []
        self.deleted: list[tuple[int, int]] = []
        self.fail_for = fail_for

    def send_message(self, chat_id: int, message: RichMessage) -> None:
        if chat_id == self.fail_for:
            raise MessageDeliveryError()
        self.sent.append((chat_id, message))

    def delete_message(self, chat_id: int, message_id: int) -> None:
        self.deleted.append((chat_id, message_id))

    def texts(self) -> str:
        return "\n".join(m.plain_text for _, m in self.sent)


class Source:
    def find_cultural_activities(self) -> ActivitySearchResult:
        card = CulturalActivitySummary(
            title="Taller ficticio",
            venue="Centro cultural de ejemplo",
            area="Centro",
            start_date=TODAY,
            start_time=time(10),
            source="Ayuntamiento de Madrid",
            source_url="https://www.madrid.es/taller",
        )
        return ActivitySearchResult((card,), 0)


class Interpreter:
    def interpret_activity_question(self, question, *, today, home_area):
        return InterpretedActivityQuestion(TODAY, TODAY, None)


class Factory:
    def __init__(self) -> None:
        self.keys: list[str | None] = []

    def create_query_interpreter(self, provider, llm_key=None):
        self.keys.append(llm_key if llm_key is not None else provider)
        return Interpreter()


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "bot.db"


@pytest.fixture
def accounts(db_path):
    return SqliteFamilyAccounts(SqliteDatabase(db_path))


@pytest.fixture
def cipher():
    return AesGcmLlmKeyCipher(MASTER)


def rows(db_path, query):
    connection = sqlite3.connect(db_path)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def common(accounts, sender):
    return {"accounts": accounts, "notice": NOTICE, "area_map": AREAS, "sender": sender}


def register(accounts, sender, chat=CHAT, *, key_ready=True):
    start_family_registration(
        chat, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(chat, at=NOW, **common(accounts, sender))
    choose_home_area(chat, "Centro", **common(accounts, sender))
    choose_child_ages(chat, "3-5", **common(accounts, sender))
    choose_llm_provider(chat, "groq", **common(accounts, sender))
    if key_ready:
        accept_groq_consent(chat, at=NOW, **common(accounts, sender))


def save_key(accounts, cipher, sender, chat=CHAT, text=SECRET):
    save_llm_key(chat, 77, text, cipher=cipher, today=TODAY, **common(accounts, sender))


# Escenario 6
def test_sealed_key_opens_only_for_its_chat(cipher):
    sealed = cipher.seal_llm_key(CHAT, SECRET)

    assert cipher.open_llm_key(CHAT, sealed) == SECRET
    with pytest.raises(LlmKeyUnreadableError):
        cipher.open_llm_key(OTHER, sealed)
    assert SECRET.encode() not in sealed.ciphertext


def test_unreadable_key_falls_back_to_local_interpreter(accounts, cipher):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    stored = accounts.find_sealed_llm_key(CHAT)
    accounts.replace_llm_key(
        accounts.find_family_account(CHAT),
        cipher.seal_llm_key(OTHER, SECRET),  # atada a otro chat
        TODAY,
    )
    assert stored is not None
    sender = Sender()
    factory = Factory()

    answer_family_question(
        CHAT,
        "¿qué hay?",
        accounts=accounts,
        cipher=cipher,
        interpreter_factory=factory,
        source=Source(),
        sender=sender,
        profile_defaults=DEFAULTS,
        today=TODAY,
    )

    assert factory.keys == [None]
    assert "/clave" in sender.texts()


def test_key_without_provider_falls_back_and_warns(accounts, cipher, db_path):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "UPDATE families SET llm_provider = NULL WHERE chat_id = ?", (CHAT,)
        )
        connection.commit()
    finally:
        connection.close()
    sender = Sender()
    factory = Factory()

    answer_family_question(
        CHAT,
        "¿qué hay?",
        accounts=accounts,
        cipher=cipher,
        interpreter_factory=factory,
        source=Source(),
        sender=sender,
        profile_defaults=DEFAULTS,
        today=TODAY,
    )

    assert factory.keys == [None]
    assert "/clave" in sender.texts()


def test_provider_without_key_falls_back_and_warns(accounts, cipher, db_path):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "UPDATE families SET llm_key_ciphertext = NULL, llm_key_iv = NULL"
            " WHERE chat_id = ?",
            (CHAT,),
        )
        connection.commit()
    finally:
        connection.close()
    sender = Sender()
    factory = Factory()

    answer_family_question(
        CHAT,
        "¿qué hay?",
        accounts=accounts,
        cipher=cipher,
        interpreter_factory=factory,
        source=Source(),
        sender=sender,
        profile_defaults=DEFAULTS,
        today=TODAY,
    )

    assert factory.keys == [None]
    assert "/clave" in sender.texts()


# Escenarios 2, 20 y 21
def test_full_registration_stores_sealed_key_and_deletes_key_message(
    accounts, cipher, db_path
):
    sender = Sender()
    register(accounts, sender)
    sent_before_key = len(sender.sent)
    save_key(accounts, cipher, sender)

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.ACTIVE and account.has_llm_key
    assert account.home_area == "Centro" and account.child_ages == ((3, 5),)
    consents = accounts.find_family_consents(CHAT)
    assert consents.data_version == "v1" and consents.groq_version == "v1"
    assert cipher.open_llm_key(CHAT, accounts.find_sealed_llm_key(CHAT)) == SECRET
    assert sender.deleted == [(CHAT, 77)]
    assert len(sender.sent) == sent_before_key + 1
    summary = sender.sent[-1][1].plain_text
    for expected in (
        "Zona: Centro",
        "Edad: 3-5",
        "IA: Groq",
        "Clave: guardada y cifrada",
        "cada viernes",
        "¿Qué hay este fin de semana?",
        "¿Hay algo gratis mañana en Retiro?",
        "¿Qué hay para 4 años en mi zona?",
    ):
        assert expected in summary
    assert SECRET not in sender.texts()
    assert SECRET.encode() not in db_path.read_bytes()


@pytest.mark.parametrize("provider", tuple(LlmProvider))
def test_registration_accepts_every_provider(accounts, cipher, provider):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Centro", **common(accounts, sender))
    choose_child_ages(CHAT, "4", **common(accounts, sender))
    choose_llm_provider(CHAT, provider.value, **common(accounts, sender))
    accept_groq_consent(CHAT, at=NOW, **common(accounts, sender))
    save_key(accounts, cipher, sender)

    account = accounts.find_family_account(CHAT)
    consents = accounts.find_family_consents(CHAT)
    assert account.state is FamilyState.ACTIVE
    assert account.llm_provider is provider and account.has_llm_key
    assert consents.llm_provider is provider and consents.llm_version == "v1"


def test_provider_step_shows_the_five_direct_buttons_in_product_order(accounts):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Centro", **common(accounts, sender))

    choose_child_ages(CHAT, "4", **common(accounts, sender))

    message = sender.sent[-1][1]
    assert [button.text for button in message.buttons] == [
        "OpenAI",
        "Gemini",
        "Claude",
        "Groq",
        "Omitir",
    ]


def test_local_registration_finishes_with_one_safe_summary(accounts):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Retiro", **common(accounts, sender))
    choose_child_ages(CHAT, "4, 6-8", **common(accounts, sender))
    sent_before_skip = len(sender.sent)

    skip_llm_key(CHAT, **common(accounts, sender))

    assert len(sender.sent) == sent_before_skip + 1
    summary = sender.sent[-1][1].plain_text
    assert "Zona: Retiro" in summary
    assert "Edad: 4, 6-8" in summary
    assert "IA: modo local" in summary
    assert "Clave: no configurada" in summary
    assert "cada viernes" in summary
    assert SECRET not in summary


@pytest.mark.parametrize("provider", tuple(LlmProvider))
def test_provider_selection_shows_its_notice_before_requesting_the_key(
    accounts, provider
):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Centro", **common(accounts, sender))
    choose_child_ages(CHAT, "4", **common(accounts, sender))
    dependencies = {
        "accounts": accounts,
        "notice": MULTI_NOTICE,
        "area_map": AREAS,
        "sender": sender,
    }

    choose_llm_provider(CHAT, provider.value, **dependencies)

    assert sender.sent[-1][1].plain_text == MULTI_NOTICE.for_provider(provider)
    assert sender.sent[-1][1].buttons[0].text == (
        f"Añadir token de {provider.public_name}"
    )

    accept_groq_consent(CHAT, at=NOW, **dependencies)

    assert sender.sent[-1][1].plain_text.startswith(
        f"🔑 Envíame tu clave de {provider.public_name}"
    )


def test_back_from_initial_provider_notice_returns_to_provider_selection(accounts):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Centro", **common(accounts, sender))
    choose_child_ages(CHAT, "4", **common(accounts, sender))
    choose_llm_provider(CHAT, "openai", **common(accounts, sender))

    assert sender.sent[-1][1].buttons[-1].text == "Volver"

    skip_llm_key(CHAT, **common(accounts, sender))

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.AWAITING_PROVIDER
    assert not account.registration_completed
    assert account.llm_provider is None
    consents = accounts.find_family_consents(CHAT)
    assert consents.pending_llm_provider is None
    assert consents.pending_llm_version is None
    assert [button.text for button in sender.sent[-1][1].buttons] == [
        "OpenAI",
        "Gemini",
        "Claude",
        "Groq",
        "Omitir",
    ]


def test_omit_after_provider_consent_finishes_registration_in_local_mode(accounts):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Centro", **common(accounts, sender))
    choose_child_ages(CHAT, "4", **common(accounts, sender))
    choose_llm_provider(CHAT, "openai", **common(accounts, sender))
    accept_groq_consent(CHAT, at=NOW, **common(accounts, sender))

    assert sender.sent[-1][1].buttons[-1].text == "Omitir"

    skip_llm_key(CHAT, **common(accounts, sender))

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.ACTIVE
    assert account.registration_completed
    assert account.llm_provider is None
    assert not account.has_llm_key
    assert "IA: modo local" in sender.sent[-1][1].plain_text


def test_cancel_provider_change_keeps_active_provider_and_key(accounts, cipher):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    original = accounts.find_sealed_llm_key(CHAT)

    request_llm_key_change(CHAT, **common(accounts, sender))
    choose_llm_provider(CHAT, "openai", **common(accounts, sender))
    skip_llm_key(CHAT, **common(accounts, sender))

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.ACTIVE
    assert account.llm_provider is LlmProvider.GROQ
    assert accounts.find_sealed_llm_key(CHAT) == original


def test_existing_key_is_named_and_can_return_to_provider_selection(accounts, cipher):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    original = accounts.find_sealed_llm_key(CHAT)

    request_llm_key_change(CHAT, **common(accounts, sender))
    choose_llm_provider(CHAT, "openai", **common(accounts, sender))
    accept_groq_consent(CHAT, at=NOW, **common(accounts, sender))

    message = sender.sent[-1][1]
    assert "Escribe aquí, en un mensaje, tu clave de OpenAI" in message.plain_text
    assert "Ya tienes una clave de Groq guardada y cifrada" in message.plain_text
    assert [button.text for button in message.buttons] == [
        "Quitar la clave",
        "Elegir otro proveedor",
        "Cancelar",
    ]

    reselect_llm_provider(CHAT, **common(accounts, sender))

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.AWAITING_NEW_PROVIDER
    assert account.llm_provider is LlmProvider.GROQ
    assert accounts.find_sealed_llm_key(CHAT) == original
    assert [button.text for button in sender.sent[-1][1].buttons[:4]] == [
        "OpenAI",
        "Gemini",
        "Claude",
        "Groq",
    ]


def test_no_data_is_asked_before_accepting_the_notice(accounts, cipher):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    choose_home_area(CHAT, "Centro", **common(accounts, sender))
    save_key(accounts, cipher, sender)

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.AWAITING_CONSENT
    assert account.home_area is None and not account.has_llm_key
    assert accounts.find_family_consents(CHAT).data_version is None
    assert "distrito" not in sender.texts()


def test_key_without_groq_consent_is_rejected(accounts, cipher):
    sender = Sender()
    register(accounts, sender, key_ready=False)

    save_key(accounts, cipher, sender)

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.AWAITING_KEY and not account.has_llm_key
    assert accounts.find_sealed_llm_key(CHAT) is None
    assert sender.deleted == []


# Escenario 4
def test_family_cap_rejects_new_chat_without_storing(accounts, db_path):
    sender = Sender()
    for chat in (1, 2):
        start_family_registration(
            chat, max_users=2, today=TODAY, **common(accounts, sender)
        )

    result = start_family_registration(
        3, max_users=2, today=TODAY, **common(accounts, sender)
    )

    assert result is RegistrationStart.FULL
    assert accounts.find_family_account(3) is None
    assert accounts.find_family_count() == 2
    assert rows(db_path, "SELECT COUNT(*) FROM blocked_family_data") == [(0,)]
    assert find_chat_step(3, accounts=accounts) is ChatStep.NEW


# Escenario 8
def test_delete_moves_everything_to_blocking_table_and_chat_is_new(
    accounts, cipher, db_path
):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    SqliteDeliveryLog(accounts._database).record_confirmed_delivery(
        CHAT, TODAY, ("f" * 64,)
    )

    block_family_data(CHAT, accounts=accounts, sender=sender, today=TODAY)

    assert find_chat_step(CHAT, accounts=accounts) is ChatStep.NEW
    assert rows(db_path, "SELECT COUNT(*) FROM weekly_deliveries") == [(0,)]
    ((chat, reason, payload),) = rows(
        db_path, "SELECT chat_id, reason, payload FROM blocked_family_data"
    )
    data = json.loads(payload)
    assert (chat, reason) == (CHAT, "erasure")
    assert data["profile"]["home_area"] == "Centro"
    assert "llm_key" in data and "consents" in data
    assert data["deliveries"][0]["fingerprints"] == ["f" * 64]
    assert SECRET not in payload
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    assert accounts.find_family_account(CHAT).state is FamilyState.AWAITING_CONSENT


@pytest.mark.parametrize("provider", tuple(LlmProvider))
def test_delete_recommends_revoking_the_active_provider(accounts, cipher, provider):
    sender = Sender()
    start_family_registration(
        CHAT, max_users=4, today=TODAY, **common(accounts, sender)
    )
    accept_data_consent(CHAT, at=NOW, **common(accounts, sender))
    choose_home_area(CHAT, "Centro", **common(accounts, sender))
    choose_child_ages(CHAT, "4", **common(accounts, sender))
    choose_llm_provider(CHAT, provider.value, **common(accounts, sender))
    accept_groq_consent(CHAT, at=NOW, **common(accounts, sender))
    save_key(accounts, cipher, sender)

    block_family_data(CHAT, accounts=accounts, sender=sender, today=TODAY)

    assert f"revocar también la clave en {provider.public_name}" in sender.texts()


# Escenario 9
def test_profile_change_blocks_previous_profile_and_keeps_key(
    accounts, cipher, db_path
):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)

    restart_family_profile(CHAT, today=TODAY, **common(accounts, sender))
    choose_home_area(CHAT, "Retiro", **common(accounts, sender))
    choose_child_ages(CHAT, "6", **common(accounts, sender))

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.ACTIVE and account.has_llm_key
    assert (account.home_area, account.child_ages) == ("Retiro", ((6, 6),))
    ((reason, payload),) = rows(
        db_path, "SELECT reason, payload FROM blocked_family_data"
    )
    assert reason == "rectification"
    assert json.loads(payload)["profile"]["home_area"] == "Centro"


# Escenario 13
def test_blocked_data_is_destroyed_after_three_years_not_before(accounts, db_path):
    sender = Sender()
    register(accounts, sender, key_ready=False)
    block_family_data(CHAT, accounts=accounts, sender=sender, today=date(2023, 12, 12))

    accounts.destroy_blocked_data(find_blocked_data_cutoff(date(2026, 12, 11)))
    assert rows(db_path, "SELECT COUNT(*) FROM blocked_family_data") == [(1,)]

    accounts.destroy_blocked_data(find_blocked_data_cutoff(date(2026, 12, 13)))
    assert rows(db_path, "SELECT COUNT(*) FROM blocked_family_data") == [(0,)]


# Escenario 14
def test_key_absent_from_logs_errors_and_messages(accounts, cipher, caplog):
    caplog.set_level(logging.DEBUG)
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    sealed = accounts.find_sealed_llm_key(CHAT)
    accounts.replace_llm_key(
        accounts.find_family_account(CHAT), cipher.seal_llm_key(OTHER, SECRET), TODAY
    )
    answer_family_question(
        CHAT,
        "¿qué hay?",
        accounts=accounts,
        cipher=cipher,
        interpreter_factory=Factory(),
        source=Source(),
        sender=sender,
        profile_defaults=DEFAULTS,
        today=TODAY,
    )
    with pytest.raises(LlmKeyUnreadableError) as error:
        cipher.open_llm_key(OTHER, sealed)

    visible = "\n".join(
        [
            caplog.text,
            sender.texts(),
            str(error.value),
            repr(error.value),
            repr(sealed),
            repr(accounts.find_family_account(CHAT)),
        ]
    )
    assert SECRET not in visible
    assert SECRET not in repr(error.value.cause)


# Escenarios 16
def test_data_and_last_update_id_survive_reopening_database(accounts, cipher, db_path):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    accounts.save_last_update_id(987)

    reopened = SqliteFamilyAccounts(SqliteDatabase(db_path))

    assert reopened.find_last_update_id() == 987
    assert reopened.find_family_account(CHAT) == accounts.find_family_account(CHAT)
    assert reopened.find_family_consents(CHAT).groq_version == "v1"
    assert isinstance(reopened.find_sealed_llm_key(CHAT), SealedLlmKey)


def test_v1_database_migrates_groq_provider_and_pending_selection(db_path):
    migration = (
        resources.files("family_culture_bot.infrastructure.sqlite")
        / "migrations"
        / "001_initial_schema.sql"
    ).read_text(encoding="utf-8")
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(migration)
        connection.execute("PRAGMA user_version = 1")
        connection.execute(
            "INSERT INTO families"
            " (chat_id, state, llm_key_ciphertext, llm_key_iv, registered_at,"
            " completed_at, groq_consent_version, groq_consented_at)"
            " VALUES (?, 'active', ?, ?, ?, ?, ?, ?)",
            (
                CHAT,
                b"ciphertext",
                b"iv",
                TODAY.isoformat(),
                TODAY.isoformat(),
                "v1",
                NOW.isoformat(),
            ),
        )
        connection.execute(
            "INSERT INTO families (chat_id, state, registered_at)"
            " VALUES (?, 'awaiting_key', ?)",
            (OTHER, TODAY.isoformat()),
        )
        connection.commit()
    finally:
        connection.close()

    migrated = SqliteFamilyAccounts(SqliteDatabase(db_path))

    account = migrated.find_family_account(CHAT)
    assert account.llm_provider is LlmProvider.GROQ
    consents = migrated.find_family_consents(CHAT)
    assert (consents.llm_provider, consents.llm_version, consents.llm_given_at) == (
        LlmProvider.GROQ,
        "v1",
        NOW,
    )
    assert migrated.find_sealed_llm_key(CHAT) == SealedLlmKey(b"ciphertext", b"iv")
    assert migrated.find_family_account(OTHER).state is FamilyState.AWAITING_PROVIDER


def test_replacing_provider_blocks_only_old_key_fingerprint_and_consent(
    accounts, cipher, db_path
):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    old_sealed = accounts.find_sealed_llm_key(CHAT)
    new_sealed = cipher.seal_llm_key(CHAT, "sk-openai-ficticia")

    accounts.replace_llm_key(
        accounts.find_family_account(CHAT),
        new_sealed,
        TODAY,
        provider=LlmProvider.OPENAI,
        consent_version="v2",
        consented_at=NOW,
    )

    account = accounts.find_family_account(CHAT)
    assert account.llm_provider is LlmProvider.OPENAI
    consents = accounts.find_family_consents(CHAT)
    assert (consents.llm_provider, consents.llm_version) == (LlmProvider.OPENAI, "v2")
    ((payload_text,),) = rows(db_path, "SELECT payload FROM blocked_family_data")
    payload = json.loads(payload_text)
    assert payload["llm_key"] == {
        "fingerprint": hashlib.sha256(old_sealed.ciphertext).hexdigest()
    }
    assert payload["consents"]["llm"]["provider"] == "groq"
    assert "ciphertext" not in payload_text and '"iv"' not in payload_text
    assert accounts.find_sealed_llm_key(CHAT) == new_sealed


def test_replacing_provider_without_its_consent_is_atomic(accounts, cipher):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    old_sealed = accounts.find_sealed_llm_key(CHAT)

    with pytest.raises(ValueError, match="consentimiento"):
        accounts.replace_llm_key(
            accounts.find_family_account(CHAT),
            cipher.seal_llm_key(CHAT, "sk-openai-ficticia"),
            TODAY,
            provider=LlmProvider.OPENAI,
        )

    assert accounts.find_family_account(CHAT).llm_provider is LlmProvider.GROQ
    assert accounts.find_sealed_llm_key(CHAT) == old_sealed


# Escenario 12
def test_delivery_log_is_kept_per_family(accounts):
    for chat in (CHAT, OTHER):
        accounts.save_family_account(
            FamilyAccount(
                chat, FamilyState.ACTIVE, date(2026, 12, 1), "Centro", ((3, 5),)
            )
        )
    log = SqliteDeliveryLog(accounts._database)
    sender = Sender(fail_for=OTHER)

    with pytest.raises(MessageDeliveryError):
        send_weekly_to_families(
            TODAY,
            accounts=accounts,
            source=Source(),
            sender=sender,
            log=log,
            profile_defaults=DEFAULTS,
        )

    assert log.find_confirmed_delivery(CHAT, TODAY) is True
    assert log.find_confirmed_delivery(OTHER, TODAY) is False
    assert log.find_delivered_fingerprints(OTHER) == frozenset()
    assert [chat for chat, _ in sender.sent] == [CHAT]


class AgedSource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        (card,) = Source().find_cultural_activities().activities
        return ActivitySearchResult(
            (replace(card, min_age_years=0, max_age_years=17),), 0
        )


class FreeModeInterpreter:
    def __init__(self, advice) -> None:
        self.advice = advice

    def interpret_activity_question(self, question, *, today, home_area):
        return ClarificationRequest(ClarificationTopic.DATE)

    def advise_activity_question(self, question, *, today, candidates):
        if isinstance(self.advice, BaseException):
            raise self.advice
        return self.advice


class FreeModeFactory:
    def __init__(self, advice) -> None:
        self.advice = advice

    def create_query_interpreter(self, provider, llm_key=None):
        if llm_key is None:
            return FreeModeInterpreter(None)
        return FreeModeInterpreter(self.advice)


def _ask_free(accounts, cipher, advice):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)
    sender = Sender()
    answer_family_question(
        CHAT,
        "algo tranquilo para un día de lluvia",
        accounts=accounts,
        cipher=cipher,
        interpreter_factory=FreeModeFactory(advice),
        source=AgedSource(),
        sender=sender,
        profile_defaults=DEFAULTS,
        today=TODAY,
    )
    return sender


def test_free_mode_reaches_the_family_provider(accounts, cipher):
    sender = _ask_free(accounts, cipher, ActivityAdvice("Prueba el taller.", ("A1",)))

    assert "Prueba el taller." in sender.texts()
    assert "Taller ficticio" in sender.texts()


def test_a_rejected_key_in_free_mode_warns_about_the_key(accounts, cipher):
    sender = _ask_free(
        accounts,
        cipher,
        QueryInterpreterError(failure=QueryInterpreterFailure.REJECTED_KEY),
    )

    assert "/clave" in sender.texts()
