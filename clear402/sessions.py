"""Encrypted session custody and authorization for the optional inference pilot."""

import json
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager

from aiohttp import web

from . import funding as f
from .completions import error
from .funding import Failure, digest, require
from .settlement import fingerprint
from .sharing import standard

SESSION_CREDIT = (
    web.RequestKey("session_credit", dict)
    if hasattr(web, "RequestKey")
    else "session_credit"
)


def identity(policy):
    return policy.mint, policy.unit, policy.keyset


def policy(job):
    terms = job["credit"]
    return f.Policy(terms["mint"], terms["unit"], terms["keyset_id"])


def describe(job):
    # Pending inputs are unverified. A closed result is only a replayable refund.
    available = (
        f.inspect(job["token"], policy(job))[0]
        if job["state"] in ("active", "closing") and job["token"]
        else 0
    )
    held = "purchase" in job or "topup" in job
    # Older journals keep an exhausted session active with no token.
    depleted = job["state"] == "active" and not job["token"]
    return {
        **job["credit"],
        "session_id": job["id"],
        **({"credit_only": True} if job.get("credit_only") else {}),
        "state": "depleted" if depleted else job["state"],
        "available": 0 if held else available,
        "reserved": available if held else 0,
        **({"topup_pending": job["topup"]["amount"]} if "topup" in job else {}),
    }


