"""Opt-in Clear funding. Never submit these tokens to inference."""

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing

from acorn.b_dhke import hash_to_curve
from acorn.payment_request import decode_payment_request
from acorn.token_codec import decode_cashu_token
from aiohttp import ClientSession, ClientTimeout, UnixConnector, web
from stroma import Entities, Keys

from .funding_routes import Destination, destinations, unique
from .routes import Policy
from .sharing import standard

CREDIT = Policy(
    "https://brazil-mint.safebox.dev",
    "cmu-008057f10479383f",
    "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
)
RECEIVER = "npub146jxggcq8l034yjdsydzuwe4c3n5sc7zpk6msrsh4r9ar4n0flzstw7vl7"
RELAY = "wss://spurline.safebox.dev"
MAX = 1000
INFERENCE_QUOTE_MAX = 100_000
RECOVERY_SECONDS = 86400
TOKEN_PATHS = {op: "/v1/funding/" + op for op in ("refresh", "split", "checkstate")}
QUOTE = "/v1/payment/quote"
CLAIM = "/v1/payment/claim"
MERGE = "/v1/token/consolidate"
TERMS = {"mint": CREDIT.mint, "unit": CREDIT.unit, "keyset_id": CREDIT.keyset}
DISCOVERY = dict(
    **TERMS,
    quote="/v1/funding/quote",
    status="/v1/funding/quote/{quote}",
    claim="/v1/funding/claim",
    max_amount=MAX,
    max_quote_amount=INFERENCE_QUOTE_MAX,
    fee=0,
    receiver=RECEIVER,
    relay=RELAY,
)
KEY = re.compile("[0-9a-f]{64}")
REF = re.compile("[0-9a-f]{32}")


