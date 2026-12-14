from datetime import date

from family_culture_bot.infrastructure.sqlite.database import SqliteDatabase


class SqliteDeliveryLog:
    """Registro de envíos por chat: viernes confirmados y huellas de fichas."""

    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def find_confirmed_delivery(self, chat_id: int, friday: date) -> bool:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT 1 FROM weekly_deliveries WHERE chat_id = ? AND friday = ?",
                (chat_id, friday.isoformat()),
            ).fetchone()
        return row is not None

    def find_confirmed_delivery_count(self, chat_id: int) -> int:
        with self._database.transaction() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM weekly_deliveries WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        return int(row[0])

    def find_delivered_fingerprints(self, chat_id: int) -> frozenset[str]:
        with self._database.transaction() as connection:
            rows = connection.execute(
                "SELECT fingerprint FROM delivered_activities WHERE chat_id = ?",
                (chat_id,),
            ).fetchall()
        return frozenset(row[0] for row in rows)

    def record_confirmed_delivery(
        self, chat_id: int, friday: date, fingerprints: tuple[str, ...]
    ) -> None:
        day = friday.isoformat()
        with self._database.transaction() as connection:
            # Si la familia se borró mientras se enviaba, no queda nada que guardar.
            connection.execute(
                "INSERT OR IGNORE INTO weekly_deliveries (chat_id, friday)"
                " SELECT ?, ? WHERE EXISTS"
                " (SELECT 1 FROM families WHERE chat_id = ?)",
                (chat_id, day, chat_id),
            )
            connection.executemany(
                "INSERT OR IGNORE INTO delivered_activities"
                " (chat_id, friday, fingerprint)"
                " SELECT ?, ?, ? WHERE EXISTS"
                " (SELECT 1 FROM weekly_deliveries WHERE chat_id = ? AND friday = ?)",
                [
                    (chat_id, day, fingerprint, chat_id, day)
                    for fingerprint in fingerprints
                ],
            )

    def purge_expired_deliveries(self, before: date) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "DELETE FROM weekly_deliveries WHERE friday < ?",
                (before.isoformat(),),
            )
