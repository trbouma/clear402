"""Private OakGate QR checkout. Keep claim secrets and bearer proofs server-side."""

import hashlib
import secrets
import sqlite3
import time
from pathlib import Path

from aiohttp import web

from . import funding as f
from .funding import Failure, digest, require, verified
from .qr import matrix
from .sessions import describe


class SessionPage:
    def __init__(self, store):
        self.store = store
        self.backend = store.backend
        if not self.backend.dest.receiver:
            raise ValueError("Session page requires Inference Credit QR funding")
        self.meter = store.inference.meter
        self.maximum = min(
            self.backend.quote_limit,
            self.backend.refresh_limit,
            self.meter.tender_limit,
        )
        self.busy = set()

    def register(self, app):
        self.store.page = self
        app.router.add_get("/sessions", self.page)
        app.router.add_post("/v1/session/fund", self.store.handle)

    async def page(self, request):
        nonce = secrets.token_urlsafe(24)
        html = Path(__file__).with_name("sessions.html").read_text()
        html = html.replace("__NONCE__", nonce).replace("__LIMIT__", str(self.maximum))
        return web.Response(
            text=html,
            content_type="text/html",
            headers={
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "private, no-store",
                "Content-Security-Policy": f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            },
        )

    def begin(self, recovery, data):
        # Bind both keys and all mint retries before anyone can see a QR.
        if data:
            require(set(data) == {"amount", "api_key_hash"})
            amount, spend = data["amount"], data["api_key_hash"]
            require(type(amount) is int and 1 <= amount <= self.maximum)
            require(
                isinstance(spend, str) and f.KEY.fullmatch(spend) and spend != recovery
            )
        with self.store.transaction() as db:
            job = self.store.load(db, "recovery", recovery)
            if job:
                if data:
                    require(
                        job.get("funded_amount") == amount and job["spend"] == spend,
                        409,
                        "creation_conflict",
                    )
                return job
            require(data, 404, "unknown_session")
            require(self.meter.available, 503, "provider_unavailable")
            require(
                not db.execute(
                    "SELECT 1 FROM api_sessions WHERE spend=? OR recovery=?",
                    (recovery, spend),
                ).fetchone(),
                409,
                "creation_conflict",
            )
            job = {
                "id": secrets.token_hex(16),
                "creation": secrets.token_hex(32),
                "recovery": recovery,
                "spend": spend,
                "funded_amount": amount,
                "credit": f.TERMS,
                "state": "funding",
                "token": None,
                "checkout": {
                    "quote_key": secrets.token_hex(32),
                    "auth": secrets.token_hex(32),
                    "claim_key": secrets.token_hex(32),
                    "receiver": self.backend.dest.receiver,
                    "relay": self.backend.dest.relay,
                },
            }
            try:
                db.execute(
                    "INSERT INTO api_sessions VALUES (?,?,?,?)",
                    (job["creation"], spend, recovery, self.store.gateway.seal(job)),
                )
            except sqlite3.IntegrityError:
                raise Failure(409, "creation_conflict") from None
            return job

    def advance(self, job, updated, notes=()):
        with self.store.transaction() as db:
            current = self.store.load(db, "creation", job["creation"])
            require(current == job, 409, "retry_original")
            self.store.reserve(db, job["creation"], notes)
            self.store.save(db, updated)
        return updated

    async def fund(self, request, recovery):
        require(
            request.content_type == "application/json"
            and "Idempotency-Key" not in request.headers
        )
        try:
            data = await f.read(request.content, 512)
        except (ValueError, RecursionError):
            raise Failure(400, "invalid_request") from None
        require(recovery not in self.busy, 409, "funding_in_progress")
        self.busy.add(recovery)
        try:
            job = self.begin(recovery, data)
            if job["state"] == "funding":
                return await self.checkout(job)
            if job["state"] == "pending" and "funded_amount" in job:
                return await self.store.activate(job)
            return describe(job)
        finally:
            self.busy.remove(recovery)

    async def checkout(self, job):
        qr = job["checkout"]
        amount = job["funded_amount"]
        dest = self.backend.dest
        verified((qr["receiver"], qr["relay"]) == (dest.receiver, dest.relay))
        if "ref" not in qr:
            quote = await self.backend.issue_quote(
                qr["quote_key"],
                {
                    "unit": f.CREDIT.unit,
                    "keyset_id": f.CREDIT.keyset,
                    "amount": amount,
                    "claim_hash": hashlib.sha256(bytes.fromhex(qr["auth"])).hexdigest(),
                },
            )
            qr = {
                **qr,
                "ref": quote["quote"],
                "expires": quote["expires"],
                "code": quote.get("request"),
            }
            job = self.advance(job, dict(job, checkout=qr))
        ref = qr["ref"]
        gateway = self.store.gateway
        claim = gateway.load(ref, qr["auth"])
        verified(
            claim["credit"] == f.TERMS
            and claim["amount"] == amount
            and claim["creation"] == digest(qr["quote_key"])
            and claim["expires"] == qr["expires"]
            and (claim["receiver"], claim["relay"]) == (dest.receiver, dest.relay)
        )
        headers = {"Authorization": "Bearer " + qr["auth"]}
        # An interrupted claim must replay its original receipt, even if the
        # quote has since expired or the mint already reports CLAIMED.
        if not claim["step"]:
            status = (await self.backend.status(claim, headers))["status"]
            if status in ("PAID", "CLAIMED") and not qr.get("paid"):
                # Retire the QR before a potentially slow claim and refresh.
                self.advance(job, dict(job, checkout=dict(qr, paid=True, code=None)))
                return {
                    **describe(job),
                    "amount": amount,
                    "status": "PAID",
                    "expires": qr["expires"],
                }
            if status == "DETECTED" and qr.get("code"):
                self.advance(job, dict(job, checkout=dict(qr, code=None)))
            if status not in ("PAID", "CLAIMED"):
                result = {
                    **describe(job),
                    "amount": amount,
                    "status": status,
                    "expires": qr["expires"],
                }
                if status == "UNPAID" and qr["expires"] > time.time():
                    verified(bool(qr["code"]))
                    result["qr"] = matrix(qr["code"])
                return result
        require(ref not in gateway.busy, 409, "claim_in_progress")
        gateway.busy.add(ref)
        try:
            paid = await self.backend.claim(
                claim, {"quote": ref}, headers, qr["claim_key"]
            )
        finally:
            gateway.busy.remove(ref)
        token = paid["token"]
        value, notes = f.inspect(token, f.CREDIT)
        verified(value == amount and paid["quote"] == ref)
        pending = dict(
            job,
            state="pending",
            created=int(time.time()),
            token=token,
            deposit=digest(token),
            retry=secrets.token_hex(32),
        )
        del pending["checkout"]
        return await self.store.activate(self.advance(job, pending, notes))
