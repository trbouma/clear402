"""One fixed-price PNG against a Clear Brazil session. No public file URLs."""

import asyncio
import base64
import hashlib
import io
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing, suppress
from dataclasses import replace

from aiohttp import ClientSession, ClientTimeout, web

from . import change, funding, hosted
from .completions import error
from .funding import Failure, digest, require, verified
from .sessions import SESSION_CREDIT, describe, unauthorized

MODEL = "openrouter://openai/gpt-image-2"
CATALOGUE = "/v1/images/models"
POST = "/v1/images/generations"
WINDOW = 86400
MAX_BYTES = 6 * 1024 * 1024
SETTINGS = {
    "size": "1024x1024",
    "quality": "low",
    "n": 1,
    "output_format": "png",
    "response_format": "b64_json",
}


def validate_image(data):
    from PIL import Image

    if (
        data.get("error")
        or not isinstance(data.get("data"), list)
        or data.get("model", MODEL.split("://")[1]) != MODEL.split("://")[1]
    ):
        raise ValueError
    (item,) = data["data"]
    if item.get("media_type", "image/png") != "image/png":
        raise ValueError
    raw = base64.b64decode(item["b64_json"], validate=True)
    if len(raw) > MAX_BYTES or not raw.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82"):
        raise ValueError
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        if image.size != (1024, 1024) or image.is_animated:
            raise ValueError
        image.verify()
    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        image.load()
    return raw


async def generate(prompt):
    headers, _ = hosted.settings("openrouter")
    payload = dict(model=MODEL.split("://")[1], prompt=prompt, **SETTINGS)
    async with (
        ClientSession(timeout=ClientTimeout(total=150, connect=10)) as client,
        client.post(
            hosted.APIS["openrouter"] + "/images/generations",
            json=payload,
            headers=headers,
            allow_redirects=False,
        ) as r,
    ):
        if r.status != 200:
            raise ValueError
        body = await funding.read(r.content, MAX_BYTES * 4 // 3 + 65536)
    return await asyncio.to_thread(validate_image, body)


def install(app, inference, database, changes, price):
    # Removing the offer freezes new sales. Existing receipts remain retrievable
    # and a reserved purchase can settle using its original price.
    if not price:
        with closing(sqlite3.connect(database)) as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='session_images'"
            ).fetchone():
                return None
    candidates = [
        o
        for p, o in changes.items()
        if not o.cash
        and (p.mint, p.unit, p.keyset)
        == (funding.CREDIT.mint, funding.CREDIT.unit, funding.CREDIT.keyset)
    ]
    if not candidates:
        if not price:
            return None
        raise ValueError("Image sessions require Inference Credit change support")
    # Use the same encrypted split journal and tender capacity as the session.
    limit = max(
        (m.tender_limit for m in inference.group(funding.TERMS).values()),
        default=max(o.limit for o in candidates),
    )
    offer = replace(
        candidates[0], model=MODEL, limit=min(limit, funding.INFERENCE_QUOTE_MAX)
    )
    if price:
        hosted.settings("openrouter")
        if not re.fullmatch(r"[1-9][0-9]{0,4}", price) or int(price) > min(
            10000, offer.limit
        ):
            raise ValueError("Invalid image price or Inference Credit tender limit")
    images = Images(inference, database, offer, int(price or 0))
    inference.images = images
    app.router.add_post(POST, images.handle)
    app.router.add_get(CATALOGUE, images.handle, allow_head=False)
    app.cleanup_ctx.append(images.cleanup)
    return images.terms if price else None


