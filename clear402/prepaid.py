"""Tab-held bearer access to route-specific, prepaid model requests."""

import asyncio
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from dataclasses import replace

from aiohttp import web

from . import conversation
from .routes import Policy

MAX_REQUESTS = 20


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def secret(request, header):
    values = request.headers.getall(header, [])
    if len(values) != 1 or not re.fullmatch("[a-f0-9]{32}", values[0]):
        raise web.HTTPBadRequest()
    return values[0]


def account(request, policy, model):
    return digest([secret(request, "X-Clear402-Pass"), policy.terms(), model])


def purchase(request, data, policy, model):
    n = data.get("requests")
    if type(n) is not int or not 2 <= n <= MAX_REQUESTS or n * policy.price > 2**53 - 1:
        raise web.HTTPBadRequest()
    return {"requests": n, "account": account(request, policy, model)}


def unpack(row):
    terms = json.loads(row["terms"])
    pack = terms.pop("prepaid", None)
    return Policy(**terms), pack


def receipt_policy(row):
    policy, pack = unpack(row)
    return total(policy, pack["requests"]) if pack else policy


def total(policy, n):
    return replace(policy, price=policy.price * n)


def grant(db, source, pack):
    db.execute(
        """INSERT INTO prepaid_grants(source,account,quantity)
                  VALUES (?,?,?) ON CONFLICT(source) DO NOTHING""",
        (source, pack["account"], pack["requests"]),
    )


def balance(db, owner):
    return db.execute(
        """SELECT
       (SELECT coalesce(sum(quantity),0) FROM prepaid_grants WHERE account=?)
       - (SELECT count(*) FROM prepaid_answers WHERE account=?)""",
        (owner, owner),
    ).fetchone()[0]


class Prepaid:
    def __init__(
        self, database, cipher, models, infer, select, settle, lock, history_turns, *, retired=()
    ):
        self.database = database
        self.cipher = cipher
        self.models = models
        self.retired = retired
        self.infer = infer
        self.select = select
        self.settle = settle
        self.lock = lock
        self.history_turns = history_turns
        self.inflight = set()
        with closing(sqlite3.connect(database)) as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS prepaid_grants (
                source TEXT PRIMARY KEY, account TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0));
              CREATE INDEX IF NOT EXISTS grant_owner ON prepaid_grants(account);
              CREATE TABLE IF NOT EXISTS prepaid_answers (
                operation TEXT PRIMARY KEY, account TEXT NOT NULL, prompt TEXT NOT NULL, answer BLOB NOT NULL);
              CREATE INDEX IF NOT EXISTS answer_owner ON prepaid_answers(account);
            """)

    def route(self, request):
        policy = self.select(request)
        if policy is None:
            raise web.HTTPBadRequest()
        return policy, self.models[policy]

    async def status(self, request):
        policy, model = self.route(request)
        owner = account(request, policy, model)
        with closing(sqlite3.connect(self.database)) as db:
            return web.json_response({"remaining": balance(db, owner)})

    async def buy(self, request):
        policy, model = self.route(request)
        try:
            data = await request.json()
            if not isinstance(data, dict):
                raise TypeError
            pack = purchase(request, data, policy, model)
            priced = total(policy, pack["requests"])
            if type(data.get("price")) is not int or data != {
                "requests": pack["requests"],
                "model": model,
                "keyset": policy.keyset,
                "price": priced.price,
            }:
                raise web.HTTPConflict()
            tokens = request.headers.getall("X-Cashu", [])
            if not tokens and model in self.retired:
                raise web.HTTPGone()
            if not tokens:
                return web.json_response(
                    {"detail": "Payment required"},
                    status=402,
                    headers={"X-Cashu": priced.challenge()},
                )
            if len(tokens) != 1:
                raise ValueError
            proofs = priced.validate(tokens[0])
        except (ValueError, TypeError, KeyError, AttributeError, IndexError):
            raise web.HTTPBadRequest() from None
        operation = digest(["prepay", pack, secret(request, "Idempotency-Key")])
        async with self.lock:
            try:
                result = await self.settle(
                    operation, tokens[0], None, priced, proofs, [], pack,
                    retired_purchase=model in self.retired,
                )
            except sqlite3.IntegrityError:
                raise web.HTTPConflict() from None
            except Exception:  # noqa: BLE001 - avoid leaking wallet errors
                raise web.HTTPServiceUnavailable() from None
        if result.status != 200:
            return result
        return await self.status(request)

    async def chat(self, request):
        policy, model = self.route(request)
        owner = account(request, policy, model)
        op = digest([owner, secret(request, "Idempotency-Key")])
        try:
            data = await request.json()
            if (
                not isinstance(data, dict)
                or set(data) - {"message", "history", "model"}
                or data.get("model") != model
                or "X-Cashu" in request.headers
            ):
                raise ValueError
            message = data["message"].strip()
            message.encode()
            if not 1 <= len(message) <= 500:
                raise ValueError
            history = conversation.validate_history(
                data.get("history", []), self.history_turns
            )
        except (KeyError, AttributeError, ValueError, TypeError):
            raise web.HTTPBadRequest() from None
        prompt = digest([message, history])
        with closing(sqlite3.connect(self.database)) as db:
            saved = db.execute(
                "SELECT prompt,answer FROM prepaid_answers WHERE operation=?", (op,)
            ).fetchone()
            left = balance(db, owner)
            if saved:
                if saved[0] != prompt:
                    raise web.HTTPConflict()
                return web.json_response(
                    {
                        "detail": self.cipher.decrypt(saved[1]).decode(),
                        "remaining": left,
                    }
                )
            if not left:
                return web.json_response(
                    {"remaining": 0},
                    status=402,
                    headers={"X-Cashu": policy.challenge()},
                )
            # One in-flight answer per balance in the single-process gateway.
            # No SQLite transaction is held open while waiting for the model.
            if owner in self.inflight:
                raise web.HTTPConflict()
            self.inflight.add(owner)
            try:
                async with asyncio.timeout(95):
                    answer = await conversation.respond(
                        self.infer, model, message, history
                    )
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if balance(db, owner) < 1:
                        raise web.HTTPConflict()
                    db.execute(
                        "INSERT INTO prepaid_answers VALUES (?,?,?,?)",
                        (op, owner, prompt, self.cipher.encrypt(answer.encode())),
                    )
            except web.HTTPException:
                raise
            except Exception:  # noqa: BLE001 - no answer saved, no request consumed
                raise web.HTTPBadGateway() from None
            finally:
                self.inflight.remove(owner)
            return web.json_response(
                {"detail": answer, "remaining": balance(db, owner)}
            )