class Failure(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


def require(ok, status=400, code="invalid_request"):
    if not ok:
        raise Failure(status, code)


def verified(ok):
    require(ok, 502, "invalid_mint_response")


def session_capacity(credit, limit):
    # Clear's split and consolidation protocols use a signed 31-bit amount.
    # Only a full-size Inference Credit session can exceed a single deposit.
    if credit == TERMS and limit == INFERENCE_QUOTE_MAX:
        return 2**31 - 1
    return limit


async def read(stream, limit):
    body = bytearray()
    async for chunk in stream.iter_chunked(4096):
        if len(body) + len(chunk) > limit:
            raise ValueError
        body.extend(chunk)
    obj = json.loads(body, object_pairs_hook=unique)
    if type(obj) != dict:
        raise ValueError
    return obj


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def credential(request, name, prefix=""):
    values = request.headers.getall(name, [])
    require(
        len(values) == 1
        and values[0].startswith(prefix)
        and KEY.fullmatch(values[0][len(prefix) :])
    )
    return values[0][len(prefix) :]


def inspect(token, credit, *, minted=False):
    # Mint responses travel in bounded JSON. An uncombined deposit can
    # contain more small notes than fit in the inference payment header.
    try:
        proofs = credit.token_proofs(token, max_chars=65536 if minted else 8192)
        if len(proofs) > 128 or any(
            p.witness
            or p.secret.lstrip().startswith(("[", "{"))
            or len(p.secret) > 512
            or p.amount & (p.amount - 1)
            or not re.fullmatch("0[23][0-9a-fA-F]{64}", p.C)
            for p in proofs
        ):
            raise ValueError
        return sum(p.amount for p in proofs), {p.secret for p in proofs}
    except (TypeError, ValueError, AttributeError):
        raise Failure(400, "invalid_token") from None


def validate_quote(data, amount, dest):
    verified(
        all(data.get(k) == v for k, v in dest.terms.items())
        and type(data.get("amount")) is int
        and data["amount"] == amount
        and type(data.get("expires")) is int
        and REF.fullmatch(data.get("quote", ""))
        and data.get("status") in ("UNPAID", "DETECTED", "PAID", "CLAIMED", "EXPIRED")
    )
    if data["status"] == "UNPAID" and "request" in data:
        qr = decode_payment_request(data["request"])
        (transport,) = qr.transports
        profile = Entities.decode(transport.target)
        verified(
            qr.payment_id == data["quote"]
            and qr.amount == amount
            and qr.single_use is True
            and qr.mints == (dest.credit.mint,)
            and qr.mint_list_preferred is False
            and qr.unit == dest.credit.unit
            and transport.transport_type == "nostr"
            and ("n", "17") in transport.tags
            and profile["relay"] == dest.relay
            and Keys(pub_k=profile["pubkey"]).public_key_bech32() == dest.receiver
        )


async def upstream(socket, path, body=None, headers=None):
    # Operator-provisioned Unix socket only. No redirects or proxy env.
    async with (
        ClientSession(
            connector=UnixConnector(path=socket),
            timeout=ClientTimeout(total=15),
            auto_decompress=False,
            headers={"Accept-Encoding": "identity"},
        ) as session,
        session.request(
            "GET" if body is None else "POST",
            "http://localhost" + path,
            json=body,
            headers=headers,
            allow_redirects=False,
        ) as r,
    ):
        if r.status != 200:
            if r.status in (400, 404, 409, 429):
                raise Failure(
                    r.status,
                    "mint_rejected" if r.status != 429 else "retry_later",
                )
            raise Failure(503, "retry_same_request")
        return await read(r.content, 65536)


class Backend:
    """One pinned credit. No mutable request-specific routing state."""

    def __init__(self, gateway, dest):
        self.gateway = gateway
        self.dest = dest
        self.socket = dest.socket

    async def upstream(self, path, body=None, headers=None):
        return await upstream(self.socket, path, body, headers)

    @property
    def quote_limit(self):
        # Only the pinned mint, unit and keyset qualify. Public combined
        # claims still use the original consolidation limit.
        return INFERENCE_QUOTE_MAX if self.dest.terms == TERMS else MAX

    async def quote(self, request, data):
        return await self.issue_quote(credential(request, "Idempotency-Key"), data)

    async def issue_quote(self, retry, data):
        require(
            set(data) == {"unit", "keyset_id", "amount", "claim_hash"}
            and data["unit"] == self.dest.credit.unit
            and data["keyset_id"] == self.dest.credit.keyset
            and type(data["amount"]) is int
            and 1 <= data["amount"] <= self.quote_limit
            and isinstance(data["claim_hash"], str)
            and KEY.fullmatch(data["claim_hash"])
            and data["claim_hash"] != hashlib.sha256(bytes.fromhex(retry)).hexdigest()
        )
        self.gateway.check_creation(retry, self.dest, data)
        result = await self.upstream(QUOTE, data, {"Idempotency-Key": retry})
        validate_quote(result, data["amount"], self.dest)
        ref = result["quote"]
        self.gateway.remember(
            {
                "ref": ref,
                "creation": digest(retry),
                "verifier": data["claim_hash"],
                "credit": self.dest.terms,
                "receiver": self.dest.receiver,
                "relay": self.dest.relay,
                "step": 0,
                "amount": data["amount"],
                "expires": result["expires"],
            }
        )
        reply = self.public(result, show=True)
        if reply["status"] == "CLAIMED" and "result" not in self.gateway.open_by_ref(
            ref
        ):
            reply["status"] = "PAID"
        return reply

    def public(self, result, show=False):
        reply = {
            k: result[k]
            for k in ("quote", "expires", "status", "amount", *self.dest.terms)
        }
        if show and result["status"] == "UNPAID":
            reply["request"] = result["request"]
        return reply

    async def status(self, job, headers):
        result = await self.upstream(QUOTE + "/" + job["ref"], headers=headers)
        validate_quote(result, job["amount"], self.dest)
        verified(result["quote"] == job["ref"] and result["expires"] == job["expires"])
        reply = self.public(result)
        if reply["status"] == "CLAIMED" and "result" not in job:
            reply["status"] = "PAID"  # Mint delivery may precede gateway consolidation.
        return reply

    async def check_existing(self, secrets_):
        # Read-only screening before binding a combined claim. The mint still
        # validates every signature and serializes competing spends at swap.
        ys = {hash_to_curve(s.encode()).serialize().hex() for s in secrets_}
        rows = (await self.upstream("/v1/checkstate", {"Ys": sorted(ys)}))["states"]
        verified(len(rows) == len(ys) and {row["Y"] for row in rows} == ys)
        require(
            all(row["state"] == "UNSPENT" for row in rows), 409, "existing_unavailable"
        )

    async def claim(self, job, data, headers, retry, *, combined_limit=MAX):
        ref = job["ref"]
        old = data.get("token", "")
        require(isinstance(old, str) and ("token" not in data or old))
        binding = digest(json.dumps([ref, retry, old]))
        if job["step"]:
            require(job["binding"] == binding, 409, "retry_original")
            if "result" in job:
                return job["result"]
        else:
            if old:
                amount, existing = inspect(old, self.dest.credit)
                require(amount + job["amount"] <= combined_limit, 400, "combined_limit")
                cap = (await self.upstream("/v1/info")).get(
                    "clear_token_consolidate", {}
                )
                require(
                    cap.get("mode") == "on"
                    and cap.get("path") == MERGE
                    and cap.get("fee") == 0
                    and cap.get("recovery_seconds") == 86400,
                    409,
                    "consolidation_unavailable",
                )
            status = await self.status(job, headers)
            require(status["status"] == "PAID", 409, "not_paid")
            if old:
                await self.check_existing(existing)
            job.update(step=1, retry=digest(retry), binding=binding, old=old)
            self.gateway.save(job)

        try:
            return await self.finish(job, headers)
        except Failure as exc:
            if exc.code == "review_required" or exc.status in (400, 404, 409):
                raise Failure(409, "review_required") from None
            raise Failure(503, "claim_pending") from None

    async def finish(self, job, headers):
        old = job["old"]
        ref = job["ref"]
        if job["step"] == 1:
            paid = await self.upstream(CLAIM, {"quote": ref}, headers)
            validate_quote(paid, job["amount"], self.dest)
            verified(
                paid["quote"] == ref
                and paid["status"] == "CLAIMED"
                and paid["expires"] == job["expires"]
            )
            token = paid["token"]
            value, notes = inspect(token, self.dest.credit, minted=True)
            verified(value == job["amount"])
            if old:
                _, existing = inspect(old, self.dest.credit)
                verified(notes.isdisjoint(existing))
                require(len(notes) + len(existing) <= 128, 409, "review_required")
                job.update(
                    step=2,
                    received=token,
                    merge_key=secrets.token_hex(32),
                    deadline=int(time.time()) + 86300,
                )
                self.gateway.save(job)
        if old:
            require(time.time() < job["deadline"], 409, "review_required")
            merged = await self.upstream(
                MERGE,
                {"tokens": [job["received"], job["old"]]},
                {"Idempotency-Key": job["merge_key"]},
            )
            token = merged["token"]
            value, outputs = inspect(token, self.dest.credit)
            previous, existing = inspect(old, self.dest.credit)
            verified(
                all(merged.get(k) == v for k, v in self.dest.terms.items())
                and type(merged.get("amount")) is int
                and value == merged["amount"] == previous + job["amount"]
                and outputs.isdisjoint(
                    existing
                    | inspect(job["received"], self.dest.credit, minted=True)[1]
                )
            )
        result = dict(
            **self.dest.terms,
            quote=ref,
            status="CLAIMED",
            amount=value,
            funded_amount=job["amount"],
            token=token,
        )
        for field in ("old", "received", "merge_key"):
            job.pop(field, None)
        job.update(step=job["step"] + 1, result=result)
        self.gateway.save(job)
        return result

    async def proof_status(self, data):
        require(set(data) == {"Ys"})
        ys = data["Ys"]
        require(
            isinstance(ys, list)
            and 1 <= len(ys) <= 128
            and all(
                isinstance(y, str) and re.fullmatch("0[23][0-9a-f]{64}", y) for y in ys
            )
            and len(set(ys)) == len(ys)
        )
        reply = await self.upstream("/v1/checkstate", {"Ys": ys})
        rows = reply.get("states")
        verified(isinstance(rows, list) and len(rows) == len(ys))
        by_id = {}
        for row in rows:
            verified(
                isinstance(row, dict)
                and row.get("Y") in ys
                and row.get("state") in ("PENDING", "SPENT", "UNSPENT")
            )
            by_id[row["Y"]] = row["state"]
        verified(len(by_id) == len(ys))
        return {"states": [{"Y": y, "state": by_id[y]} for y in ys]}

    @property
    def refresh_limit(self):
        return self.gateway.inference_refresh_max if self.dest.terms == TERMS else MAX

    async def exchange(self, operation, data, retry, *, session_total=None):
        split = operation == "split"
        require(set(data) == ({"token", "amount"} if split else {"token"}))
        require(isinstance(data["token"], str))
        total, seen = inspect(data["token"], self.dest.credit)
        limit = MAX if split else self.refresh_limit
        if session_total is not None:
            # Only the internal top-up journal supplies a verified combined value.
            require(operation == "refresh" and total == session_total)
            limit = session_capacity(self.dest.terms, limit)
        require(1 <= total <= limit)
        if split:
            require(type(data["amount"]) is int and 0 < data["amount"] < total)

        path = "/v1/token/" + operation
        info = await self.upstream("/v1/info")
        verified(info.get("mint_url") == self.dest.credit.mint)
        cap = info.get("clear_token_" + operation)
        # In drain mode Clear only replays existing receipts. Never precheck
        # SPENT here: a successful exchange with a lost reply spent the input.
        require(
            isinstance(cap, dict)
            and cap.get("path") == path
            and cap.get("mode") in ("on", "drain")
            and type(cap.get("fee")) is int
            and cap["fee"] == 0
            and cap.get("recovery_seconds") == RECOVERY_SECONDS,
            409,
            "operation_unavailable",
        )
        result = await self.upstream(path, data, {"Idempotency-Key": retry})
        verified(
            all(result.get(k) == v for k, v in self.dest.terms.items())
            and type(result.get("amount")) is int
            and result["amount"] == total
        )

        def output(obj, amount):
            verified(
                isinstance(obj, dict)
                and type(obj.get("amount")) is int
                and obj["amount"] == amount
                and isinstance(obj.get("token"), str)
            )
            try:
                value, notes = inspect(obj["token"], self.dest.credit)
            except Failure:
                raise Failure(502, "invalid_mint_response") from None
            verified(value == amount and seen.isdisjoint(notes))
            seen.update(notes)
            return {"amount": value, "token": obj["token"]}

        if not split:
            return {**self.dest.terms, **output(result, total)}
        return {
            **self.dest.terms,
            "amount": total,
            "payment": output(result.get("payment"), data["amount"]),
            "change": output(result.get("change"), total - data["amount"]),
        }


class Gateway:
    def __init__(
        self,
        socket,
        database,
        cipher,
        routes,
        *,
        setting="",
        session_mints="",
        tokens=False,
        inference_refresh_max="",
    ):
        if inference_refresh_max and not re.fullmatch(
            r"[1-9][0-9]{3,4}|100000", inference_refresh_max
        ):
            raise ValueError(
                "Expected Inference Credit refresh maximum from 1000 to 100000"
            )
        self.inference_refresh_max = int(inference_refresh_max or MAX)
        if str(database) == ":memory:" or cipher is None:
            raise ValueError("Funding requires durable encrypted storage")
        legacy = Destination(CREDIT, socket, RECEIVER, RELAY)
        pins = destinations(setting, legacy, routes, tokens)
        self.backends = {key: Backend(self, pin) for key, pin in pins.items()}
        from .session_credits import Catalogue

        self.catalogue = Catalogue(self, session_mints, pins)
        self.tokens = tokens
        self.db = str(database) + ".funding"
        self.cipher = cipher
        self.busy = set()
        self.active = 0
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS funding (
                ref TEXT PRIMARY KEY, creation TEXT UNIQUE NOT NULL,
                claim TEXT UNIQUE, sealed BLOB NOT NULL)""")

    def open(self, row):
        job = json.loads(self.cipher.decrypt(row[1]))
        verified(job["ref"] == row[0])
        # The original encrypted journal only supported one receiver.
        if "receiver" not in job:
            verified(job["credit"] == TERMS)
            job.update(receiver=RECEIVER, relay=RELAY)
        return job

    def seal(self, job):
        return self.cipher.encrypt(json.dumps(job).encode())

    def remember(self, job):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO funding(ref,creation,sealed) VALUES(?,?,?)",
                (job["ref"], job["creation"], self.seal(job)),
            )
            row = db.execute(
                "SELECT ref,sealed FROM funding WHERE creation=?", (job["creation"],)
            ).fetchone()
            verified(row)
            stored = self.open(row)
            verified(all(stored[k] == v for k, v in job.items() if k != "step"))

    def save(self, job):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT ref,sealed FROM funding WHERE ref=?", (job["ref"],)
            ).fetchone()
            current = self.open(row)
            # Reject competing claims even across processes. Only the caller
            # that advanced this exact stage may issue the next upstream call.
            require(
                current["step"] + 1 == job["step"]
                and current.get("binding", job["binding"]) == job["binding"],
                409,
                "retry_original",
            )
            try:
                db.execute(
                    "UPDATE funding SET claim=?,sealed=? WHERE ref=?",
                    (job["retry"], self.seal(job), job["ref"]),
                )
            except sqlite3.IntegrityError:
                raise Failure(409, "claim_key_reused") from None

    def open_by_ref(self, ref):
        with closing(sqlite3.connect(self.db)) as db:
            row = db.execute(
                "SELECT ref,sealed FROM funding WHERE ref=?", (ref,)
            ).fetchone()
        require(row, 404, "unknown_quote")
        return self.open(row)

    def load(self, ref, auth):
        job = self.open_by_ref(ref)
        require(
            hmac.compare_digest(
                job["verifier"], hashlib.sha256(bytes.fromhex(auth)).hexdigest()
            ),
            404,
            "unknown_quote",
        )
        return job

    def check_creation(self, retry, dest, data):
        # A known quote must never be replayed against a different mint.
        with closing(sqlite3.connect(self.db)) as db:
            row = db.execute(
                "SELECT ref,sealed FROM funding WHERE creation=?", (digest(retry),)
            ).fetchone()
        if row:
            job = self.open(row)
            require(
                job["credit"] == dest.terms
                and job["receiver"] == dest.receiver
                and job["relay"] == dest.relay
                and job["amount"] == data["amount"]
                and job["verifier"] == data["claim_hash"],
                409,
                "retry_original",
            )

    def select(self, data, *, qr=False):
        unit, keyset = data.get("unit"), data.get("keyset_id")
        require(isinstance(unit, str) and isinstance(keyset, str))
        backend = self.backends.get((unit, keyset))
        require(backend and (not qr or backend.dest.receiver))
        if "mint" in data:
            require(backend.dest.credit.mint == data["mint"])
        return backend

    def for_token(self, token, *, session=False, refresh=False):
        # Decode locally for routing only. Backend revalidates every proof
        # against its pinned policy before contacting that mint.
        require(
            isinstance(token, str) and len(token) <= 8192 and token.startswith("cashuB")
        )
        try:
            decoded = decode_cashu_token(token)
            (mint,) = decoded.get_mints()
            (keyset,) = {p.id for p in decoded.get_proofs()}
        except (TypeError, ValueError, AttributeError):
            raise Failure(400, "invalid_token") from None
        terms = {"mint": mint, "unit": decoded.unit, "keyset_id": keyset}
        if session:
            return self.catalogue.backend(terms)
        if refresh and mint in self.catalogue.sockets:
            backend = self.catalogue.backend(terms)
            if self.catalogue.label(backend):
                return backend
        return self.select(terms)

    async def dispatch(self, request):
        require(not request.query and "X-Cashu" not in request.headers)
        data = {}
        if request.method == "POST":
            require(request.content_type == "application/json")
            try:
                data = await read(request.content, 10000)
                if "token" in data:
                    # Claim bindings, consolidation and mint retries use original V4.
                    data["token"] = standard(data["token"])
            except (ValueError, RecursionError):
                raise Failure(400, "invalid_request") from None
            operation = request.match_info.route.name
            if operation in TOKEN_PATHS:
                require("Authorization" not in request.headers)
                if operation == "checkstate":
                    require("Idempotency-Key" not in request.headers)
                    if set(data) == {"Ys"}:
                        # Unqualified proof IDs have always meant Clear Brazil.
                        backend = self.select(TERMS)
                    else:
                        require(set(data) == {"Ys", "unit", "keyset_id"})
                        backend = self.select(data)
                    return await backend.proof_status({"Ys": data["Ys"]})
                return await self.for_token(
                    data.get("token"), refresh=operation == "refresh"
                ).exchange(operation, data, credential(request, "Idempotency-Key"))
            if request.path == DISCOVERY["quote"]:
                require("Authorization" not in request.headers)
                return await self.select(data, qr=True).quote(request, data)
            require(set(data) in ({"quote"}, {"quote", "token"}))
            ref = data["quote"]
        else:
            ref = request.match_info["quote"]
        require(isinstance(ref, str) and REF.fullmatch(ref))
        auth = credential(request, "Authorization", "Bearer ")
        headers = {"Authorization": "Bearer " + auth}
        job = self.load(ref, auth)
        backend = self.select(job["credit"], qr=True)
        verified(
            backend.dest.terms == job["credit"]
            and backend.dest.receiver == job["receiver"]
            and backend.dest.relay == job["relay"]
        )
        if request.method == "GET":
            return await backend.status(job, headers)
        retry = credential(request, "Idempotency-Key")
        require(retry != auth and digest(retry) != job["creation"])
        require(ref not in self.busy, 409, "claim_in_progress")
        self.busy.add(ref)
        try:
            return await backend.claim(job, data, headers, retry)
        finally:
            self.busy.remove(ref)

    async def handle(self, request):
        if self.active >= 8:
            return web.json_response({"error": "retry_later"}, status=429)
        self.active += 1
        try:
            return web.json_response(await self.dispatch(request))
        except Failure as exc:
            return web.json_response({"error": exc.code}, status=exc.status)
        except Exception:  # noqa: BLE001 - redact untrusted data
            # No bearer data or upstream diagnostics in error bodies or logs.
            return web.json_response({"error": "retry_same_request"}, status=503)

        finally:
            self.active -= 1

    def register(self, app, *, sessions=False):
        if self.catalogue.sockets:
            if not sessions or not self.tokens:
                raise ValueError(
                    "Trusted session mints require sessions and token refresh"
                )
            app.cleanup_ctx.append(self.catalogue.lifecycle)
        if any(b.dest.receiver for b in self.backends.values()):
            app.router.add_post(DISCOVERY["quote"], self.handle)
            app.router.add_get(DISCOVERY["status"], self.handle, allow_head=False)
            app.router.add_post(DISCOVERY["claim"], self.handle)
        if self.tokens:
            for operation, path in TOKEN_PATHS.items():
                app.router.add_post(path, self.handle, name=operation)
        return self.offers(sessions)

    def offers(self, sessions):
        offers = []
        info = {"funding_credits": offers}
        for backend in [*self.backends.values(), *self.catalogue.published()]:
            dest = backend.dest
            offer = dict(dest.terms, max_amount=MAX, fee=0)
            if dest.receiver:
                offer.update({k: DISCOVERY[k] for k in ("quote", "status", "claim")})
                offer.update(receiver=dest.receiver, relay=dest.relay)
                if backend.quote_limit > MAX:
                    offer["max_quote_amount"] = backend.quote_limit
            if self.tokens:
                if (dest.credit.unit, dest.credit.keyset) in self.backends:
                    offer.update(
                        TOKEN_PATHS, recovery_seconds=RECOVERY_SECONDS, max_ys=128
                    )
                else:
                    offer.update(
                        refresh=TOKEN_PATHS["refresh"],
                        recovery_seconds=RECOVERY_SECONDS,
                    )
                if backend.refresh_limit > MAX:
                    offer["max_refresh_amount"] = backend.refresh_limit
            label = dest.independent_session_name or self.catalogue.label(backend)
            if sessions and label:
                offer["session_funding"] = {
                    "name": label,
                    "allow_without_models": True,
                }
            offers.append(offer)
            if (
                dest.terms == TERMS
                and dest.receiver == RECEIVER
                and dest.relay == RELAY
            ):
                info["funding"] = offer
        return info
