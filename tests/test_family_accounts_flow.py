import base64
import json
import logging
import sqlite3
from datetime import date, datetime, time

import pytest

from family_culture_bot.application.accept_data_consent import accept_data_consent
from family_culture_bot.application.accept_groq_consent import accept_groq_consent
from family_culture_bot.application.answer_activity_question import (
    InterpretedActivityQuestion,
)
from family_culture_bot.application.answer_family_question import answer_family_question
from family_culture_bot.application.block_family_data import block_family_data
from family_culture_bot.application.choose_child_ages import choose_child_ages
from family_culture_bot.application.choose_home_area import choose_home_area
from family_culture_bot.application.family_accounts import SealedLlmKey
from family_culture_bot.application.find_chat_step import ChatStep, find_chat_step
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_culture_bot.application.llm_key_cipher import LlmKeyUnreadableError
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.profile_defaults import ProfileDefaults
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
from family_culture_bot.application.start_family_registration import (
    RegistrationStart,
    start_family_registration,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.family_account import FamilyAccount, FamilyState
from family_culture_bot.domain.retention import find_blocked_data_cutoff
from family_culture_bot.infrastructure.crypto.aes_gcm_llm_key_cipher import (
    AesGcmLlmKeyCipher,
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
NOTICE = PrivacyNotice("v1", "basico", "completo", "groq")
AREAS = AreaMap({"Centro": ("Sol",), "Retiro": ()})
DEFAULTS = ProfileDefaults()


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

    def create_query_interpreter(self, llm_key):
        self.keys.append(llm_key)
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


# Escenarios 2, 20 y 21
def test_full_registration_stores_sealed_key_and_deletes_key_message(
    accounts, cipher, db_path
):
    sender = Sender()
    register(accounts, sender)
    save_key(accounts, cipher, sender)

    account = accounts.find_family_account(CHAT)
    assert account.state is FamilyState.ACTIVE and account.has_llm_key
    assert account.home_area == "Centro" and account.child_ages == ((3, 5),)
    consents = accounts.find_family_consents(CHAT)
    assert consents.data_version == "v1" and consents.groq_version == "v1"
    assert cipher.open_llm_key(CHAT, accounts.find_sealed_llm_key(CHAT)) == SECRET
    assert sender.deleted == [(CHAT, 77)]
    assert SECRET not in sender.texts()
    assert SECRET.encode() not in db_path.read_bytes()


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
