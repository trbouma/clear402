"""One encrypted budget per local SQLite file, with a durable writer lock."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class StoreError(RuntimeError):
    """The budget cannot be read or committed safely."""


class EncryptedStore:
    def __init__(self, path, key):
        self.path = Path(path).absolute()
        self._cipher = Fernet(key)

    @classmethod
    def create(cls, path, key):
        store = cls(path, key)
        # Never silently replace a lost budget, or initialize over existing state.
        os.close(os.open(store.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with closing(sqlite3.connect(store.path)) as db, db:
            db.execute(
                "CREATE TABLE budget(id INTEGER PRIMARY KEY CHECK(id=1), data BLOB NOT NULL)"
            )
            db.execute(
                "INSERT INTO budget VALUES (1,?)", (store._cipher.encrypt(b"{}"),)
            )
        return store

    def release(self, release_id: str) -> str:
        """Sponsor only. Move idle funds out of the spendable budget exactly once.

        Deliver the result privately to a wallet. Repeating the release ID
        retrieves the original token even after a subsequent top-up.
        """
        if not isinstance(release_id, str) or not 1 <= len(release_id) <= 128:
            raise StoreError("Invalid sponsor release ID")
        with self.transaction() as state:
            released = state.setdefault("released", {})
            if release_id not in released:
                if state.get("pending") or not state.get("token"):
                    raise StoreError("No idle funds to release")
                released[release_id] = state["token"]
                state.update(balance=0, token=None)
            return released[release_id]

    @contextmanager
    def transaction(self):
        try:
            # mode=rw prevents accidental recreation after a missing file.
            with (
                closing(
                    sqlite3.connect(
                        self.path.as_uri() + "?mode=rw", uri=True, timeout=5
                    )
                ) as db,
                db,
            ):
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT data FROM budget WHERE id=1").fetchone()
                if not row:
                    raise StoreError("Budget record missing")
                raw = self._cipher.decrypt(row[0])
                state = json.loads(raw)
                yield state
                new = json.dumps(state, separators=(",", ":")).encode()
                if new != raw:
                    db.execute(
                        "UPDATE budget SET data=? WHERE id=1",
                        (self._cipher.encrypt(new),),
                    )
            return
        except (sqlite3.Error, InvalidToken):
            pass
        raise StoreError(
            "Budget locked, unavailable or invalid. Reopen with the original key."
        )
