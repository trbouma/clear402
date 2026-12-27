"""Optional pay-before-inference checkout. One process, one dedicated Acorn."""

import asyncio
import hashlib
import json
import logging
import re
import sqlite3
import time
from contextlib import closing, suppress

import qrcode
from acorn.payment_request import decode_payment_request
from aiohttp import ClientConnectorError, web

from . import briefings, conversation, gdelt, prepaid
from . import lightning as ln
from .routes import MAX_SATS
from .settlement import matches

LOG = logging.getLogger(__name__)
WINDOW = 300
GRACE = 120


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def checkout_key(request):
    values = request.headers.getall("X-Clear402-Checkout", [])
    if len(values) != 1 or not re.fullmatch("[0-9a-f]{32}", values[0]):
        raise web.HTTPBadRequest()
    return digest(values[0])


def matrix(code):
    qr = qrcode.QRCode(border=4)
    qr.add_data(code)
    qr.make(fit=True)
    return ["".join("1" if bit else "0" for bit in line) for line in qr.get_matrix()]


def exact(item, row, policy, *, preview=False):
    return (
        item.get("payment_request_id") == row["request_id"]
        and item.get("amount") == policy.price
        and item.get("unit") == policy.unit
        and item.get("keyset_ids") == [policy.keyset]
        and (
            item.get("mints") == [policy.mint]
            if preview
            else item.get("mint") == policy.mint
        )
    )


