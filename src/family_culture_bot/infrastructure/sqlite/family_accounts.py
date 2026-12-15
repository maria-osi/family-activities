import hashlib
import json
import sqlite3
from datetime import date, datetime

from family_culture_bot.application.family_accounts import (
    FamilyConsents,
    SealedLlmKey,
)
from family_culture_bot.domain.family_account import FamilyAccount, FamilyState
from family_culture_bot.domain.llm_provider import LlmProvider
from family_culture_bot.domain.message_rate import MessageRate
from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase

_ERASURE = "erasure"
_RECTIFICATION = "rectification"
_ACCOUNT_COLUMNS = (
    "chat_id, state, home_area, child_ages, llm_key_ciphertext, registered_at,"
    " completed_at, llm_provider, pending_llm_provider"
)
# Estados con el alta terminada: reciben el resumen semanal.
_DELIVERY_STATES = (
    FamilyState.ACTIVE.value,
    FamilyState.AWAITING_NEW_PROVIDER.value,
    FamilyState.AWAITING_NEW_KEY.value,
)


def _encode_ages(account: FamilyAccount) -> str:
    return json.dumps([list(band) for band in account.child_ages])


def _decode_ages(text: str | None) -> tuple[tuple[int, int], ...]:
    if not text:
        return ()
    return tuple((int(low), int(high)) for low, high in json.loads(text))


def _to_account(row: tuple) -> FamilyAccount:
    (
        chat_id,
        state,
        home_area,
        child_ages,
        ciphertext,
        registered_at,
        completed,
        provider,
        pending_provider,
    ) = row
    return FamilyAccount(
        chat_id=chat_id,
        state=FamilyState(state),
        registered_on=date.fromisoformat(registered_at),
        home_area=home_area,
        child_ages=_decode_ages(child_ages),
        has_llm_key=ciphertext is not None,
        registration_completed=completed is not None,
        llm_provider=None if provider is None else LlmProvider(provider),
        pending_llm_provider=(
            None if pending_provider is None else LlmProvider(pending_provider)
        ),
    )


def _parse_time(text: str | None) -> datetime | None:
    return None if text is None else datetime.fromisoformat(text)


def _upsert_account(connection: sqlite3.Connection, account: FamilyAccount) -> None:
    registered = account.registered_on.isoformat()
    connection.execute(
        "INSERT INTO families"
        " (chat_id, state, home_area, child_ages, registered_at, llm_provider,"
        " pending_llm_provider) VALUES (?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT (chat_id) DO UPDATE SET state = excluded.state,"
        " home_area = excluded.home_area, child_ages = excluded.child_ages,"
        " llm_provider = excluded.llm_provider,"
        " pending_llm_provider = excluded.pending_llm_provider",
        (
            account.chat_id,
            account.state.value,
            account.home_area,
            _encode_ages(account),
            registered,
            None if account.llm_provider is None else account.llm_provider.value,
            (
                None
                if account.pending_llm_provider is None
                else account.pending_llm_provider.value
            ),
        ),
    )
    if account.pending_llm_provider is None:
        connection.execute(
            "UPDATE families SET pending_llm_consent_version = NULL,"
            " pending_llm_consented_at = NULL WHERE chat_id = ?",
            (account.chat_id,),
        )
    if account.state is FamilyState.ACTIVE:
        connection.execute(
            "UPDATE families SET completed_at = COALESCE(completed_at, ?)"
            " WHERE chat_id = ?",
            (registered, account.chat_id),
        )


def _block(
    connection: sqlite3.Connection,
    chat_id: int,
    blocked_on: date,
    reason: str,
    payload: dict[str, object],
) -> None:
    if not payload:
        return
    connection.execute(
        "INSERT INTO blocked_family_data (chat_id, blocked_at, reason, payload)"
        " VALUES (?, ?, ?, ?)",
        (chat_id, blocked_on.isoformat(), reason, json.dumps(payload)),
    )


def _profile_payload(connection: sqlite3.Connection, chat_id: int) -> dict[str, object]:
    row = connection.execute(
        "SELECT home_area, child_ages FROM families WHERE chat_id = ?", (chat_id,)
    ).fetchone()
    if row is None or (row[0] is None and not row[1]):
        return {}
    return {"profile": {"home_area": row[0], "child_ages": _decode_ages(row[1])}}


def _key_fingerprint_payload(
    connection: sqlite3.Connection, chat_id: int
) -> dict[str, object]:
    row = connection.execute(
        "SELECT llm_key_ciphertext, llm_key_iv FROM families WHERE chat_id = ?",
        (chat_id,),
    ).fetchone()
    if row is None or row[0] is None:
        return {}
    fingerprint = hashlib.sha256(bytes(row[0])).hexdigest()
    return {"llm_key": {"fingerprint": fingerprint}}


def _llm_history_payload(
    connection: sqlite3.Connection, chat_id: int
) -> dict[str, object]:
    payload = _key_fingerprint_payload(connection, chat_id)
    if not payload:
        return {}
    payload.update(_consent_payload(connection, chat_id, include_data=False))
    return payload


