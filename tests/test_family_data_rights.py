import json

import pytest
from test_family_accounts_flow import (
    CHAT,
    DEFAULTS,
    MASTER,
    OTHER,
    TODAY,
    Factory,
    Sender,
    Source,
    register,
    save_key,
)

from family_culture_bot.application.answer_family_question import answer_family_question
from family_culture_bot.application.export_family_data import export_family_data
from family_culture_bot.application.restrict_family_processing import (
    restrict_family_processing,
    resume_family_processing,
)
from family_culture_bot.infrastructure.crypto.aes_gcm_llm_key_cipher import (
    AesGcmLlmKeyCipher,
)
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase
from family_culture_bot.infrastructure.sqlite.delivery_log import SqliteDeliveryLog
from family_culture_bot.infrastructure.sqlite.family_accounts import (
    SqliteFamilyAccounts,
)
from family_culture_bot.infrastructure.sqlite.planned_activities import (
    SqlitePlannedActivities,
)


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "bot.db"


@pytest.fixture
def accounts(db_path):
    return SqliteFamilyAccounts(SqliteDatabase(db_path))


@pytest.fixture
def cipher():
    return AesGcmLlmKeyCipher(MASTER)


def test_restriction_excludes_the_chat_from_weekly_and_questions(
    accounts,
    cipher,
    db_path,
) -> None:
    sender = Sender()
    for chat in (CHAT, OTHER):
        register(accounts, sender, chat)
        save_key(accounts, cipher, sender, chat)

    restrict_family_processing(CHAT, accounts=accounts, sender=sender)

    assert accounts.find_active_chat_ids() == (OTHER,)
    sender.sent.clear()
    kind = answer_family_question(
        CHAT,
        "hoy",
        accounts=accounts,
        cipher=cipher,
        interpreter_factory=Factory(),
        source=Source(),
        sender=sender,
        profile_defaults=DEFAULTS,
        today=TODAY,
    )
    assert kind is None
    assert "limitado" in sender.texts()

    resume_family_processing(CHAT, accounts=accounts, sender=sender)

    assert accounts.find_active_chat_ids() == (CHAT, OTHER)
    assert not accounts.find_processing_restricted(CHAT)


def test_restriction_and_export_need_an_account(accounts, db_path) -> None:
    sender = Sender()
    plans = SqlitePlannedActivities(SqliteDatabase(db_path))
    log = SqliteDeliveryLog(SqliteDatabase(db_path))

    restrict_family_processing(CHAT, accounts=accounts, sender=sender)
    export_family_data(CHAT, accounts=accounts, plans=plans, log=log, sender=sender)

    assert len(sender.sent) == 2


def test_export_has_the_chat_data_and_never_the_key(accounts, cipher, db_path) -> None:
    sender = Sender()
    for chat in (CHAT, OTHER):
        register(accounts, sender, chat)
        save_key(accounts, cipher, sender, chat)
    sender.sent.clear()
    database = SqliteDatabase(db_path)

    export_family_data(
        CHAT,
        accounts=accounts,
        plans=SqlitePlannedActivities(database),
        log=SqliteDeliveryLog(database),
        sender=sender,
    )

    data = json.loads(sender.texts())
    assert data["home_area"] == "Centro"
    assert data["has_llm_key"] is True
    assert data["consents"]["data"]["version"] == "v1"
    assert "ciphertext" not in sender.texts() and "iv" not in data
    assert str(OTHER) not in sender.texts()