class Sessions:
    def __init__(self, gateway):
        if not gateway.tokens:
            raise ValueError("Sessions require token refresh")
        self.independent = [
            b for b in gateway.backends.values() if b.dest.independent_session_name
        ]
        try:
            self.backend = gateway.select(f.TERMS)
        except Failure:
            if not self.independent and not gateway.catalogue.sockets:
                raise ValueError(
                    "Sessions require Clear Brazil Inference Credits"
                ) from None
            self.backend = self.independent[0] if self.independent else None
        self.gateway = gateway
        self.inference = None
        self.page = None
        self.busy = set()
        self.active = 0
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS api_sessions (
                creation TEXT PRIMARY KEY, spend TEXT UNIQUE NOT NULL,
                recovery TEXT UNIQUE NOT NULL, sealed BLOB NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS session_proofs (
                fingerprint TEXT PRIMARY KEY, creation TEXT NOT NULL)""")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.gateway.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def load(self, db, column, key):
        # The column is a local constant. Authenticate the lookup indexes too.
        row = db.execute(
            f"SELECT creation, spend, recovery, sealed FROM api_sessions WHERE {column}=?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        job = json.loads(self.gateway.cipher.decrypt(row[3]))
        f.verified(
            (job["creation"], job["spend"], job["recovery"]) == row[:3]
            and set(job["credit"]) == set(f.TERMS)
        )
        # Closure must remain possible after a route is taken out of service.
        # Only the authenticated stored identity is used for a local refund.
        policy(job)
        return job

    def save(self, db, job):
        db.execute(
            "UPDATE api_sessions SET sealed=? WHERE creation=?",
            (self.gateway.seal(job), job["creation"]),
        )

    @staticmethod
    def reserve(db, job, notes):
        db.executemany(
            "INSERT INTO session_proofs VALUES (?, ?)",
            [
                (fingerprint(job["credit"]["mint"], note), job["creation"])
                for note in notes
            ],
        )

    def accepts(self, backend, *, online=False):
        """Funding permission never adds a model or changes completion authorization."""
        if (
            backend.dest.independent_session_name
            or backend.dest.credit in self.gateway.catalogue.active
        ):
            return True
        p = backend.dest.credit
        if (
            self.gateway.backends.get((p.unit, p.keyset)) is not backend
            or not self.inference
        ):
            return False
        lookup = self.inference.online if online else self.inference.group
        return bool(lookup(backend.dest.terms))

    def funding_limit(self, backend):
        group = self.inference.group(backend.dest.terms) if self.inference else {}
        return min(
            backend.refresh_limit,
            backend.quote_limit,
            *(meter.tender_limit for meter in group.values()),
        )

    def balance_limit(self, backend):
        return f.session_capacity(backend.dest.terms, self.funding_limit(backend))

    def prepare(self, creation, recovery, spend, token):
        backend = self.gateway.for_token(token, session=True)
        amount, notes = f.inspect(token, backend.dest.credit)
        binding = {
            "creation": creation,
            "recovery": recovery,
            "spend": spend,
            "deposit": digest(token),
        }
        try:
            with self.transaction() as db:
                job = self.load(db, "creation", creation)
                if job:
                    require(
                        all(job[k] == v for k, v in binding.items()),
                        409,
                        "creation_conflict",
                    )
                    return job
                limit = backend.refresh_limit
                if backend.dest.terms != f.TERMS or backend is not self.backend:
                    require(
                        self.accepts(backend, online=True), 400, "unsupported_credit"
                    )
                    limit = self.funding_limit(backend)
                require(0 < amount <= limit)
                require(len({creation, recovery, spend}) == 3)
                require(
                    not db.execute(
                        "SELECT 1 FROM api_sessions WHERE spend=? OR recovery=?",
                        (recovery, spend),
                    ).fetchone(),
                    409,
                    "creation_conflict",
                )
                # Never use the caller's identifier to recover mint-owned replies.
                job = dict(
                    **binding,
                    id=secrets.token_hex(16),
                    credit=backend.dest.terms,
                    token=token,
                    state="pending",
                    retry=secrets.token_hex(32),
                    created=int(time.time()),
                )
                db.execute(
                    "INSERT INTO api_sessions VALUES (?, ?, ?, ?)",
                    (creation, spend, recovery, self.gateway.seal(job)),
                )
                self.reserve(db, job, notes)
                return job
        except sqlite3.IntegrityError:
            raise Failure(409, "creation_conflict") from None

    async def create(self, request, recovery):
        creation = digest(f.credential(request, "Idempotency-Key"))
        require(request.content_type == "application/json")
        try:
            body = await f.read(request.content, 10000)
            require(set(body) == {"token", "api_key_hash"})
            spend = body["api_key_hash"]
            require(isinstance(spend, str) and f.KEY.fullmatch(spend))
            token = standard(body["token"])
            require(isinstance(token, str))
        except (ValueError, RecursionError):
            raise Failure(400, "invalid_request") from None
        return await self.activate(self.prepare(creation, recovery, spend, token))

    async def activate(self, job):
        creation = job["creation"]
        if job["state"] != "pending":
            return describe(job)
        require(
            time.time() < job["created"] + f.RECOVERY_SECONDS, 409, "review_required"
        )
        require(creation not in self.busy, 409, "deposit_pending")
        self.busy.add(creation)
        try:
            result = await self.gateway.catalogue.backend(job["credit"]).exchange(
                "refresh", {"token": job["token"]}, job["retry"]
            )
            amount, notes = f.inspect(result["token"], policy(job))
            f.verified(amount == f.inspect(job["token"], policy(job))[0])
            with self.transaction() as db:
                # Another worker may already have activated or even closed it.
                current = self.load(db, "creation", creation)
                if current["state"] != "pending":
                    return describe(current)
                f.verified(current == job)
                self.reserve(db, job, notes)
                job.update(token=result["token"], state="active")
                del job["retry"]
                if job.get("credit_only"):
                    # Issue a standalone Credit Key. No spending credential is
                    # exposed, even if the browser disconnects during activation.
                    self.finalize(db, job)
                else:
                    self.save(db, job)
                return describe(job)
        except sqlite3.IntegrityError:
            raise Failure(409, "review_required") from None
        except Failure as exc:
            if exc.code == "mint_rejected":
                raise Failure(409, "review_required") from None
            raise Failure(503, "deposit_pending") from None
        finally:
            self.busy.remove(creation)

    def finalize(self, db, job):
        """Retain the refund in the sealed session and release its proofs once."""
        f.verified(job["state"] in ("active", "closing") and "purchase" not in job)
        if job["token"]:
            _, notes = f.inspect(job["token"], policy(job))
            for note in notes:
                deleted = db.execute(
                    "DELETE FROM session_proofs WHERE fingerprint=? AND creation=?",
                    (fingerprint(job["credit"]["mint"], note), job["creation"]),
                )
                f.verified(deleted.rowcount == 1)
        job["state"] = "closed"
        self.save(db, job)

    def lookup(self, role, key, close):
        require(not close or role == "recovery", 403, "recovery_required")
        with self.transaction() as db:
            job = self.load(db, role, key)
            require(
                job and (role == "recovery" or job["state"] in ("pending", "active")),
                401,
                "invalid_key",
            )
            if not close:
                return describe(job)
            require(job["state"] not in ("funding", "pending"), 409, "deposit_pending")
            if "purchase" in job or "topup" in job:
                # Commit the spending freeze before returning. Settlement may
                # already hold the inference lock, so never wait on it here.
                if job["state"] == "active":
                    job["state"] = "closing"
                    self.save(db, job)
                f.verified(job["state"] == "closing")
                return describe(job)
            if job["state"] != "closed":
                self.finalize(db, job)
            if not job["token"]:
                return {**describe(job), "refund": 0}
            amount, _ = f.inspect(job["token"], policy(job))
            return {**describe(job), "refund": amount, "token": job["token"]}

    @staticmethod
    def present(request):
        # Reserve only session credential prefixes. Native Cashu bearer requests
        # and unauthenticated catalogues retain their existing semantics.
        return any(
            part.lower().startswith(("sk-", "rk-"))
            for header in request.headers.getall("Authorization", [])
            for part in header.replace(",", " ").split()
        )

    def authenticate(self, request):
        if any(
            name in request.headers
            for name in (
                "X-Cashu",
                "X-Clear402-Change",
                "X-Clear402-Metered",
                "X-Clear402-Metering",
                "X-Clear402-Pass",
            )
        ):
            return error(400, "Choose one payment method.", "invalid_payment")
        headers = request.headers.getall("Authorization", [])
        scheme, _, key = headers[0].partition(" ")
        if (
            len(headers) != 1
            or scheme.lower() != "bearer"
            or not key.startswith("sk-")
            or not f.KEY.fullmatch(key[3:])
        ):
            return unauthorized()
        try:
            with closing(sqlite3.connect(self.gateway.db)) as db:
                job = self.load(db, "spend", digest(key[3:]))
            if not job or job["state"] != "active":
                return unauthorized()
        except Exception:  # noqa: BLE001 - fail closed without exposing journal details
            return error(503, "Session unavailable.", "session_unavailable")
        request[SESSION_CREDIT] = job["credit"]
        return None

    async def complete(self, request):
        failure = self.authenticate(request)
        if failure is not None:
            return failure
        if self.inference:
            return await self.inference.complete(request)
        return error(
            400,
            "This session supports discovery only. Session inference is not enabled.",
            "session_inference_disabled",
        )

    def discovery(self, request, pilot, changes, meters, retired):
        failure = self.authenticate(request)
        if failure is not None:
            return failure
        if request.query_string:
            return error(400, "Session discovery takes no selectors.", "invalid_route")
        terms = request[SESSION_CREDIT]
        models = coding_models(pilot, changes, meters, retired, terms)
        if self.inference:
            models = self.inference.catalogue(models, terms)
        return web.json_response(
            {"object": "list", "data": models},
            headers={"Cache-Control": "private, no-store", "Vary": "Authorization"},
        )

    async def dispatch(self, request):
        require(not request.query_string and "X-Cashu" not in request.headers)
        if self.page and request.path == "/v1/session/inspect":
            return await self.page.inspect_credit(request)
        balance = request.method == "GET"
        spend = request.headers.get("Authorization", "").startswith("Bearer sk-")
        topup = self.page and request.path == "/v1/session/topup"
        require(balance or topup or not spend, 403, "recovery_required")
        prefix = "Bearer sk-" if spend else "Bearer rk-"
        try:
            key = digest(f.credential(request, "Authorization", prefix))
        except Failure:
            raise Failure(401, "invalid_key") from None
        if topup:
            return await self.page.topup(request, "spend" if spend else "recovery", key)
        if self.page and request.path == "/v1/session/fund":
            return await self.page.fund(request, key)
        if request.path == "/v1/session/create":
            return await self.create(request, key)
        require(not request.can_read_body and "Idempotency-Key" not in request.headers)
        require(balance or request.path == "/v1/session/close")
        return self.lookup("spend" if spend else "recovery", key, not balance)

    async def handle(self, request):
        if self.active >= 4:
            return web.json_response({"error": "retry_later"}, status=429)
        self.active += 1
        try:
            result = await self.dispatch(request)
            waiting = (
                request.path == "/v1/session/close" and result["state"] == "closing"
            )
            return web.json_response(result, status=202 if waiting else 200)
        except Failure as exc:
            return web.json_response({"error": exc.code}, status=exc.status)
        except Exception:  # noqa: BLE001 - never expose upstream or storage details
            return web.json_response({"error": "retry_same_request"}, status=503)
        finally:
            self.active -= 1

    def register(self, app):
        app.router.add_post("/v1/session/create", self.handle)
        app.router.add_get("/v1/session/balance", self.handle, allow_head=False)
        app.router.add_post("/v1/session/close", self.handle)


def unauthorized():
    return error(
        401,
        "An active Prepaid Key is required.",
        "invalid_api_key",
        **{"WWW-Authenticate": "Bearer"},
    )


def coding_models(pilot, changes, meters, retired, terms=f.TERMS):
    """Describe one unambiguous tool-capable offer per OpenAI model ID."""

    def compatible(policy):
        return (policy.mint, policy.unit, policy.keyset) == (
            terms["mint"],
            terms["unit"],
            terms["keyset_id"],
        )

    candidates = {}
    if pilot and pilot.policy in changes and compatible(pilot.policy):
        candidates[pilot.model] = [
            {
                "pricing": "fixed",
                "price": pilot.policy.price,
                "route_id": pilot.route,
                "coding": pilot.describe(),
                "max_tender": changes[pilot.policy].limit,
                "mint": pilot.policy.mint,
                "unit": pilot.policy.unit,
                "keyset": pilot.policy.keyset,
            }
        ]
    for meter in (meters or {}).values():
        if meter.structured and compatible(meter.policy):
            # Count paused/offline duplicates too. Never switch prices on outages.
            candidates.setdefault(meter.model, []).append(
                meter.describe() if meter.available else None
            )

    models = []
    for model, offers in sorted(candidates.items()):
        if model in retired or len(offers) != 1 or offers[0] is None:
            continue
        offer = offers[0]
        entry = {
            "id": model,
            "object": "model",
            "created": 0,
            "owned_by": "clear402",
            "supported_api_endpoints": ["chat.completions"],
            "architecture": {"input_modalities": ["text"]},
            "supported_parameters": ["tools"],
            "clear402": [offer],
        }
        if offer["coding"].get("image_input"):
            entry["architecture"]["input_modalities"].append("image")
        if context := offer["coding"].get("context_tokens"):
            entry["context_length"] = context
        models.append(entry)
    return models
