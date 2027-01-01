"""Private OakGate QR checkout. Keep claim secrets and bearer proofs server-side."""

import hashlib
import secrets
import sqlite3
import time
from html import escape
from pathlib import Path

from aiohttp import web

from . import change, lingsante, metered
from . import funding as f
from .funding import Failure, digest, require, verified
from .qr import matrix
from .sessions import describe, policy
from .sharing import standard


class SessionPage:
    def __init__(self, store):
        self.store = store
        self.backend = store.backend
        if store.independent and not store.accepts(self.backend):
            self.backend = store.independent[0]
        if (
            self.backend
            and not self.backend.dest.receiver
            and not self.backend.dest.independent_session_name
        ):
            raise ValueError("Session page requires Inference Credit QR funding")
        self.inference = store.inference
        self.maximum = self.store.funding_limit(self.backend) if self.backend else f.MAX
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
        options, rates_html, models_html = [], [], []
        fields = []
        for backend in sorted(
            [
                *self.store.gateway.backends.values(),
                *self.store.gateway.catalogue.published(),
            ],
            key=lambda b: b is not self.backend,
        ):
            dest = backend.dest
            group = self.inference.group(dest.terms)
            independent = (
                dest.independent_session_name
                or self.store.gateway.catalogue.label(backend)
            )
            if not independent and not group:
                continue
            label = (
                "Clear Brazil · Inference Credits"
                if dest.terms == f.TERMS
                else independent or next(iter(group.values())).friendly_name
            )
            name = "Inference Credits" if dest.terms == f.TERMS else label
            marker = escape(
                dest.credit.mint + ":" + dest.credit.keyset + ":" + dest.credit.unit
            )
            hidden = "" if not options else " hidden"
            online = self.inference.online(dest.terms)
            options.append(
                f'<option value="{marker}" data-name="{escape(name)}" data-mint="{escape(dest.credit.mint)}" '
                f'data-unit="{escape(dest.credit.unit)}" data-keyset="{escape(dest.credit.keyset)}" '
                f'data-capacity="{self.store.balance_limit(backend)}" '
                f'data-models="{len(online)}" data-limit="{self.store.funding_limit(backend)}" data-qr="{int(bool(dest.receiver))}">'
                f"{escape(label)} · {escape(dest.credit.unit)}</option>"
            )
            prices = []
            start = len(fields)
            for meter in online:
                rates = meter.describe()
                cached = rates.get(
                    "cached_input_per_million", rates["input_per_million"]
                )
                name = escape(meter.model)
                if meter.boumster:
                    name = "Qwen3 8B · Boumster"
                elif meter.route == metered.CLAUDE_ROUTE:
                    name = "Claude Sonnet 4.6 · OpenRouter"
                elif meter.route == metered.CHEAPER_ROUTE:
                    name = "Qwen4 35B A3B · Cheaper Inference"
                elif meter.route == lingsante.MUSE_ROUTE:
                    name = "Muse Spark 1.3 · Cheaper Inference"
                    prices.append(
                        "<p>For educational use with synthetic examples only. Cheaper Inference and its "
                        "provider receive text, images and tool results. Clear402 requests zero data "
                        "retention. Keep personal health information out.</p>"
                    )
                elif meter.route == lingsante.ROUTE:
                    name = "LingSante 3.1 Air VL · OpenRouter"
                    prices.append(
                        "<p>For educational demos with synthetic data. OpenRouter and its provider "
                        "receive the text, image and tool results. Keep personal health information out.</p>"
                    )
                elif meter.qwen:
                    name = "Qwen3 Coder · OpenRouter"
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
                if meter.route == metered.CLAUDE_ROUTE:
                    prices.append(
                        "<p>Claude reserves room for input first. Your balance and the "
                        "per-call limit can shorten the answer. Clear402 turns off extended thinking automatically.</p>"
                    )
                index = len(fields)
                field = f"model{index}" if index else "model"
                fields.append(
                    f'<label for="{field}">{name}</label><div class="field">'
                    f'<input id="{field}" readonly value="{escape(meter.model)}">'
                    f'<button data-copy="{field}" class="secondary">Copy model</button></div>'
                )
            wrapper = f'<div data-offers="{marker}"{hidden}>'
            rates_html.append(
                wrapper
                + (
                    "".join(prices)
                    or (
                        "No compatible models are available. You can fund this session, top it up "
                        "and collect the balance with your Recovery Key. Inference is unavailable."
                        if independent
                        else "No session models are online."
                    )
                )
                + "</div>"
            )
            models_html.append(wrapper + "".join(fields[start:]) + "</div>")
        html = html.replace("__CREDITS__", "".join(options))
        html = html.replace("__RATES__", "".join(rates_html))
        html = html.replace("__MODELS__", "".join(models_html))
        return web.Response(
            text=html,
            content_type="text/html",
            headers={
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "private, no-store",
                "Content-Security-Policy": f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            },
        )

    def new_checkout(self, backend):
        require(backend.dest.receiver, 400, "qr_unavailable")
        return {
            "quote_key": secrets.token_hex(32),
            "auth": secrets.token_hex(32),
            "claim_key": secrets.token_hex(32),
            "receiver": backend.dest.receiver,
            "relay": backend.dest.relay,
        }

    def begin(self, recovery, data):
        # Bind both keys and all mint retries before anyone can see a QR.
        if data:
            data = dict(data)
            terms = data.pop("credit", f.TERMS)
            require(isinstance(terms, dict) and set(terms) == set(f.TERMS))
            backend = self.store.gateway.select(terms, qr=True)
            require(
                terms == backend.dest.terms and self.store.accepts(backend),
                400,
                "unsupported_credit",
            )
            credit_only = (
                set(data) == {"amount", "credit_only"} and data["credit_only"] is True
            )
            require(credit_only or set(data) == {"amount", "api_key_hash"})
            amount = data["amount"]
            spend = secrets.token_hex(32) if credit_only else data["api_key_hash"]
            require(
                type(amount) is int and 1 <= amount <= self.store.funding_limit(backend)
            )
            require(
                isinstance(spend, str) and f.KEY.fullmatch(spend) and spend != recovery
            )
        with self.store.transaction() as db:
            job = self.store.load(db, "recovery", recovery)
            if job:
                if data:
                    require(
                        job["credit"] == terms
                        and job.get("funded_amount") == amount
                        and bool(job.get("credit_only")) == credit_only
                        and (credit_only or job["spend"] == spend),
                        409,
                        "creation_conflict",
                    )
                return job
            require(data, 404, "unknown_session")
            require(
                credit_only or self.store.accepts(backend, online=True),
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
                "credit": terms,
                "state": "funding",
                "token": None,
                "checkout": self.new_checkout(backend),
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
            self.store.reserve(db, job, notes)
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

    def credit(self, value):
        try:
            token = standard(value)
            require(isinstance(token, str))
            backend = self.store.gateway.for_token(token, session=True)
            amount, _ = f.inspect(token, backend.dest.credit)
            require(amount > 0)
            return token, amount, backend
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
        _, amount, backend = self.credit(data["token"])
        require(self.store.accepts(backend), 400, "unsupported_credit")
        require(amount <= self.store.funding_limit(backend), 400, "combined_limit")
        # Envelope only. Authenticity and unspent value require a mint exchange.
        return dict(backend.dest.terms, amount=amount)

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
                token, value, incoming = self.credit(data["token"])
                require(value == data["amount"], 400, "amount_mismatch")
            require(0 < data["amount"])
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
                    if token:
                        require(
                            incoming.dest.terms == job["credit"], 400, "credit_mismatch"
                        )
                    require(
                        data["amount"]
                        <= self.store.funding_limit(
                            self.store.gateway.catalogue.backend(job["credit"])
                        )
                    )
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
        backend = self.store.gateway.catalogue.backend(job["credit"])
        require(self.store.accepts(backend, online=True), 503, "provider_unavailable")
        require(
            describe(job)["available"] + amount <= self.store.balance_limit(backend),
            400,
            "combined_limit",
        )

        # Check before reserving any value. A retry must still be able to
        # retrieve an existing receipt if the mint stops taking new requests.
        info = await backend.upstream("/v1/info")
        op = "consolidate" if job["token"] and not token else "refresh"
        cap = info.get("clear_token_" + op)
        require(
            info.get("mint_url") == policy(job).mint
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
            _, incoming = f.inspect(token, policy(job))
            combined = token
            if job["token"]:
                try:
                    combined, _ = change.combine(
                        policy(job), job["token"] + "," + token
                    )
                except ValueError:
                    raise Failure(400, "invalid_credit") from None
            require(
                f.inspect(combined, policy(job))[0]
                == describe(job)["available"] + amount,
                409,
                "duplicate_credit",
            )
            await backend.check_existing(incoming)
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
                job["checkout"] = self.new_checkout(backend)
            self.store.save(db, job)
        return job

    async def redeem(self, job):
        backend = self.store.gateway.catalogue.backend(job["credit"])
        pending = job["topup"]
        require(
            time.time() < pending["started"] + f.RECOVERY_SECONDS,
            409,
            "review_required",
        )
        try:
            result = await backend.exchange(
                "refresh",
                {"token": pending["deposit_token"]},
                pending["mint_retry"],
                session_total=describe(job)["reserved"] + pending["amount"],
            )
        except Failure as exc:
            if exc.status != 400 or exc.code != "mint_rejected":
                raise
            # Never unlock prior proofs on an ambiguous response or a lost
            # refresh receipt. Confirm the original balance is still unspent.
            if job["token"]:
                await backend.check_existing(f.inspect(job["token"], policy(job))[1])
            return self.finish_topup(job, rejected=True)
        return self.finish_topup(job, result["token"])

    def finish_topup(self, job, token=None, *, rejected=False):
        pending = job["topup"]
        status = "REJECTED" if rejected else ("CLAIMED" if token else "EXPIRED")
        with self.store.transaction() as db:
            current = self.store.load(db, "creation", job["creation"])
            verified(current == job or current == dict(job, state="closing"))
            if token:
                total, notes = f.inspect(token, policy(job))
                verified(total == describe(job)["reserved"] + pending["amount"])
                self.store.reserve(db, job, notes)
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
        backend = self.store.gateway.select(job["credit"], qr=True)
        qr = job["checkout"]
        topup = job.get("topup")
        amount = topup["amount"] if topup else job["funded_amount"]
        dest = backend.dest
        verified((qr["receiver"], qr["relay"]) == (dest.receiver, dest.relay))
        if "ref" not in qr:
            quote = await backend.issue_quote(
                qr["quote_key"],
                {
                    "unit": policy(job).unit,
                    "keyset_id": policy(job).keyset,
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
            claim["credit"] == job["credit"]
            and claim["amount"] == amount
            and claim["creation"] == digest(qr["quote_key"])
            and claim["expires"] == qr["expires"]
            and (claim["receiver"], claim["relay"]) == (dest.receiver, dest.relay)
        )
        headers = {"Authorization": "Bearer " + qr["auth"]}
        # An interrupted claim must replay its original receipt, even if the
        # quote has since expired or the mint already reports CLAIMED.
        if not claim["step"]:
            status = (await backend.status(claim, headers))["status"]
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
            paid = await backend.claim(
                claim,
                body,
                headers,
                qr["claim_key"],
                combined_limit=self.store.balance_limit(backend),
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
                refreshed = await backend.exchange(
                    "refresh", {"token": token}, qr["claim_key"]
                )
                token = refreshed["token"]
            return self.finish_topup(job, token)
        value, notes = f.inspect(token, policy(job))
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
