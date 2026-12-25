"""Opt-in Clear and sat tender splitting for paid API requests."""

import base64
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from acorn.cash_split import CashSplitJournal
from acorn.clear_split import ClearSplitJournal
from acorn.models import TokenV3, TokenV3Token
from acorn.token_codec import encode_cashu_token
from aiohttp import ClientSession, ClientTimeout, web
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .cash import CashPolicy
from .settlement import fingerprint

# One active SmartThing token plus up to eight reserves. Keep the existing
# Acorn token size bound even if a proxy accepts much larger HTTP fields.
MAX_TOKENS = 9
MAX_PAYMENT_BYTES = 8192


def combine(policy, field):
    """Repackage compatible proofs locally. Only the normal split spends them."""
    if len(field) > MAX_PAYMENT_BYTES:
        raise ValueError("Payment too large")
    parts = [item.strip(" \t") for item in field.split(",")]
    if not 2 <= len(parts) <= MAX_TOKENS:
        raise ValueError("Invalid token count")
    proofs = []
    groups = {}
    seen = set()
    for part in parts:
        # Validate *each* envelope before deduplication. Even a copy of an
        # earlier proof must not smuggle in a different CMU, mint or keyset.
        current = policy.token_proofs(part)
        by_secret = {p.secret: p for p in current}
        identities = frozenset(by_secret)
        if identities in groups:
            # Ignore memo, padding and proof order, but never a change to
            # the amount, signature, witness or other proof data.
            if groups[identities] != by_secret:
                raise ValueError("Conflicting copies of a token")
            continue
        if not seen.isdisjoint(identities):
            raise ValueError("Partially overlapping tokens")
        groups[identities] = by_secret
        seen.update(identities)
        proofs.extend(current)
    if len(proofs) > 128:
        raise ValueError("Too many proofs")
    # Preserve proof order, DLEQ and witnesses. Never forward input memos.
    combined = encode_cashu_token(
        TokenV3(
            token=[TokenV3Token(mint=policy.mint, proofs=proofs)], unit=policy.unit
        ),
        "cashuB",
    )
    # Bind the original ordered envelopes too, even if re-encoding would
    # drop a changed memo or erase the boundary between two input tokens.
    return combined, digest("multi-token-v1", parts)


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
    # Keep unnamed policies unchanged: route_id participates in retry hashes,
    # QR orders and prepaid passes. Never apply one limit to multiple mints.
    selectors = {}
    for policy in routes:
        selector = policy.route_id or f"default:{policy.unit}"
        selectors.setdefault(selector, []).append(policy)
    for item in setting.split(","):
        name, _, amount = item.strip().partition("=")
        if len(selectors.get(name, ())) != 1 or not re.fullmatch(
            "[1-9][0-9]{0,15}", amount
        ):
            raise ValueError(
                "Expected a unique route=maximum or default:CMU=maximum in CLEAR402_CHANGE_LIMITS"
            )
        policy = selectors[name][0]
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
        and active[0]["input_fee_ppk"] == getattr(policy, "input_fee_ppk", 0)
    )


def open_journal(database, secret, *, sats=False):
    """Tie one encrypted Acorn journal to this receipt DB and receiver key."""
    path = Path(str(database) + (".cash.splits" if sats else ".splits"))
    table = "cash_split_config" if sats else "split_config"
    journal_type = CashSplitJournal if sats else ClearSplitJournal
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            f"CREATE TABLE IF NOT EXISTS {table} (id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS split_keys (retry TEXT PRIMARY KEY, operation TEXT NOT NULL UNIQUE, "
            "mint TEXT NOT NULL, unit TEXT NOT NULL, keyset TEXT NOT NULL, price INTEGER NOT NULL)"
        )
        row = db.execute(f"SELECT salt FROM {table} WHERE id=1").fetchone()
        salt = row[0] if row else os.urandom(32)
        key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            info=b"clear402/cash/v1" if sats else b"clear402/change/v1",
        ).derive(secret.encode())
        journal = journal_type(path, base64.urlsafe_b64encode(key), create=row is None)
        if not row:
            db.execute(f"INSERT INTO {table} VALUES(1,?)", (salt,))
        return journal


@dataclass(frozen=True)
class Offer:
    model: str
    limit: int
    quote: str
    journal: ClearSplitJournal | CashSplitJournal
    cash: CashPolicy | None = None

    @classmethod
    def build(cls, policy, model, limit, journal):
        return cls(
            model,
            limit,
            digest("change-v1", model, policy.terms(), limit),
            journal,
            policy if isinstance(policy, CashPolicy) else None,
        )

    def describe(self):
        offer = {
            "max_tender": self.limit,
            "quote": self.quote,
            "max_tokens": MAX_TOKENS,
            "max_payment_bytes": MAX_PAYMENT_BYTES,
        }
        if self.cash:
            offer.update(
                input_fee_ppk=self.cash.input_fee_ppk, max_fee=self.cash.max_fee
            )
        return offer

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
        if self.cash:
            fee = self.cash.fee(len(proofs))
            if (
                fee > self.cash.max_fee
                or sum(p.amount for p in proofs) <= policy.price + fee
                or any(
                    p.amount & (p.amount - 1)
                    or p.secret.lstrip().startswith(("[", "{"))
                    for p in proofs
                )
            ):
                raise ValueError(
                    "Require ordinary sat proofs and positive change after fees"
                )
        return proofs

    async def confirm(
        self, db, wallet, operation, token, policy, proofs, answer, *, completed=False
    ):
        if completed and self.journal.status(wallet, operation) != "complete":
            raise RuntimeError("Missing completed split")
        args = {
            "mint": policy.mint,
            "keyset": policy.keyset,
            "price": policy.price,
            "max_tender": self.limit,
            "request_digest": operation,
        }
        fee = 0
        if self.cash:
            fee = self.cash.fee(len(proofs))
            result = await wallet.accept_cash_payment_with_change(
                self.journal, operation, token, max_fee=fee, **args
            )
            if (
                type(result.fee) is not int
                or result.fee != fee
                or not result.proof_event_ids
            ):
                raise ValueError("Unexpected Cashu fee or proof events")
            event = result.proof_event_ids[0]
        else:
            result = await wallet.accept_clear_payment_with_change(
                self.journal, operation, token, unit=policy.unit, **args
            )
            event = result.proof_event_id
        received = sum(p.amount for p in proofs)
        change = received - policy.price - fee
        if (
            (result.mint, result.unit, result.keyset)
            != (policy.mint, policy.unit, policy.keyset)
            or (result.received, result.charged, result.change)
            != (received, policy.price, change)
            or not event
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
                    (event, answer, operation),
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
                    **({"fee": fee} if self.cash else {}),
                    "change": change,
                    "change_token": result.change_token,
                },
            },
            headers={"Cache-Control": "no-store"},
        )
