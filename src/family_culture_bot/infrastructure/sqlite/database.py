import os
import sqlite3
from contextlib import closing
from pathlib import Path

from family_culture_bot.infrastructure.sqlite.migrations import apply_migrations

_FILE_MODE = 0o600
_BUSY_TIMEOUT_MS = 10_000


class DatabaseError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo usar la base de datos.")
        self.cause = cause


class SqliteDatabase:
    """Base SQLite del bot: una conexión por transacción, segura entre hilos."""

    def __init__(self, path: Path) -> None:
        self._path = path
        try:
            # Sin crear el directorio: si el volumen no está montado, no se crea
            # una base vacía fuera de él.
            if not path.parent.is_dir() or not os.access(path.parent, os.W_OK):
                raise OSError
            os.close(os.open(path, os.O_RDWR | os.O_CREAT, _FILE_MODE))
            with closing(self._connect()) as connection:
                connection.execute("PRAGMA journal_mode = WAL")
                apply_migrations(connection)
        except (OSError, sqlite3.Error) as error:
            raise DatabaseError(cause=error) from None

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        connection.execute(f"PRAGMA busy_timeout = {_BUSY_TIMEOUT_MS}")
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def transaction(self) -> "_Transaction":
        return _Transaction(self)


class _Transaction:
    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database
        self._connection: sqlite3.Connection | None = None

    def __enter__(self) -> sqlite3.Connection:
        try:
            connection = self._database._connect()
            self._connection = connection
            connection.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as error:
            self._close()
            raise DatabaseError(cause=error) from None
        return connection

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        connection = self._connection
        if connection is None:
            return False
        try:
            if exc_type is None:
                connection.execute("COMMIT")
            elif connection.in_transaction:
                connection.execute("ROLLBACK")
        except sqlite3.Error as error:
            raise DatabaseError(cause=error) from None
        finally:
            self._close()
        if isinstance(exc, sqlite3.Error):
            raise DatabaseError(cause=exc) from None
        return False

    def _close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
