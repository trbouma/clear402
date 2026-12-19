"""Durable deferred settlement for the single-process gateway."""

import asyncio
import base64
import hashlib
import json
import logging
import sqlite3
import time
from contextlib import closing, suppress
from dataclasses import asdict

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .routes import Policy

logger = logging.getLogger(__name__)


def receiver_cipher(secret):
    key = HKDF(
        algorithm=hashes.SHA256(), length=32, salt=None, info=b"clear402/settlement/v1"
    ).derive(secret.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def fingerprint(mint, secret):
    return hashlib.sha256(json.dumps([mint, secret]).encode()).hexdigest()


def matches(receipt, event, policy):
    return (
        receipt.get("accepted") is True
        and receipt.get("status") == "OK"
        and receipt.get("event_id") == event
        and receipt.get("amount") == policy.price
        and receipt.get("mint") == policy.mint
        and receipt.get("unit") == policy.unit
    )


class SettlementQueue:
    def __init__(self, database, wallet, cipher, wallet_lock):
        self.database = database
        self.wallet = wallet
        self.cipher = cipher
        self.wallet_lock = wallet_lock
        self.wake = asyncio.Event()
        self.stopping = False
        with closing(sqlite3.connect(database)) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS settlement_jobs (
                operation TEXT PRIMARY KEY, ticket TEXT UNIQUE NOT NULL,
                payload BLOB, attempts INTEGER NOT NULL DEFAULT 0,
                due REAL NOT NULL DEFAULT 0,
                state TEXT NOT NULL DEFAULT 'pending');
            CREATE TABLE IF NOT EXISTS submitted_proofs (
                fingerprint TEXT PRIMARY KEY, operation TEXT NOT NULL);
            """)

    def enqueue(self, db, operation, token, policy, proofs):
        # Called inside the transaction that publishes the cached answer.
        payload = self.cipher.encrypt(
            json.dumps([operation, token, asdict(policy)]).encode()
        )
        ticket = hashlib.sha256(payload).hexdigest()
        db.execute(
            "INSERT INTO settlement_jobs(operation,ticket,payload) VALUES (?,?,?)",
            (operation, ticket, payload),
        )
        db.executemany(
            "INSERT INTO submitted_proofs VALUES (?,?)",
            [(fingerprint(policy.mint, p.secret), operation) for p in proofs],
        )
        self.wake.set()

    def status(self, ticket):
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute(
                "SELECT state FROM settlement_jobs WHERE ticket=?", (ticket,)
            ).fetchone()
            return row[0] if row else None

    async def lifecycle(self, app):
        task = asyncio.create_task(self.run())
        try:
            yield
        finally:
            self.stopping = True
            self.wake.set()
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(task, 20)

    async def run(self):
        while not self.stopping:
            self.wake.clear()
            try:
                if await self.process_next():
                    continue
            except Exception:  # noqa: BLE001 - no tokens or upstream messages in logs
                logger.error("Clear402 settlement worker unavailable")
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.wake.wait(), 5)

    async def process_next(self):
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute(
                """SELECT operation,payload,attempts,event
                    FROM settlement_jobs JOIN purchases USING(operation)
                    WHERE state='pending' AND due<=? ORDER BY due LIMIT 1""",
                (time.time(),),
            ).fetchone()
            if not row:
                return False
            op, payload, attempts, event = row
            try:
                bound, token, terms = json.loads(self.cipher.decrypt(payload))
                if bound != op:
                    raise ValueError("Mismatched job")
                policy = Policy(**terms)
                async with self.wallet_lock:
                    async with asyncio.timeout(60):
                        if not event:
                            staged = await self.wallet.stage_pasted_clear_token(token)
                            event = staged["event_id"]
                            if not event or staged.get("status") != "pending":
                                raise ValueError("Receipt unavailable")
                            with db:
                                db.execute(
                                    "UPDATE purchases SET event=? WHERE operation=?",
                                    (event, op),
                                )
                        receipt = await self.wallet.accept_pending_clear_receipt(event)
                        if not matches(receipt, event, policy):
                            raise ValueError("Unconfirmed receipt")
            except Exception:  # noqa: BLE001 - retry the same journal entry without leaking secrets
                attempts += 1
                state = "review" if attempts >= 5 else "pending"
                with db:
                    db.execute(
                        "UPDATE settlement_jobs SET state=?,attempts=?,due=? WHERE operation=?",
                        (state, attempts, time.time() + 5 * 2 ** (attempts - 1), op),
                    )
                logger.warning(
                    "Clear402 settlement %s for operation %s", state, op[:12]
                )
            else:
                with db:
                    db.execute(
                        "UPDATE settlement_jobs SET state='settled',payload=NULL WHERE operation=?",
                        (op,),
                    )
            return True