class Images:
    def __init__(self, inference, database, offer, price):
        self.engine = inference
        self.store = inference.store
        self.database = database
        self.offer = offer
        self.price = price
        self.terms = dict(
            **funding.TERMS,
            model=MODEL,
            provider="openrouter",
            price=price,
            max_tender=offer.limit,
            download_seconds=WINDOW,
            max_prompt_chars=1500,
            **SETTINGS,
        )
        self.terms["rate_version"] = change.digest("session-image-v1", self.terms)
        self.active = 0
        with closing(sqlite3.connect(database)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS session_images (
                operation TEXT PRIMARY KEY, sealed BLOB NOT NULL, expires INTEGER,
                creation TEXT NOT NULL, request TEXT NOT NULL)""")

    def expire(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            # A crash between the session commit and expiry update must not
            # leave a paid file indefinitely. Never expire unsettled work.
            with closing(sqlite3.connect(self.store.gateway.db)) as sessions:
                for op, creation, key in db.execute(
                    "SELECT operation,creation,request FROM session_images WHERE expires IS NULL"
                ).fetchall():
                    row = sessions.execute(
                        "SELECT sealed FROM session_answers WHERE creation=? AND request=?",
                        (creation, key),
                    ).fetchone()
                    if row:
                        receipt = json.loads(self.store.gateway.cipher.decrypt(row[0]))[
                            "answer"
                        ]
                        if receipt.get("id") == op:
                            db.execute(
                                "UPDATE session_images SET expires=? WHERE operation=?",
                                (receipt["expires_at"], op),
                            )
            db.execute(
                "DELETE FROM session_images WHERE expires<=?", (int(time.time()),)
            )

    async def cleanup(self, app):
        async def sweep():
            while True:
                with suppress(sqlite3.OperationalError):
                    await asyncio.to_thread(self.expire)
                await asyncio.sleep(600)

        task = asyncio.create_task(sweep())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def handle(self, request):
        if not self.store.present(request):
            return unauthorized()
        failure = self.store.authenticate(request)
        if failure is not None:
            return failure
        try:
            require(
                not request.query_string
                and "X-Clear-Token-Format" not in request.headers
            )
            compatible = request[SESSION_CREDIT] == funding.TERMS
            if request.method == "GET":
                return web.json_response(
                    {
                        "object": "list",
                        "data": [self.terms] if compatible and self.price else [],
                    },
                    headers={
                        "Cache-Control": "private, no-store",
                        "Vary": "Authorization",
                    },
                )
            require(compatible, 403, "unsupported_credit")
            require(request.content_type == "application/json")
            keys = request.headers.getall("Idempotency-Key", [])
            require(
                len(keys) == 1 and re.fullmatch(r"[!-~]{1,128}", keys[0]),
                400,
                "idempotency_key_required",
            )
            try:
                data = await funding.read(request.content, 16384)
                prompt = data["prompt"]
                require(
                    set(data) == {"model", "rate_version", "prompt"}
                    and data["model"] == MODEL
                    and isinstance(data["rate_version"], str)
                    and funding.KEY.fullmatch(data["rate_version"])
                    and isinstance(prompt, str)
                    and prompt.strip()
                    and len(prompt) <= 1500
                    and prompt.isprintable()
                )
            except (KeyError, ValueError, TypeError, RecursionError):
                raise Failure(400, "invalid_request") from None
            require(self.active < 2, 429, "image_busy")
            self.active += 1
            try:
                spend = digest(
                    funding.credential(request, "Authorization", "Bearer sk-")
                )
                return await self.purchase(spend, digest(keys[0]), data)
            finally:
                self.active -= 1
        except Failure as exc:
            return error(exc.status, exc.code.replace("_", " "), exc.code)
        except Exception:  # noqa: BLE001 - never disclose provider or wallet details
            return error(503, "Retry the identical request.", "purchase_pending")

    async def purchase(self, spend, key, data):
        binding = change.digest("image-request-v1", data)
        with self.engine.exclusive("spend", spend) as creation:
            fresh = False
            with self.store.transaction() as db:
                job = self.store.load(db, "creation", creation)
                require(job["state"] == "active", 401, "invalid_api_key")
                receipt = self.engine.replay(db, creation, key, binding)
                if not receipt:
                    require("topup" not in job, 409, "topup_pending")
                    if "purchase" in job:
                        p = job["purchase"]
                        require(
                            p["request"] == key and p["binding"] == binding,
                            409,
                            "purchase_pending",
                        )
                    else:
                        require(self.price, 409, "images_paused")
                        require(
                            data["rate_version"] == self.terms["rate_version"],
                            409,
                            "stale_image_price",
                        )
                        amount = describe(job)["available"]
                        require(amount >= self.price, 402, "insufficient_credits")
                        require(
                            amount <= self.offer.limit, 409, "tender_limit_exceeded"
                        )
                        job["purchase"] = {
                            "kind": "image",
                            "request": key,
                            "binding": binding,
                            "operation": secrets.token_hex(32),
                            "retry": secrets.token_hex(32),
                            "terms": self.terms,
                        }
                        self.store.save(db, job)
                        fresh = True
            if not receipt:
                receipt = await self.settle(job, data["prompt"] if fresh else None)
            if receipt.get("failed"):
                raise Failure(receipt["status"], receipt["failed"])
            return await asyncio.to_thread(self.deliver, receipt)

    def deliver(self, receipt):
        if time.time() >= receipt["expires_at"]:
            return web.json_response(
                {
                    "error": {
                        "code": "image_expired",
                        "message": "Download window ended.",
                    },
                    "receipt": receipt,
                },
                status=410,
            )
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute(
                "SELECT sealed FROM session_images WHERE operation=?", (receipt["id"],)
            ).fetchone()
        require(row, 503, "image_unavailable")
        raw = self.decode(receipt["id"], row[0])
        require(
            hashlib.sha256(raw).hexdigest() == receipt["sha256"],
            503,
            "image_unavailable",
        )
        return web.json_response(
            {
                "created": receipt["created"],
                "receipt": receipt,
                "data": [
                    {
                        "b64_json": base64.b64encode(raw).decode(),
                        "media_type": "image/png",
                    }
                ],
            }
        )

    def decode(self, op, sealed):
        data = self.store.gateway.cipher.decrypt(sealed)
        verified(data.startswith(op.encode()))
        return data[len(op) :]

    async def fail(self, job, proofs, status, code):
        # No payment was staged. Record a terminal failure so even a timeout
        # cannot cause a second provider call under the same request key.
        require(
            await self.engine.check_notes(funding.CREDIT, proofs) is None,
            503,
            "purchase_pending",
        )
        receipt = {"failed": code, "status": status}
        self.engine.update(job, receipt, uncharged=True)
        return receipt

    async def settle(self, job, prompt=None):
        p = job["purchase"]
        op, terms = p["operation"], p["terms"]
        amount, _ = funding.inspect(job["token"], funding.CREDIT)
        price = terms["price"]
        verified(
            job["credit"] == funding.TERMS
            and 0 < price <= amount <= terms["max_tender"]
        )
        policy = replace(funding.CREDIT, price=price)
        proofs = policy.token_proofs(job["token"])
        with closing(sqlite3.connect(self.database)) as db:
            staged = db.execute(
                "SELECT sealed FROM session_images WHERE operation=?", (op,)
            ).fetchone()
            if not staged:
                require(
                    not db.execute(
                        "SELECT 1 FROM purchases WHERE operation=?", (op,)
                    ).fetchone(),
                    503,
                    "purchase_pending",
                )
                if prompt is None:
                    return await self.fail(job, proofs, 409, "purchase_not_charged")
                require(
                    await self.engine.check_notes(policy, proofs) is None,
                    503,
                    "purchase_pending",
                )
                if not await change.eligible(policy):
                    return await self.fail(job, proofs, 503, "mint_unavailable")
                try:
                    raw = await generate(prompt)
                except TimeoutError:
                    return await self.fail(job, proofs, 504, "image_timeout")
                except Exception:  # noqa: BLE001 - upstream payloads stay private
                    return await self.fail(job, proofs, 502, "image_generation_failed")
                sealed = await asyncio.to_thread(
                    self.store.gateway.cipher.encrypt, op.encode() + raw
                )
            else:
                raw = await asyncio.to_thread(self.decode, op, staged[0])
            # No global locks are held during provider I/O. The requested
            # image, proof reservation and payment intent commit together.
            async with self.engine.lock:
                if not staged:
                    with db:
                        db.execute("BEGIN IMMEDIATE")
                        db.execute(
                            "INSERT INTO session_images VALUES (?,?,NULL,?,?)",
                            (op, sealed, job["creation"], p["request"]),
                        )
                        db.execute(
                            "INSERT INTO purchases VALUES (?,?,NULL,NULL)",
                            (op, digest(job["token"])),
                        )
                        change.reserve_proofs(db, op, policy, proofs)
                        if amount > price:
                            db.execute(
                                "INSERT INTO split_keys VALUES (?,?,?,?,?,?)",
                                (
                                    p["retry"],
                                    op,
                                    policy.mint,
                                    policy.unit,
                                    policy.keyset,
                                    price,
                                ),
                            )
                async with self.engine.wallet_lock:
                    token = await self.collect(db, job, policy, proofs, amount)
        now = int(time.time())
        receipt = {
            "id": op,
            "created": now,
            "expires_at": now + WINDOW,
            "terms": terms,
            "charged": price,
            "remaining": amount - price,
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        self.engine.update(job, receipt, token)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute(
                "UPDATE session_images SET expires=? WHERE operation=?",
                (receipt["expires_at"], op),
            )
        return receipt

    async def collect(self, db, job, policy, proofs, amount):
        p = job["purchase"]
        op = p["operation"]
        event, result = db.execute(
            "SELECT event,result FROM purchases WHERE operation=? AND payment=?",
            (op, digest(job["token"])),
        ).fetchone()
        if amount > policy.price:
            offer = replace(self.offer, limit=p["terms"]["max_tender"])
            response = await offer.confirm(
                db,
                self.engine.wallet,
                op,
                job["token"],
                policy,
                proofs,
                op,
                completed=bool(result),
            )
            payment = json.loads(response.body)["payment"]
            token = payment["change_token"]
            verified(funding.inspect(token, policy)[0] == amount - policy.price)
            return token
        if not result:
            response = await self.engine.accept(
                db,
                op,
                job["token"],
                message=True,
                policy=policy,
                proofs=proofs,
                event=event,
                answer=op,
                saved=op,
                pack=None,
                dispatch_model=MODEL,
            )
            require(response.status == 200, 503, "purchase_pending")
        return None
