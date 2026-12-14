import re
import sqlite3
from importlib import resources

_MIGRATION_NAME = re.compile(r"(\d{3})_[a-z0-9_]+\.sql")


def _find_migrations() -> list[tuple[int, str]]:
    folder = resources.files("family_culture_bot.infrastructure.sqlite") / "migrations"
    found: list[tuple[int, str]] = []
    for entry in folder.iterdir():
        match = _MIGRATION_NAME.fullmatch(entry.name)
        if match is not None:
            found.append((int(match.group(1)), entry.read_text(encoding="utf-8")))
    return sorted(found)


def apply_migrations(connection: sqlite3.Connection) -> None:
    """Aplica en orden las migraciones numeradas que la base aún no tiene.

    La versión aplicada queda en `PRAGMA user_version`. Cada migración corre en
    una transacción junto con la subida de versión.
    """
    current = connection.execute("PRAGMA user_version").fetchone()[0]
    for number, script in _find_migrations():
        if number <= current:
            continue
        connection.execute("BEGIN IMMEDIATE")
        try:
            for statement in _split_statements(script):
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {number}")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        connection.execute("COMMIT")


def _split_statements(script: str) -> list[str]:
    return [part.strip() for part in script.split(";") if part.strip()]