class Checkout:
    def __init__(
        self,
        database,
        wallet,
        wallet_lock,
        cipher,
        routes,
        infer,
        stub,
        lightning_mint="",
        history_turns=conversation.DEFAULT_TURNS,
        *, retired=(),
    ):
        self.database = database
        self.history_turns = history_turns
        self.wallet = wallet
        self.lock = wallet_lock
        self.cipher = cipher
        self.routes = routes
        self.retired = retired
        self.infer = infer
        self.stub = stub
        self.wake = asyncio.Event()
        self.stop = False
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS qr_orders (
                    id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,
                    created INTEGER NOT NULL, terms TEXT NOT NULL, model TEXT NOT NULL,
                    stub INTEGER NOT NULL, code TEXT NOT NULL, payload BLOB,
                    state TEXT NOT NULL, event TEXT UNIQUE, answer BLOB,
                    attempts INTEGER NOT NULL DEFAULT 0, due INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS qr_queue ON qr_orders(state, due);
            """)

        self.lightning = ln.Lightning(self, lightning_mint) if lightning_mint else None

    def connect(self):
        db = sqlite3.connect(self.database)
        db.row_factory = sqlite3.Row
        return db

    def seal(self, key, text):
        return self.cipher.encrypt(json.dumps([key, text]).encode())

    def read(self, key, payload):
        bound, text = json.loads(self.cipher.decrypt(payload))
        if bound != key:
            raise ValueError("Wrong checkout")
        return text

    def response(self, row, *, show=False):
        state = row["state"]
        remaining = row["created"] + WINDOW - int(time.time())
        result = {"state": state, "reference": row["request_id"]}
        _, pack = prepaid.unpack(row)
        if pack:
            result["requests"] = pack["requests"]
        if row["request_id"].startswith("ln-"):
            result["lightning_sats"] = ln.order_amount(row)
            if state == "waiting":
                with closing(self.connect()) as db:
                    info = (
                        db.execute(
                            "SELECT mint,deadline FROM lightning_quotes WHERE id=?",
                            (row["id"],),
                        ).fetchone()
                        if self.lightning
                        else None
                    )
                if not info or info["mint"] != self.lightning.mint:
                    return web.json_response({**result, "state": "review"})
                remaining = min(remaining, info["deadline"] - int(time.time()))
        if state == "waiting":
            if not self.configured(row):
                return web.json_response({**result, "state": "review"})
            result["seconds"] = max(0, remaining)
            if show and remaining > 0:
                if not pack:
                    prompt = self.read(row["id"], row["payload"])
                    if isinstance(prompt, dict) and "briefing" in prompt:
                        result["edition_id"] = prompt["briefing"]["edition_id"]
                    else:
                        result["message"] = (
                            prompt["message"] if isinstance(prompt, dict) else prompt
                        )
                result["matrix"] = matrix(
                    row["code"].upper() if "lightning_sats" in result else row["code"]
                )
        if state == "complete" and not pack:
            result["detail"] = self.read("answer:" + row["id"], row["answer"])
        return web.json_response(result)

    async def create(self, request, policy, *, lightning=False):
        if lightning and policy.lightning_sats is None:
            raise web.HTTPForbidden(text="Lightning is unavailable for this model")
        key = checkout_key(request)
        model = self.routes[policy]
        pack = None
        try:
            data = await request.json()
            if not isinstance(data, dict):
                raise TypeError
            if "requests" in data:
                if self.stub:
                    raise ValueError
                pack = prepaid.purchase(request, data, policy, model)
                prompt = None
                fields = {"requests": pack["requests"]}
            else:
                history = conversation.validate_history(
                    data.pop("history", []), self.history_turns
                )
                message = data["message"].strip()
                message.encode("utf-8")
                if not 1 <= len(message) <= 500:
                    raise ValueError
                fields = {"message": message}
                prompt = (
                    {"message": message, "history": history} if history else message
                )
        except (ValueError, KeyError, TypeError, AttributeError):
            raise web.HTTPBadRequest() from None
        n = pack["requests"] if pack else 1
        if lightning and policy.lightning_sats * n > MAX_SATS:
            raise web.HTTPBadRequest()
        amount = (
            {"sats": policy.lightning_sats * n}
            if lightning
            else {"price": policy.price * n, "keyset": policy.keyset}
        )
        if type(data.get("sats" if lightning else "price")) is not int or data != {
            **fields,
            **amount,
            "model": "Scripted reply" if self.stub else model,
        }:
            raise web.HTTPConflict()
        if lightning:
            if self.lightning.creating.locked():
                raise web.HTTPTooManyRequests()
            async with self.lightning.creating:
                return await self.reserve(
                    key, policy, prompt, model, pack, lightning=True
                )
        return await self.reserve(key, policy, prompt, model, pack, lightning=False)

    async def reserve(self, key, policy, prompt, model, pack, *, lightning):
        terms = json.dumps({**policy.terms(), **({"prepaid": pack} if pack else {})})
        n = pack["requests"] if pack else 1
        policy = prepaid.total(policy, n)
        with closing(self.connect()) as db, db:
            row = db.execute("SELECT * FROM qr_orders WHERE id=?", (key,)).fetchone()
            if row:
                if (
                    row["request_id"].startswith("ln-") != lightning
                    or row["terms"] != terms
                    or row["model"] != model
                    or row["stub"] != self.stub
                    or not row["payload"]
                    or self.read(key, row["payload"]) != prompt
                ):
                    raise web.HTTPConflict()
                return self.response(row, show=True)
            if model in self.retired:
                raise web.HTTPGone()
            if (
                db.execute(
                    """SELECT count(*) FROM qr_orders
                    WHERE state IN ('waiting','accepting','paid','running')
                    AND (request_id LIKE 'ln-%') = ?""",
                    (lightning,),
                ).fetchone()[0]
                >= 64
            ):
                raise web.HTTPTooManyRequests()
            if lightning:
                try:
                    sats = policy.lightning_sats * n
                    invoice = (
                        await ln.new_invoice(self.lightning.mint, sats)
                        if pack or sats != ln.SATS
                        else await ln.new_invoice(self.lightning.mint)
                    )
                    code, quote, reference, deadline = ln.validate(invoice, sats)
                except Exception:  # noqa: BLE001 - reject malformed or unavailable mint responses
                    raise web.HTTPServiceUnavailable() from None
            else:
                try:
                    code = self.wallet.create_payment_request(
                        policy.price,
                        unit=policy.unit,
                        mint=policy.mint,
                        single_use=True,
                        description="Clear402 chat",
                        relays=[self.wallet.home_relay],
                        encoding="B",
                    )
                    decoded = decode_payment_request(code)
                    if not (
                        decoded.payment_id
                        and decoded.single_use
                        and decoded.amount == policy.price
                        and decoded.mints == (policy.mint,)
                        and decoded.unit == policy.unit
                        and decoded.transports
                    ):
                        raise ValueError
                except (ValueError, TypeError, OverflowError):
                    raise web.HTTPServiceUnavailable() from None
                reference = decoded.payment_id
            try:
                db.execute(
                    """INSERT INTO qr_orders
                    (id,request_id,created,terms,model,stub,code,payload,state)
                    VALUES (?,?,?,?,?,?,?,?,'waiting')""",
                    (
                        key,
                        reference,
                        int(time.time()),
                        terms,
                        model,
                        self.stub,
                        code,
                        self.seal(key, prompt),
                    ),
                )
                if lightning:
                    db.execute(
                        "INSERT INTO lightning_quotes(id,mint,quote,deadline) VALUES (?,?,?,?)",
                        (
                            key,
                            self.lightning.mint,
                            self.seal("quote:" + key, quote),
                            deadline,
                        ),
                    )
                    db.execute(
                        "UPDATE qr_orders SET event=? WHERE id=?",
                        ("ln-" + digest(quote), key),
                    )
                saved = db.execute(
                    "SELECT * FROM qr_orders WHERE id=?", (key,)
                ).fetchone()
            except sqlite3.IntegrityError:
                raise web.HTTPConflict() from None
        self.wake.set()
        return self.response(saved, show=True)

    async def status(self, request):
        key = checkout_key(request)
        with closing(self.connect()) as db, db:
            if request.method == "POST":
                # Only a definite pre-dispatch failure can be retried.
                db.execute(
                    "UPDATE qr_orders SET state='paid' WHERE id=? AND state='retry'",
                    (key,),
                )
                self.wake.set()
            row = db.execute("SELECT * FROM qr_orders WHERE id=?", (key,)).fetchone()
            if not row:
                raise web.HTTPNotFound()
            return self.response(
                row, show=request.headers.get("X-Clear402-Show") == "1"
            )

    async def lifecycle(self, app):
        with closing(self.connect()) as db, db:
            # A crash during inference has an unknown outcome. Never auto-replay.
            db.execute("UPDATE qr_orders SET state='review' WHERE state='running'")
        tasks = [
            asyncio.create_task(self.run(fn)) for fn in (self.collect, self.dispatch)
        ]
        if self.lightning:
            tasks.append(asyncio.create_task(self.run(self.lightning.collect)))
        try:
            yield
        finally:
            self.stop = True
            self.wake.set()
            await asyncio.gather(*tasks)

    async def run(self, step):
        while not self.stop:
            try:
                if await step():
                    continue
            except Exception:  # noqa: BLE001 - Keep the worker alive without logging sensitive data.
                LOG.warning("QR %s unavailable", step.__name__)
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.wake.wait(), 3)
            self.wake.clear()

    def configured(self, row):
        policy, _ = prepaid.unpack(row)
        return self.routes.get(policy) == row["model"] and row["stub"] == self.stub

    async def collect(self):
        now = int(time.time())
        with closing(self.connect()) as db:
            with db:
                db.execute(
                    """UPDATE qr_orders SET state='expired',payload=NULL,code=''
                              WHERE state='waiting' AND request_id NOT LIKE 'ln-%' AND created<=?""",
                    (now - WINDOW - GRACE,),
                )
            row = db.execute(
                "SELECT * FROM qr_orders WHERE state='accepting' AND request_id NOT LIKE 'ln-%' AND due<=? ORDER BY due,created LIMIT 1",
                (now,),
            ).fetchone()
            if row:
                try:
                    if not self.configured(row):
                        raise ValueError
                    async with self.lock, asyncio.timeout(60):
                        await self.accept(row)
                except Exception:  # noqa: BLE001 - Reconcile ambiguous wallet outcomes.
                    # Reconcile only this bound event, never a different payment.
                    attempts = row["attempts"] + 1
                    with db:
                        db.execute(
                            "UPDATE qr_orders SET attempts=?,due=?,state=? WHERE id=?",
                            (
                                attempts,
                                time.time() + 5 * 2**attempts,
                                "review" if attempts >= 5 else "accepting",
                                row["id"],
                            ),
                        )
                else:
                    with db:
                        db.execute(
                            "UPDATE qr_orders SET state='paid' WHERE id=?", (row["id"],)
                        )
                    self.wake.set()
                return True

            waiting = {
                r["request_id"]: r
                for r in db.execute(
                    "SELECT * FROM qr_orders WHERE state='waiting' AND request_id NOT LIKE 'ln-%'"
                )
            }
            if not waiting:
                return False
            # One read-only inbox query for all outstanding checkouts. Unrelated
            # notes must never be staged, accepted or skipped by a cursor update.
            async with self.lock, asyncio.timeout(25):
                result = await self.wallet.sweep_clear_transfers(
                    relays=[self.wallet.home_relay],
                    since=min(r["created"] for r in waiting.values()) - 60,
                    preview_only=True,
                    advance_cursor=False,
                    limit=100,
                    max_pages=5,
                )
            found = False
            for item in result["previewed"]:
                ref = item.get("payment_request_id")
                row = waiting.get(ref) if isinstance(ref, str) else None
                if not row or not self.configured(row):
                    continue
                policy = prepaid.receipt_policy(row)
                event = item.get("event_id")
                if not (
                    isinstance(event, str)
                    and re.fullmatch("[a-f0-9]{64}", event)
                    and exact(item, row, policy, preview=True)
                    and type(item.get("timestamp")) is int
                    and row["created"] - 60
                    <= item.get("timestamp", 0)
                    <= row["created"] + WINDOW + GRACE
                ):
                    continue
                with db:
                    if db.execute(
                        "SELECT 1 FROM purchases WHERE event=?", (event,)
                    ).fetchone():
                        continue
                    found |= bool(
                        db.execute(
                            """UPDATE OR IGNORE qr_orders SET event=?,state='accepting'
                         WHERE id=? AND state='waiting'""",
                            (event, row["id"]),
                        ).rowcount
                    )
            return found

    async def accept(self, row):
        event = row["event"]
        policy = prepaid.receipt_policy(row)
        receipts = await self.wallet.get_clear_receipts()
        receipt = next((r for r in receipts if r.get("event_id") == event), None)
        if receipt is None:
            await self.wallet.sweep_clear_transfers(
                event_id=event,
                relays=[self.wallet.home_relay],
                advance_cursor=False,
                since=0,
            )
            (receipt,) = [
                r
                for r in await self.wallet.get_clear_receipts()
                if r.get("event_id") == event
            ]
        if not exact(receipt, row, policy) or receipt["status"] not in (
            "accepted",
            "pending",
        ):
            raise ValueError
        if receipt["status"] == "pending" and not matches(
            await self.wallet.accept_pending_clear_receipt(event), event, policy
        ):
            raise ValueError
        history = await self.wallet.get_clear_transaction_history(operation="accept")
        if not any(
            h.get("source_event") == event
            and h.get("direction") == "in"
            and h.get("operation") == "accept"
            and h.get("mint") == policy.mint
            and h.get("unit") == policy.unit
            and h.get("amount") == policy.price
            for h in history
        ):
            raise ValueError

    async def dispatch(self):
        with closing(self.connect()) as db:
            with db:
                row = db.execute(
                    "SELECT * FROM qr_orders WHERE state='paid' ORDER BY created LIMIT 1"
                ).fetchone()
                if not row:
                    return False
                if not self.configured(row):
                    db.execute(
                        "UPDATE qr_orders SET state='review' WHERE id=?", (row["id"],)
                    )
                    return True
                _, pack = prepaid.unpack(row)
                if pack:
                    prepaid.grant(db, "qr:" + row["id"], pack)
                    db.execute(
                        "UPDATE qr_orders SET state='complete',payload=NULL,code='' WHERE id=?",
                        (row["id"],),
                    )
                    return True
                if not db.execute(
                    "UPDATE qr_orders SET state='running' WHERE id=? AND state='paid'",
                    (row["id"],),
                ).rowcount:
                    return False
            key = row["id"]
            try:
                prompt = self.read(key, row["payload"])
                async with asyncio.timeout(95):
                    if isinstance(prompt, dict) and "briefing" in prompt:
                        # Only a server-prepared encrypted order can select this path.
                        policy, _ = prepaid.unpack(row)
                        route = prompt["briefing"].get("route", briefings.ROUTE)
                        expected = {briefings.ROUTE: briefings.MODEL, gdelt.ROUTE: gdelt.MODEL}
                        if policy.route_id != route or route not in expected or row["model"] != expected[route]:
                            raise ValueError
                        answer = await briefings.generate(prompt["briefing"])
                    else:
                        message = prompt["message"] if isinstance(prompt, dict) else prompt
                        history = prompt["history"] if isinstance(prompt, dict) else []
                        answer = await conversation.respond(
                            self.infer, row["model"], message, history
                        )
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError
                encoded = self.seal("answer:" + key, answer)
            except (ClientConnectorError, gdelt.RateLimited):
                with db:
                    db.execute("UPDATE qr_orders SET state='retry' WHERE id=?", (key,))
            except Exception:  # noqa: BLE001 - Do not replay ambiguous model failures.
                with db:
                    db.execute("UPDATE qr_orders SET state='review' WHERE id=?", (key,))
            else:
                with db:
                    db.execute(
                        "UPDATE qr_orders SET state='complete',answer=?,payload=NULL WHERE id=?",
                        (encoded, key),
                    )
            return True
