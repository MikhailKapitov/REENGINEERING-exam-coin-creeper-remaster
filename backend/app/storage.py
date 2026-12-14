"""SQLite persistence: one row per user, the user's data kept as a JSON document."""

import json
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA_VERSION = 1


class Storage:
    def __init__(self, path: Path):
        self.path = path
        with self._db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                "CREATE TABLE IF NOT EXISTS users ("
                " email TEXT PRIMARY KEY,"
                " password_hash TEXT NOT NULL,"
                " data TEXT NOT NULL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")

    def _db(self):
        # A short-lived connection per call keeps this safe across worker threads.
        conn = sqlite3.connect(self.path, timeout=10)
        return _Transaction(conn)

    def create_user(self, email: str, password_hash: str, data: dict) -> bool:
        try:
            with self._db() as db:
                db.execute("INSERT INTO users VALUES (?, ?, ?)", (email, password_hash, json.dumps(data)))
            return True
        except sqlite3.IntegrityError:
            return False

    def password_hash(self, email: str) -> str | None:
        with self._db() as db:
            row = db.execute("SELECT password_hash FROM users WHERE email = ?", (email,)).fetchone()
        return row[0] if row else None

    def get_data_json(self, email: str) -> str | None:
        """The user's data as stored (a JSON string), or None if there is no such user."""
        with self._db() as db:
            row = db.execute("SELECT data FROM users WHERE email = ?", (email,)).fetchone()
        return row[0] if row else None

    def set_data(self, email: str, data: dict) -> bool:
        """Returns False if there is no such user; ValueError for NaN or Infinity (not JSON)."""
        with self._db() as db:
            cur = db.execute("UPDATE users SET data = ? WHERE email = ?", (json.dumps(data, allow_nan=False), email))
        return cur.rowcount == 1

    def secret_key(self) -> str:
        """Token signing key, generated on first use. INSERT OR IGNORE makes this safe
        when several worker processes start at the same time."""
        with self._db() as db:
            db.execute("INSERT OR IGNORE INTO meta VALUES ('secret_key', ?)", (secrets.token_hex(32),))
            return db.execute("SELECT value FROM meta WHERE key = 'secret_key'").fetchone()[0]

    def ping(self) -> None:
        with self._db() as db:
            db.execute("SELECT 1")


class _Transaction:
    """`with` block = one committed transaction, connection always closed."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def __enter__(self) -> sqlite3.Connection:
        return self.conn

    def __exit__(self, exc_type, *_):
        with closing(self.conn):
            if exc_type is None:
                self.conn.commit()
            else:
                self.conn.rollback()
