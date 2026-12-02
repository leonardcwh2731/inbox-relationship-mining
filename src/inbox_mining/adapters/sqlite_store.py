"""SQLite token store. Production keeps tokens in Supabase Postgres, encrypted in the database.

Only ciphertext is written; the encryption key never touches the database.
"""

from __future__ import annotations

import json
import sqlite3
from typing import List, Optional


class SQLiteTokenStore:
    """Implements ``inbox_mining.auth.TokenStore``."""

    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS google_tokens ("
            " account_email TEXT PRIMARY KEY, refresh_token_enc BLOB NOT NULL,"
            " scopes TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"
        )

    def save(self, account_email: str, ciphertext: bytes, scopes: List[str]) -> None:
        self._db.execute(
            "INSERT INTO google_tokens (account_email, refresh_token_enc, scopes)"
            " VALUES (?, ?, ?) ON CONFLICT(account_email) DO UPDATE SET"
            " refresh_token_enc=excluded.refresh_token_enc, scopes=excluded.scopes,"
            " updated_at=CURRENT_TIMESTAMP",
            (account_email, ciphertext, json.dumps(scopes)),
        )
        self._db.commit()

    def load(self, account_email: str) -> Optional[bytes]:
        row = self._db.execute(
            "SELECT refresh_token_enc FROM google_tokens WHERE account_email = ?",
            (account_email,),
        ).fetchone()
        return bytes(row[0]) if row else None
