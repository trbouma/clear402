"""Opt-in Clear tender splitting for paid chat completions only."""

import base64
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from acorn.clear_split import ClearSplitJournal
from aiohttp import ClientSession, ClientTimeout, web
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .settlement import fingerprint


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def reserve_proofs(db, operation, policy, proofs):
    db.executemany(
        "INSERT INTO submitted_proofs VALUES (?,?)",
        [(fingerprint(policy.mint, p.secret), operation) for p in proofs],
    )


def limits_for(routes, setting):
    limits = {}
    if not setting:
        return limits
    named = {p.route_id: p for p in routes if p.route_id}
    for item in setting.split(","):
        name, _, amount = item.strip().partition("=")
        if name not in named or not re.fullmatch("[1-9][0-9]{0,15}", amount):
            raise ValueError("Expected named-route=maximum in CLEAR402_CHANGE_LIMITS")
        policy = named[name]
        if policy in limits or not policy.price < int(amount) <= 2**53 - 1:
            raise ValueError("Expected one change limit above the price per route")
        limits[policy] = int(amount)
    return limits


async def eligible(policy):
    """Check public mint metadata before inference. Acorn rechecks before spending."""
    async with ClientSession(timeout=ClientTimeout(total=8)) as client:

        async def read(path):
            async with client.get(policy.mint + path, allow_redirects=False) as r:
                if r.status != 200:
                    raise ValueError("Mint metadata unavailable")
                return await r.json()

        info = await read("/v1/info")
        rows = (await read("/v1/keysets"))["keysets"]
    active = [
        r for r in rows if r.get("active") is True and r.get("unit") == policy.unit
    ]
    return (
        info["nuts"]["9"]["supported"] is True
        and len(active) == 1
        and active[0]["id"] == policy.keyset
        and type(active[0].get("input_fee_ppk")) is int
        and active[0]["input_fee_ppk"] == 0
    )


def open_journal(database, secret):
    """Tie one encrypted Acorn journal to this receipt DB and receiver key."""
    path = Path(str(database) + ".splits")
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS split_config (id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS split_keys (retry TEXT PRIMARY KEY, operation TEXT NOT NULL UNIQUE, "
            "mint TEXT NOT NULL, unit TEXT NOT NULL, keyset TEXT NOT NULL, price INTEGER NOT NULL)"
        )
        row = db.execute("SELECT salt FROM split_config WHERE id=1").fetchone()
        salt = row[0] if row else os.urandom(32)
        key = HKDF(
            algorithm=hashes.SHA256(), length=32, salt=salt, info=b"clear402/change/v1"
        ).derive(secret.encode())
        journal = ClearSplitJournal(
            path, base64.urlsafe_b64encode(key), create=row is None
        )
        if not row:
            db.execute("INSERT INTO split_config VALUES(1,?)", (salt,))
        return journal


@dataclass(frozen=True)
class Offer:
    model: str
    limit: int
    quote: str
    journal: ClearSplitJournal

    @classmethod
    def build(cls, policy, model, limit, journal):
        return cls(
            model, limit, digest("change-v1", model, policy.terms(), limit), journal
        )

    def describe(self):
        return {"max_tender": self.limit, "quote": self.quote}

    def validate(self, policy, token):
        proofs = policy.token_proofs(token)
        if (
            not policy.price < sum(p.amount for p in proofs) <= self.limit
            or len(proofs) > 128
            or any(
                p.witness or not re.fullmatch(r"0[23][0-9a-f]{64}", p.C) for p in proofs
            )
        ):
            raise ValueError("Expected overpayment within the advertised limit")
        return proofs

    async def confirm(
        self, db, wallet, operation, token, policy, proofs, answer, *, completed=False
    ):
        if completed and self.journal.status(wallet, operation) != "complete":
            raise RuntimeError("Missing completed split")
        result = await wallet.accept_clear_payment_with_change(
            self.journal,
            operation,
            token,
            mint=policy.mint,
            unit=policy.unit,
            keyset=policy.keyset,
            price=policy.price,
            max_tender=self.limit,
            request_digest=operation,
        )
        received = sum(p.amount for p in proofs)
        change = received - policy.price
        if (
            (result.mint, result.unit, result.keyset)
            != (policy.mint, policy.unit, policy.keyset)
            or (result.received, result.charged, result.change)
            != (received, policy.price, change)
            or not result.proof_event_id
        ):
            raise ValueError("Unexpected split receipt")
        returned = policy.token_proofs(result.change_token)
        if sum(p.amount for p in returned) != change or {
            p.secret for p in proofs
        }.intersection(p.secret for p in returned):
            raise ValueError("Invalid change")
        if not completed:
            with db:
                db.execute(
                    "UPDATE purchases SET event=?,result=? WHERE operation=?",
                    (result.proof_event_id, answer, operation),
                )
                db.execute(
                    "DELETE FROM pending_answers WHERE operation=?", (operation,)
                )
                db.execute(
                    "INSERT INTO dispatches VALUES (?,?)", (operation, self.model)
                )
        # The bearer token lives only in Acorn's encrypted journal and this response.
        return web.json_response(
            {
                "detail": answer,
                "settlement": "settled",
                "payment": {
                    "mint": policy.mint,
                    "unit": policy.unit,
                    "keyset": policy.keyset,
                    "received": received,
                    "charged": policy.price,
                    "change": change,
                    "change_token": result.change_token,
                },
            },
            headers={"Cache-Control": "no-store"},
        )
