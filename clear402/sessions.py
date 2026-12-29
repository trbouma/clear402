"""Private phase-one session custody. No inference or revenue wallet access."""

import json
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager

from aiohttp import web

from . import funding as f
from .funding import Failure, digest, require
from .settlement import fingerprint
from .sharing import standard


def describe(job):
    # Pending inputs are unverified. A closed result is only a replayable refund.
    available = f.inspect(job["token"], f.CREDIT)[0] if job["state"] == "active" else 0
    return {
        **f.TERMS,
        "session_id": job["id"],
        "state": job["state"],
        "available": available,
        "reserved": 0,
    }


class Sessions:
    def __init__(self, gateway):
        if not gateway.tokens:
            raise ValueError("Sessions require token refresh")
        try:
            self.backend = gateway.select(f.TERMS)
        except Failure:
            raise ValueError(
                "Sessions require Clear Brazil Inference Credits"
            ) from None
        self.gateway = gateway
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
            and job["credit"] == f.TERMS
        )
        return job

    def save(self, db, job):
        db.execute(
            "UPDATE api_sessions SET sealed=? WHERE creation=?",
            (self.gateway.seal(job), job["creation"]),
        )

    @staticmethod
    def reserve(db, creation, notes):
        db.executemany(
            "INSERT INTO session_proofs VALUES (?, ?)",
            [(fingerprint(f.CREDIT.mint, note), creation) for note in notes],
        )

    def prepare(self, creation, recovery, spend, token):
        amount, notes = f.inspect(token, f.CREDIT)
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
                require(0 < amount <= self.backend.refresh_limit)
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
                    credit=f.TERMS,
                    token=token,
                    state="pending",
                    retry=secrets.token_hex(32),
                    created=int(time.time()),
                )
                db.execute(
                    "INSERT INTO api_sessions VALUES (?, ?, ?, ?)",
                    (creation, spend, recovery, self.gateway.seal(job)),
                )
                self.reserve(db, creation, notes)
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
        job = self.prepare(creation, recovery, spend, token)
        if job["state"] != "pending":
            return describe(job)
        require(
            time.time() < job["created"] + f.RECOVERY_SECONDS, 409, "review_required"
        )
        require(creation not in self.busy, 409, "deposit_pending")
        self.busy.add(creation)
        try:
            result = await self.backend.exchange(
                "refresh", {"token": job["token"]}, job["retry"]
            )
            _, notes = f.inspect(result["token"], f.CREDIT)
            with self.transaction() as db:
                # Another worker may already have activated or even closed it.
                current = self.load(db, "creation", creation)
                if current["state"] != "pending":
                    return describe(current)
                f.verified(current == job)
                self.reserve(db, creation, notes)
                job.update(token=result["token"], state="active")
                del job["retry"]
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

    def lookup(self, role, key, close):
        with self.transaction() as db:
            job = self.load(db, role, key)
            require(
                job and (role == "recovery" or job["state"] != "closed"),
                401,
                "invalid_key",
            )
            if not close:
                return describe(job)
            require(job["state"] in ("active", "closed"), 409, "deposit_pending")
            amount, notes = f.inspect(job["token"], f.CREDIT)
            if job["state"] == "active":
                # Release only the returned proofs. Keep spent deposit tombstones.
                for note in notes:
                    deleted = db.execute(
                        "DELETE FROM session_proofs WHERE fingerprint=? AND creation=?",
                        (fingerprint(f.CREDIT.mint, note), job["creation"]),
                    )
                    f.verified(deleted.rowcount == 1)
                job["state"] = "closed"
                self.save(db, job)
            return {**describe(job), "refund": amount, "token": job["token"]}

    async def dispatch(self, request):
        require(not request.query_string and "X-Cashu" not in request.headers)
        balance = request.method == "GET"
        spend = request.headers.get("Authorization", "").startswith("Bearer sk-")
        require(balance or not spend, 403, "recovery_required")
        prefix = "Bearer sk-" if spend else "Bearer rk-"
        try:
            key = digest(f.credential(request, "Authorization", prefix))
        except Failure:
            raise Failure(401, "invalid_key") from None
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
            return web.json_response(await self.dispatch(request))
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