def _consent_payload(
    connection: sqlite3.Connection, chat_id: int, *, include_data: bool
) -> dict[str, object]:
    row = connection.execute(
        "SELECT data_consent_version, data_consented_at,"
        " llm_provider, llm_consent_version, llm_consented_at"
        " FROM families WHERE chat_id = ?",
        (chat_id,),
    ).fetchone()
    if row is None:
        return {}
    consents: dict[str, object] = {}
    if include_data and row[0] is not None:
        consents["data"] = {"version": row[0], "at": row[1]}
    if row[2] is not None and row[3] is not None:
        consents["llm"] = {
            "provider": row[2],
            "version": row[3],
            "at": row[4],
        }
    return {"consents": consents} if consents else {}


class SqliteFamilyAccounts:
    """Cuentas de las familias, sus consentimientos, el bloqueo y `bot_state`."""

    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def find_family_account(self, chat_id: int) -> FamilyAccount | None:
        with self._database.transaction() as connection:
            row = connection.execute(
                f"SELECT {_ACCOUNT_COLUMNS} FROM families WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        return None if row is None else _to_account(row)

    def find_family_count(self) -> int:
        with self._database.transaction() as connection:
            return int(
                connection.execute("SELECT COUNT(*) FROM families").fetchone()[0]
            )

    def find_active_chat_ids(self) -> tuple[int, ...]:
        placeholders = ", ".join("?" for _ in _DELIVERY_STATES)
        with self._database.transaction() as connection:
            rows = connection.execute(
                f"SELECT chat_id FROM families WHERE state IN ({placeholders})"
                " AND processing_restricted = 0 ORDER BY chat_id",
                _DELIVERY_STATES,
            ).fetchall()
        return tuple(row[0] for row in rows)

    def find_family_consents(self, chat_id: int) -> FamilyConsents:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT data_consent_version, data_consented_at,"
                " llm_provider, llm_consent_version, llm_consented_at,"
                " pending_llm_provider, pending_llm_consent_version,"
                " pending_llm_consented_at"
                " FROM families WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        if row is None:
            return FamilyConsents()
        return FamilyConsents(
            data_version=row[0],
            data_given_at=_parse_time(row[1]),
            llm_provider=None if row[2] is None else LlmProvider(row[2]),
            llm_version=row[3],
            llm_given_at=_parse_time(row[4]),
            pending_llm_provider=(None if row[5] is None else LlmProvider(row[5])),
            pending_llm_version=row[6],
            pending_llm_given_at=_parse_time(row[7]),
        )

    def find_sealed_llm_key(self, chat_id: int) -> SealedLlmKey | None:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT llm_key_ciphertext, llm_key_iv FROM families WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        if row is None or row[0] is None or row[1] is None:
            return None
        return SealedLlmKey(bytes(row[0]), bytes(row[1]))

    def find_message_rate(self, chat_id: int) -> MessageRate:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT rate_window_started_at, rate_count FROM families"
                " WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        if row is None:
            return MessageRate()
        return MessageRate(_parse_time(row[0]), row[1] or 0)

    def find_processing_restricted(self, chat_id: int) -> bool:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT processing_restricted FROM families WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        return row is not None and bool(row[0])

    def save_processing_restriction(self, chat_id: int, restricted: bool) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "UPDATE families SET processing_restricted = ? WHERE chat_id = ?",
                (int(restricted), chat_id),
            )

    def find_last_update_id(self) -> int | None:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT last_update_id FROM bot_state WHERE id = 1"
            ).fetchone()
        return None if row is None else row[0]

    def save_family_account(self, account: FamilyAccount) -> None:
        with self._database.transaction() as connection:
            _upsert_account(connection, account)

    def save_data_consent(self, chat_id: int, version: str, at: datetime) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "UPDATE families SET data_consent_version = ?, data_consented_at = ?"
                " WHERE chat_id = ?",
                (version, at.isoformat(), chat_id),
            )

    def save_groq_consent(self, chat_id: int, version: str, at: datetime) -> None:
        self.save_llm_consent(chat_id, LlmProvider.GROQ, version, at)

    def save_llm_consent(
        self,
        chat_id: int,
        provider: LlmProvider,
        version: str,
        at: datetime,
    ) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "UPDATE families SET pending_llm_provider = ?,"
                " pending_llm_consent_version = ?, pending_llm_consented_at = ?"
                " WHERE chat_id = ?",
                (
                    provider.value,
                    version,
                    at.isoformat(),
                    chat_id,
                ),
            )

    def save_message_rate(self, chat_id: int, rate: MessageRate) -> None:
        started = (
            None
            if rate.window_started_at is None
            else rate.window_started_at.isoformat()
        )
        with self._database.transaction() as connection:
            connection.execute(
                "UPDATE families SET rate_window_started_at = ?, rate_count = ?"
                " WHERE chat_id = ?",
                (started, rate.count, chat_id),
            )

    def save_last_update_id(self, update_id: int) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "INSERT INTO bot_state (id, last_update_id) VALUES (1, ?)"
                " ON CONFLICT (id) DO UPDATE SET last_update_id = excluded.last_update_id",
                (update_id,),
            )

    def replace_family_profile(self, account: FamilyAccount, blocked_on: date) -> None:
        with self._database.transaction() as connection:
            _block(
                connection,
                account.chat_id,
                blocked_on,
                _RECTIFICATION,
                _profile_payload(connection, account.chat_id),
            )
            _upsert_account(connection, account)

    def replace_llm_key(
        self,
        account: FamilyAccount,
        sealed_key: SealedLlmKey,
        blocked_on: date,
        *,
        provider: LlmProvider | None = None,
        consent_version: str | None = None,
        consented_at: datetime | None = None,
    ) -> None:
        selected_provider = provider or account.llm_provider
        if selected_provider is None:
            raise ValueError("La clave necesita un proveedor.")
        consent_values = (consent_version, consented_at)
        if any(value is not None for value in consent_values) and any(
            value is None for value in consent_values
        ):
            raise ValueError("El consentimiento del proveedor está incompleto.")
        if (
            provider is not None
            and provider is not account.llm_provider
            and (consent_version is None or consented_at is None)
        ):
            raise ValueError("El proveedor nuevo necesita su consentimiento.")
        with self._database.transaction() as connection:
            _block(
                connection,
                account.chat_id,
                blocked_on,
                _RECTIFICATION,
                _llm_history_payload(connection, account.chat_id),
            )
            _upsert_account(connection, account)
            connection.execute(
                "UPDATE families SET llm_key_ciphertext = ?, llm_key_iv = ?,"
                " llm_provider = ?,"
                " llm_consent_version = COALESCE(?, llm_consent_version),"
                " llm_consented_at = COALESCE(?, llm_consented_at),"
                " groq_consent_version = CASE WHEN ? = 'groq'"
                " THEN COALESCE(?, groq_consent_version) ELSE NULL END,"
                " groq_consented_at = CASE WHEN ? = 'groq'"
                " THEN COALESCE(?, groq_consented_at) ELSE NULL END,"
                " pending_llm_provider = NULL,"
                " pending_llm_consent_version = NULL,"
                " pending_llm_consented_at = NULL"
                " WHERE chat_id = ?",
                (
                    sealed_key.ciphertext,
                    sealed_key.iv,
                    selected_provider.value,
                    consent_version,
                    None if consented_at is None else consented_at.isoformat(),
                    selected_provider.value,
                    consent_version,
                    selected_provider.value,
                    None if consented_at is None else consented_at.isoformat(),
                    account.chat_id,
                ),
            )

    def remove_llm_key(self, account: FamilyAccount, blocked_on: date) -> None:
        with self._database.transaction() as connection:
            payload = _llm_history_payload(connection, account.chat_id)
            _block(connection, account.chat_id, blocked_on, _ERASURE, payload)
            _upsert_account(connection, account)
            connection.execute(
                "UPDATE families SET llm_key_ciphertext = NULL, llm_key_iv = NULL,"
                " llm_provider = NULL, llm_consent_version = NULL,"
                " llm_consented_at = NULL, groq_consent_version = NULL,"
                " groq_consented_at = NULL, pending_llm_provider = NULL,"
                " pending_llm_consent_version = NULL,"
                " pending_llm_consented_at = NULL"
                " WHERE chat_id = ?",
                (account.chat_id,),
            )

    def block_family_data(self, chat_id: int, blocked_on: date) -> None:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT state, registered_at FROM families WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
            if row is None:
                return
            payload: dict[str, object] = {
                "state": row[0],
                "registered_at": row[1],
            }
            payload.update(_profile_payload(connection, chat_id))
            payload.update(_key_fingerprint_payload(connection, chat_id))
            payload.update(_consent_payload(connection, chat_id, include_data=True))
            payload["deliveries"] = _delivery_payload(connection, chat_id)
            _block(connection, chat_id, blocked_on, _ERASURE, payload)
            connection.execute("DELETE FROM families WHERE chat_id = ?", (chat_id,))

    def delete_expired_registrations(self, before: date) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "DELETE FROM families WHERE completed_at IS NULL AND registered_at < ?",
                (before.isoformat(),),
            )

    def destroy_blocked_data(self, before: date) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "DELETE FROM blocked_family_data WHERE blocked_at < ?",
                (before.isoformat(),),
            )


def _delivery_payload(
    connection: sqlite3.Connection, chat_id: int
) -> list[dict[str, object]]:
    deliveries: list[dict[str, object]] = []
    for (friday,) in connection.execute(
        "SELECT friday FROM weekly_deliveries WHERE chat_id = ? ORDER BY friday",
        (chat_id,),
    ).fetchall():
        fingerprints = [
            row[0]
            for row in connection.execute(
                "SELECT fingerprint FROM delivered_activities"
                " WHERE chat_id = ? AND friday = ? ORDER BY fingerprint",
                (chat_id, friday),
            ).fetchall()
        ]
        deliveries.append({"friday": friday, "fingerprints": fingerprints})
    return deliveries
