"""Private OakGate QR checkout. Keep claim secrets and bearer proofs server-side."""

import hashlib
import secrets
import sqlite3
import time
from html import escape
from pathlib import Path

from aiohttp import web

from . import change
from . import funding as f
from .funding import Failure, digest, require, verified
from .qr import matrix
from .sessions import describe
from .sharing import standard


class SessionPage:
    def __init__(self, store):
        self.store = store
        self.backend = store.backend
        if not self.backend.dest.receiver:
            raise ValueError("Session page requires Inference Credit QR funding")
        self.inference = store.inference
        self.maximum = min(
            self.backend.quote_limit,
            self.backend.refresh_limit,
            *(meter.tender_limit for meter in self.inference.meters.values()),
        )
        self.busy = set()
        with store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS session_topups (
                creation TEXT NOT NULL, request TEXT NOT NULL, amount INTEGER NOT NULL,
                status TEXT NOT NULL, PRIMARY KEY(creation, request))""")

            db.execute("""CREATE TABLE IF NOT EXISTS session_credit_deposits (
                creation TEXT NOT NULL, request TEXT NOT NULL, binding TEXT NOT NULL,
                PRIMARY KEY(creation, request))""")

    def register(self, app):
        self.store.page = self
        app.router.add_get("/sessions", self.page)
        app.router.add_post("/v1/session/inspect", self.store.handle)
        app.router.add_post("/v1/session/fund", self.store.handle)
        app.router.add_post("/v1/session/topup", self.store.handle)

    async def page(self, request):
        nonce = secrets.token_urlsafe(24)
        html = Path(__file__).with_name("sessions.html").read_text()
        html = html.replace("__NONCE__", nonce).replace("__LIMIT__", str(self.maximum))
        prices, fields = [], []
        for index, meter in enumerate(self.inference.available):
            rates = meter.describe()
            cached = rates.get("cached_input_per_million", rates["input_per_million"])
            name = (
                "Qwen3 8B · Boumster" if meter.boumster else "Qwen3 Coder · OpenRouter"
            )
            if rates["provider"] == "gemini":
                name = "Gemini 3.1 Flash-Lite · Google"
                prices.append(
                    "<p>Google processes Gemini prompts and tool results. On the free tier, Google may use them to improve its products. Avoid sensitive data.</p>"
                )
            prices.append(
                f"<p><strong>{name}</strong><br>"
                f"{rates['input_per_million']:,} input · {cached:,} cached input · "
                f"{rates['output_per_million']:,} output<br>"
                f"Up to {self.inference.call_limit(meter):,} credits per call</p>"
            )
            field = f"model{index}" if index else "model"
            fields.append(
                f'<label for="{field}">{name}</label><div class="field">'
                f'<input id="{field}" readonly value="{escape(meter.model)}">'
                f'<button data-copy="{field}" class="secondary">Copy model</button></div>'
            )
        html = html.replace(
            "__RATES__", "".join(prices) or "No session models are online."
        )
        html = html.replace("__MODELS__", "".join(fields))
        return web.Response(
            text=html,
            content_type="text/html",
            headers={
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "private, no-store",
                "Content-Security-Policy": f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            },
        )

    def new_checkout(self):
        return {
            "quote_key": secrets.token_hex(32),
            "auth": secrets.token_hex(32),
            "claim_key": secrets.token_hex(32),
            "receiver": self.backend.dest.receiver,
            "relay": self.backend.dest.relay,
        }

    def begin(self, recovery, data):
        # Bind both keys and all mint retries before anyone can see a QR.
        if data:
            credit_only = (
                set(data) == {"amount", "credit_only"} and data["credit_only"] is True
            )
            require(credit_only or set(data) == {"amount", "api_key_hash"})
            amount = data["amount"]
            spend = secrets.token_hex(32) if credit_only else data["api_key_hash"]
            require(type(amount) is int and 1 <= amount <= self.maximum)
            require(
                isinstance(spend, str) and f.KEY.fullmatch(spend) and spend != recovery
            )
        with self.store.transaction() as db:
            job = self.store.load(db, "recovery", recovery)
            if job:
                if data:
                    require(
                        job.get("funded_amount") == amount
                        and bool(job.get("credit_only")) == credit_only
                        and (credit_only or job["spend"] == spend),
                        409,
                        "creation_conflict",
                    )
                return job
            require(data, 404, "unknown_session")
            require(
                credit_only or bool(self.inference.available),
                503,
                "provider_unavailable",
            )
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
                "credit_only": credit_only,
                "credit": f.TERMS,
                "state": "funding",
                "token": None,
                "checkout": self.new_checkout(),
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
            if job["state"] == "pending":
                return await self.store.activate(job)
            return describe(job)
        finally:
            self.busy.remove(recovery)

    @staticmethod
    def credit(value):
        try:
            token = standard(value)
            require(isinstance(token, str))
            amount, _ = f.inspect(token, f.CREDIT)
            require(amount > 0)
            return token, amount
        except (Failure, ValueError, TypeError):
            raise Failure(400, "invalid_credit") from None

    async def inspect_credit(self, request):
        require(
            request.content_type == "application/json"
            and "Authorization" not in request.headers
            and "Idempotency-Key" not in request.headers
        )
        try:
            data = await f.read(request.content, 10000)
        except (ValueError, RecursionError):
            raise Failure(400, "invalid_request") from None
        require(set(data) == {"token"})
        _, amount = self.credit(data["token"])
        require(amount <= self.maximum, 400, "combined_limit")
        # Envelope only. Authenticity and unspent value require a mint exchange.
        return dict(f.TERMS, amount=amount)

    async def topup(self, request, role, key):
        require(request.content_type == "application/json")
        try:
            data = await f.read(request.content, 10000)
        except (ValueError, RecursionError):
            raise Failure(400, "invalid_request") from None
        token = None
        if data:
            require(
                set(data) in ({"amount"}, {"amount", "token"})
                and type(data["amount"]) is int
            )
            if "token" in data:
                token, value = self.credit(data["token"])
                require(value == data["amount"], 400, "amount_mismatch")
            require(0 < data["amount"] <= self.maximum)
            retry = digest(f.credential(request, "Idempotency-Key"))
        else:
            require("Idempotency-Key" not in request.headers)

        # Serialize with inference across workers. The journal holds the balance
        # between polls. No database transaction spans a network call.
        with self.store.inference.exclusive(role, key) as creation:
            with self.store.transaction() as db:
                job = self.store.load(db, "creation", creation)
                require(
                    job["state"] == "active"
                    or (
                        role == "recovery"
                        and job["state"] == "closing"
                        and "topup" in job
                    ),
                    409,
                    "session_closed",
                )
                if data:
                    row = db.execute(
                        "SELECT amount,status FROM session_topups WHERE creation=? AND request=?",
                        (creation, retry),
                    ).fetchone()
                    if row:
                        binding = db.execute(
                            "SELECT binding FROM session_credit_deposits WHERE creation=? AND request=?",
                            (creation, retry),
                        ).fetchone()
                        require(
                            binding == ((digest(token),) if token else None)
                            and row[0] == data["amount"],
                            409,
                            "creation_conflict",
                        )
                        if row[1] != "pending":
                            return dict(describe(job), status=row[1], amount=row[0])
                        verified(job["topup"]["request"] == retry)
            if data and not row:
                job = await self.start_topup(job, data["amount"], retry, token)
            if "topup" not in job:
                return describe(job)
            if "deposit_token" in job["topup"]:
                return await self.redeem(job)
            return await self.checkout(job)

    async def start_topup(self, job, amount, retry, token):
        require(job["state"] == "active", 409, "session_closed")
        require("purchase" not in job, 409, "purchase_pending")
        require("topup" not in job, 409, "topup_pending")
        require(bool(self.inference.available), 503, "provider_unavailable")
        require(
            describe(job)["available"] + amount <= self.maximum, 400, "combined_limit"
        )

        # Check before reserving any value. A retry must still be able to
        # retrieve an existing receipt if the mint stops taking new requests.
        info = await self.backend.upstream("/v1/info")
        op = "consolidate" if job["token"] and not token else "refresh"
        cap = info.get("clear_token_" + op)
        require(
            info.get("mint_url") == f.CREDIT.mint
            and isinstance(cap, dict)
            and cap.get("path") == "/v1/token/" + op
            and cap.get("mode") == "on"
            and cap.get("fee") == 0
            and cap.get("recovery_seconds") == f.RECOVERY_SECONDS,
            409,
            "operation_unavailable",
        )
        pending = {"request": retry, "amount": amount}
        if token:
            _, incoming = f.inspect(token, f.CREDIT)
            combined = token
            if job["token"]:
                try:
                    combined, _ = change.combine(f.CREDIT, job["token"] + "," + token)
                except ValueError:
                    raise Failure(400, "invalid_credit") from None
            require(
                f.inspect(combined, f.CREDIT)[0] == describe(job)["available"] + amount,
                409,
                "duplicate_credit",
            )
            await self.backend.check_existing(incoming)
            pending.update(
                deposit_token=combined,
                mint_retry=secrets.token_hex(32),
                started=int(time.time()),
            )
        creation = job["creation"]
        with self.store.transaction() as db:
            # The funder may have closed the session during preflight.
            require(
                self.store.load(db, "creation", creation) == job, 409, "session_closed"
            )
            db.execute(
                "INSERT INTO session_topups VALUES (?,?,?,?)",
                (creation, retry, amount, "pending"),
            )
            job["topup"] = pending
            if token:
                db.execute(
                    "INSERT INTO session_credit_deposits VALUES (?,?,?)",
                    (creation, retry, digest(token)),
                )
            else:
                job["checkout"] = self.new_checkout()
            self.store.save(db, job)
        return job

    async def redeem(self, job):
        pending = job["topup"]
        require(
            time.time() < pending["started"] + f.RECOVERY_SECONDS,
            409,
            "review_required",
        )
        try:
            result = await self.backend.exchange(
                "refresh", {"token": pending["deposit_token"]}, pending["mint_retry"]
            )
        except Failure as exc:
            if exc.status != 400 or exc.code != "mint_rejected":
                raise
            # Never unlock prior proofs on an ambiguous response or a lost
            # refresh receipt. Confirm the original balance is still unspent.
            if job["token"]:
                await self.backend.check_existing(f.inspect(job["token"], f.CREDIT)[1])
            return self.finish_topup(job, rejected=True)
        return self.finish_topup(job, result["token"])

    def finish_topup(self, job, token=None, *, rejected=False):
        pending = job["topup"]
        status = "REJECTED" if rejected else ("CLAIMED" if token else "EXPIRED")
        with self.store.transaction() as db:
            current = self.store.load(db, "creation", job["creation"])
            verified(current == job or current == dict(job, state="closing"))
            if token:
                total, notes = f.inspect(token, f.CREDIT)
                verified(total == describe(job)["reserved"] + pending["amount"])
                self.store.reserve(db, job["creation"], notes)
                current["token"] = token
            current.pop("checkout", None)
            del current["topup"]
            db.execute(
                "UPDATE session_topups SET status=? WHERE creation=? AND request=?",
                (status, job["creation"], pending["request"]),
            )
            if current["state"] == "closing":
                self.store.finalize(db, current)
            else:
                self.store.save(db, current)
            return dict(describe(current), status=status, amount=pending["amount"])

    async def checkout(self, job):
        qr = job["checkout"]
        topup = job.get("topup")
        amount = topup["amount"] if topup else job["funded_amount"]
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
            if topup and status == "EXPIRED":
                verified(not qr.get("paid"))
                return self.finish_topup(job)
            if status in ("PAID", "CLAIMED") and not qr.get("paid"):
                # Retire the QR before a potentially slow claim and refresh.
                self.advance(
                    job,
                    dict(
                        job,
                        checkout=dict(
                            qr, paid=True, code=None, paid_at=int(time.time())
                        ),
                    ),
                )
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
                if (
                    status == "UNPAID"
                    and job["state"] != "closing"
                    and qr["expires"] > time.time()
                ):
                    verified(bool(qr["code"]))
                    result["qr"] = matrix(qr["code"])
                return result
        require(ref not in gateway.busy, 409, "claim_in_progress")
        gateway.busy.add(ref)
        try:
            body = {"quote": ref}
            if topup and job["token"]:
                body["token"] = job["token"]
            paid = await self.backend.claim(
                claim, body, headers, qr["claim_key"], combined_limit=self.maximum
            )
        finally:
            gateway.busy.remove(ref)
        token = paid["token"]
        verified(paid["quote"] == ref and paid["funded_amount"] == amount)
        if topup:
            # A combined claim already returned fresh proofs. An empty session
            # needs the same refresh as its initial deposit, with a stable retry.
            if not job["token"]:
                require(
                    time.time() < qr["paid_at"] + f.RECOVERY_SECONDS,
                    409,
                    "review_required",
                )
                refreshed = await self.backend.exchange(
                    "refresh", {"token": token}, qr["claim_key"]
                )
                token = refreshed["token"]
            return self.finish_topup(job, token)
        value, notes = f.inspect(token, f.CREDIT)
        verified(value == amount)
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
