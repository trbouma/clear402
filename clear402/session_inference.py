"""Opt-in OpenAI adapter around the existing metered coding purchase journal."""

import asyncio
import fcntl
import json
import logging
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import replace

from aiohttp import web

from . import change, coding, funding, gemini, hosted, lingsante, metered, qwen3
from .completions import error
from .funding import Failure, digest, require
from .sessions import SESSION_CREDIT, describe, identity, policy

# Keep successful lookup events separate from access logs. The reference is
# random per lookup, never a session, request, content or payment identifier.
LOOKUPS = logging.getLogger(__name__ + ".lookup")
LOOKUPS.setLevel(logging.INFO)
if not LOOKUPS.hasHandlers():
    LOOKUPS.addHandler(logging.StreamHandler())

# Per spending key, across all models. Leave time for inference and
# settlement within the shared proxy's 690-second response window.
MAX_WAITERS = 4
QUEUE_WAIT_SECONDS = 45


CLIENT_EFFORTS = ("off", "none", "minimal", "low", "medium", "high", "xhigh", "max")


def claude_estimate(data):
    """Size the entire canonical request locally, including tools and results.

    The bundled BPE is a proxy, not Anthropic's tokenizer. Pad its count by
    50%, reserve at least half the UTF-8 bytes and never exceed legacy sizing.
    Settlement independently checks reported usage against the signed bounds.
    """
    raw = coding.canonical(data, max_chars=coding.EXTENDED_CHARS)
    size = len(raw.encode())
    try:
        count = len(qwen3.tokenizer().encode(raw, add_special_tokens=False).ids)
        return min(size, max((size + 1) // 2, (3 * count + 1) // 2))
    except Exception:  # noqa: BLE001 - no prompt or tokenizer errors in logs
        logging.getLogger(__name__).warning(
            "Claude sizing unavailable, using byte limit"
        )
        return None


class SessionRequestError(ValueError):
    """Only fixed, public validation messages may be returned to the client."""


def parse(data, meter):
    # Request a complete upstream answer. Emit SSE only after durable settlement.
    stream = data.pop("stream", False)
    options = data.pop("stream_options", {})
    if (
        type(stream) is not bool
        or not isinstance(options, dict)
        or (options and (not stream or set(options) != {"include_usage"}))
    ):
        raise SessionRequestError(
            "Use a boolean stream value and only set stream_options.include_usage when streaming."
        )
    usage = options.get("include_usage", False)
    if type(usage) is not bool:
        raise SessionRequestError("stream_options.include_usage must be a boolean.")
    if "clear402_context" in data:
        raise SessionRequestError("Omit clear402_context when using a Prepaid Key.")
    data["stream"] = False
    # Goose can represent plain text using OpenAI content parts.
    messages = data.get("messages")
    if not isinstance(messages, list) or not 1 <= len(messages) <= coding.MAX_MESSAGES:
        raise SessionRequestError(f"Send between 1 and {coding.MAX_MESSAGES} messages.")
    for message in messages:
        if not isinstance(message, dict):
            raise SessionRequestError("Each message must be an object with a role.")
        content = message.get("content")
        if isinstance(content, list):
            if meter.route in lingsante.ROUTES and any(
                isinstance(p, dict) and p.get("type") == "image_url" for p in content
            ):
                continue
            if not all(
                isinstance(p, dict)
                and set(p) == {"type", "text"}
                and p["type"] == "text"
                and isinstance(p["text"], str)
                for p in content
            ):
                raise SessionRequestError("Session messages support text content only.")
            message["content"] = "".join(p["text"] for p in content)
    # Keep large client output defaults in the binding. The offer and balance
    # constrain generation. Only these routes enforce a fixed upstream effort,
    # so discard their recognized preferences before binding payment or replay.
    request_limit = 16384
    if meter.route in (gemini.ROUTE, metered.CLAUDE_ROUTE):
        google = meter.route == gemini.ROUTE
        request_limit = 65536 if google else 128000
        effort = data.pop("reasoning_effort", "minimal" if google else "none")
        if not isinstance(effort, str) or effort.lower() not in CLIENT_EFFORTS:
            policy = (
                "This Gemini service uses minimal effort."
                if google
                else "This Claude service disables extended thinking."
            )
            raise SessionRequestError(
                "Omit reasoning_effort or choose "
                + ", ".join(CLIENT_EFFORTS)
                + ". "
                + policy
            )
    elif meter.route in (metered.CHEAPER_ROUTE, *lingsante.ROUTES):
        # Goose may include an effort preference and a large client default.
        # Keep the provider default and let the signed offer bound generation.
        request_limit = 262144
        effort = data.pop("reasoning_effort", "none")
        if not isinstance(effort, str) or effort.lower() not in CLIENT_EFFORTS:
            if meter.route in lingsante.ROUTES:
                raise SessionRequestError("Invalid reasoning_effort for ClearCare.")
            raise SessionRequestError("Invalid reasoning_effort for Cheaper Inference.")
    elif "reasoning_effort" in data:
        raise SessionRequestError("Omit reasoning_effort for this session model.")
    if "max_tokens" in data and "max_completion_tokens" in data:
        raise SessionRequestError(
            "Specify only one of max_tokens and max_completion_tokens."
        )
    limit = data.get("max_tokens", data.get("max_completion_tokens", 1))
    if type(limit) is not int or not 1 <= limit <= request_limit:
        raise SessionRequestError(
            f"max_tokens or max_completion_tokens must be an integer from 1 to {request_limit}."
        )
    _, canonical, _ = coding.parse(
        data,
        request_limit=request_limit,
        extended=meter.extended,
        vision=meter.route in lingsante.ROUTES,
    )
    return json.loads(canonical), stream, usage


def events(answer, usage):
    base = {k: answer[k] for k in ("id", "created", "model")}
    base["object"] = "chat.completion.chunk"
    choice = answer["choices"][0]
    message = choice["message"]

    def chunk(delta, finish=None):
        return dict(
            base, choices=[{"index": 0, "delta": delta, "finish_reason": finish}]
        )

    yield chunk({"role": "assistant"})
    content = message.get("content") or ""
    for offset in range(0, len(content), 512):
        yield chunk({"content": content[offset : offset + 512]})
    for i, call in enumerate(message.get("tool_calls", [])):
        yield chunk({"tool_calls": [dict(call, index=i)]})
    yield chunk({}, choice["finish_reason"])
    if usage:
        yield dict(base, choices=[], usage=answer["usage"])


def deliver(answer, stream, usage):
    if not stream:
        return web.json_response(answer, headers=metered.PRIVATE)
    # Buffered SSE also works behind a buffering proxy. No credentials, proofs
    # or settlement fields are ever part of the OpenAI response.
    body = "".join(
        "data: " + json.dumps(item) + "\n\n" for item in events(answer, usage)
    )
    return web.Response(
        text=body + "data: [DONE]\n\n",
        content_type="text/event-stream",
        headers={**metered.PRIVATE, "X-Accel-Buffering": "no"},
    )


class SessionInference:
    def __init__(self, store, meters, lock, wallet_lock, wallet, check_notes, accept):
        self.store = store
        self.images = None
        # Only admit reviewed coding profiles. Keep paused/offline meters for
        # settlement and never resolve an ambiguous ID by provider availability.
        self.groups = {}
        self.meters = self.groups.setdefault(identity(funding.CREDIT), {})
        for route, model in (
            (metered.QWEN_ROUTE, metered.QWEN_MODEL),
            (gemini.ROUTE, gemini.MODEL),
            (metered.CLAUDE_ROUTE, metered.CLAUDE_MODEL),
            (metered.CHEAPER_ROUTE, hosted.CHEAPER_MODEL),
            (metered.BOUMSTER_CODING, metered.BOUMSTER_MODELS[metered.BOUMSTER_CODING]),
        ):
            meter = meters.get(route)
            if meter is None and (
                route != metered.QWEN_ROUTE
                or store.independent
                or store.gateway.catalogue.sockets
            ):
                continue
            if (
                not meter
                or not meter.structured
                or meter.model != model
                or meter.route != route
                or (route == metered.QWEN_ROUTE and not meter.qwen)
                or (route == metered.BOUMSTER_CODING and not meter.boumster)
                or sum(
                    m.structured
                    and m.model == model
                    and identity(m.policy) == identity(meter.policy)
                    for m in meters.values()
                )
                != 1
            ):
                raise ValueError(
                    f"Session inference requires one compatible offer for {model}"
                )
            self.meters[model] = meter
        for meter in meters.values():
            if not meter.extra_session:
                continue
            credit = identity(meter.policy)
            backend = store.gateway.backends.get(credit[1:])
            if (
                not backend
                or identity(backend.dest.credit) != credit
                or not meter.structured
                or sum(
                    m.structured
                    and m.model == meter.model
                    and identity(m.policy) == credit
                    for m in meters.values()
                )
                != 1
            ):
                raise ValueError(
                    "Additional session offer requires one matching funded Clear route"
                )
            self.groups.setdefault(credit, {})[meter.model] = meter
        self.turns = {}
        self.lock = lock
        self.wallet_lock = wallet_lock
        self.wallet = wallet
        self.check_notes = check_notes
        self.accept = accept
        with store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS session_answers (
                creation TEXT NOT NULL, request TEXT NOT NULL, sealed BLOB NOT NULL,
                PRIMARY KEY(creation,request))""")

    def group(self, terms):
        return self.groups.get((terms["mint"], terms["unit"], terms["keyset_id"]), {})

    def online(self, terms):
        return [meter for meter in self.group(terms).values() if meter.available]

    @property
    def available(self):
        return [meter for meter in self.meters.values() if meter.available]

    @staticmethod
    def call_limit(meter):
        return min(
            meter.call_ceiling,
            meter.describe().get("max_charge_limit", meter.tender_limit),
        )

    def catalogue(self, models, terms):
        result = []
        for model in models:
            meter = self.group(terms).get(model["id"])
            if meter and model["clear402"][0]["route_id"] == meter.route:
                model["session"] = {"stream": True, "delivery": "after_settlement"}
                result.append(model)
        return result

    @contextmanager
    def exclusive(self, role, key):
        # Hold a process-safe lock through provider and wallet I/O, never a
        # SQLite write transaction. Crash releases the lock, not the reservation.
        with closing(sqlite3.connect(self.store.gateway.db)) as db:
            job = self.store.load(db, role, key)
        allowed = ("active", "closing", "closed") if role == "recovery" else ("active",)
        require(job and job["state"] in allowed, 401, "invalid_api_key")
        with open(self.store.gateway.db + "." + job["id"] + ".lock", "ab") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Failure(409, "purchase_busy") from None
            yield job["creation"]

    def replay(self, db, creation, key, binding):
        row = db.execute(
            "SELECT sealed FROM session_answers WHERE creation=? AND request=?",
            (creation, key),
        ).fetchone()
        if not row:
            return None
        saved = json.loads(self.store.gateway.cipher.decrypt(row[0]))
        funding.verified(saved["creation"] == creation and saved["request"] == key)
        require(saved["binding"] == binding, 409, "request_already_bound")
        return saved["answer"]

    @staticmethod
    def session_meter(meter, credit, amount):
        # Only internal reservations can tender the entire consolidated balance.
        # Never raise the public offer or the buyer's per-call ceiling.
        require(
            amount <= funding.session_capacity(credit, meter.tender_limit),
            409,
            "tender_limit_exceeded",
        )
        if amount > meter.tender_limit:
            return replace(meter, tender_limit=amount)
        return meter

    def reserve(self, job, data, key, binding, session_tokens=None):
        meter = self.group(job["credit"]).get(data["model"])
        require(meter is not None, 400, "invalid_messages")
        require(meter.available, 503, "provider_unavailable")
        require(job["token"], 402, "insufficient_credits")
        available = describe(job)["available"]
        meter = self.session_meter(meter, job["credit"], available)
        cap = min(available, self.call_limit(meter))
        if meter.boumster:
            # Bind retries to the original request but sign the exact bounded
            # payload sent to Ollama. Never truncate history or tool results.
            field = (
                "max_completion_tokens"
                if "max_completion_tokens" in data
                else "max_tokens"
            )
            data = dict(data)
            data[field] = min(data.get(field, meter.limit), meter.limit)
            bound = meter.overhead + (
                session_tokens
                if session_tokens is not None
                else len(
                    coding.canonical(data, max_chars=coding.EXTENDED_CHARS).encode()
                )
            )
            room = metered.BOUMSTER_LARGE_CONTEXT - bound
            require(room > 0, 400, "context_length_exceeded")
            data[field] = min(room, data[field])
        try:
            terms = meter.terms(
                data, cap, int(time.time()) + 300, session_tokens=session_tokens
            )
        except metered.BudgetExceeded:
            if meter.route == metered.CLAUDE_ROUTE and available >= self.call_limit(
                meter
            ):
                raise Failure(400, "call_limit_exceeded") from None
            raise Failure(402, "insufficient_credits") from None
        except ValueError:
            if meter.route in lingsante.ROUTES:
                raise Failure(400, "context_length_exceeded") from None
            raise Failure(402, "insufficient_credits") from None
        retry = secrets.token_hex(32)
        return {
            "request": key,
            "model": meter.model,
            "route": meter.route,
            "binding": binding,
            "cap": cap,
            "retry": retry,
            "quote": meter.quote(terms),
            "operation": change.digest("session-qwen-v1", job["id"], retry, binding),
        }, data

    def update(self, job, answer=None, token=None, *, uncharged=False):
        with self.store.transaction() as db:
            current = self.store.load(db, "creation", job["creation"])
            # The only allowed concurrent mutation is the funder's close.
            funding.verified(current == job or current == dict(job, state="closing"))
            saved = current.pop("purchase")
            if answer is not None:
                if token:
                    _, notes = funding.inspect(token, policy(job))
                    self.store.reserve(db, job, notes)
                if not uncharged:
                    current["token"] = token
                record = {
                    "creation": job["creation"],
                    "request": saved["request"],
                    "binding": saved["binding"],
                    "answer": answer,
                }
                db.execute(
                    "INSERT INTO session_answers VALUES (?,?,?)",
                    (
                        job["creation"],
                        saved["request"],
                        self.store.gateway.seal(record),
                    ),
                )
            if current["state"] == "closing":
                self.store.finalize(db, current)
            else:
                self.store.save(db, current)

    async def settle(self, job, data, session_tokens=None):
        # Only the caller that persisted a fresh reservation may generate.
        # Recovery can finish an existing receipt but never buy another answer.
        saved = job["purchase"]
        if saved.get("kind") == "image":
            require(self.images is not None, 503, "purchase_pending")
            return await self.images.settle(job)
        # Pre-multi-model reservations could only have used OpenRouter.
        meter = self.group(job["credit"]).get(saved.get("model", metered.QWEN_MODEL))
        require(
            meter is not None and saved.get("route", metered.QWEN_ROUTE) == meter.route,
            503,
            "purchase_pending",
        )
        token = job["token"]
        proofs = meter.tender(token)
        amount = sum(p.amount for p in proofs)
        meter = self.session_meter(meter, job["credit"], amount)
        purchase = metered.Purchase(
            saved["retry"], saved["operation"], token, proofs, amount, saved["quote"]
        )
        async with self.lock:
            with closing(sqlite3.connect(meter.database)) as db:
                prior = db.execute(
                    "SELECT operation FROM metered_receipts WHERE retry=?",
                    (purchase.retry,),
                ).fetchone()
                if prior:
                    funding.verified(prior[0] == purchase.operation)
                elif data is None:
                    # Interrupted before the durable metered receipt. Never release
                    # a missing receipt on its own as evidence of unspent value.
                    require(
                        await self.check_notes(meter.policy, proofs) is None,
                        503,
                        "purchase_pending",
                    )
                    self.update(job)
                    return None
                else:
                    failure = await meter.prepare(
                        db,
                        purchase,
                        data,
                        saved["cap"],
                        self.check_notes,
                        session_tokens=session_tokens,
                    )
                    if failure is not None:
                        if (
                            failure.status == 409
                            and "X-Clear402-Failure" not in failure.headers
                        ):
                            raise Failure(409, "review_required")
                        self.update(job)
                        return failure
                async with self.wallet_lock:
                    result = await meter.finish(db, self.wallet, self.accept, purchase)
                require(result.status == 200, 503, "purchase_pending")
                body = json.loads(result.body)
                payment = body["payment"]
                remaining = amount - payment["charged"]
                replacement = payment.get("change_token")
                funding.verified(
                    body["settlement"] == "settled"
                    and 0 < payment["charged"] <= saved["cap"]
                    and payment["received"] == amount
                    and payment["change"] == remaining
                    and (
                        funding.inspect(replacement, policy(job))[0]
                        if replacement
                        else 0
                    )
                    == remaining
                )
                answer = {
                    k: body[k]
                    for k in ("id", "object", "created", "model", "choices", "usage")
                }
                self.update(job, answer, replacement)
                return answer

    async def run(self, spend, data, key, request):
        # asyncio.Lock admits waiters FIFO. The admission table bounds queued
        # bodies and guards against duplicate purchases while the lock is held.
        binding = change.digest(data)
        lock, admitted = self.turns.setdefault(spend, (asyncio.Lock(), {}))
        require(
            key not in admitted and binding not in admitted.values(),
            409,
            "purchase_busy",
        )
        if len(admitted) >= 1 + MAX_WAITERS:
            return error(
                429,
                "Session queue full. This request was not charged. Try again later.",
                "session_queue_full",
                **{"Retry-After": "5"},
            )
        admitted[key] = binding
        try:
            # Only time out admission. Cancelling a purchase during settlement
            # would leave an uncertain payment in the recovery journal.
            try:
                async with asyncio.timeout(QUEUE_WAIT_SECONDS):
                    await lock.acquire()
            except TimeoutError:
                return error(
                    429,
                    "Session queue wait expired. This request was not charged. Try again later.",
                    "session_queue_timeout",
                    **{"Retry-After": "5"},
                )
            try:
                # aiohttp may keep the handler alive after the client leaves.
                transport = request.transport
                require(
                    transport is not None and not transport.is_closing(),
                    499,
                    "client_disconnected",
                )
                # Reload the session and validate the latest change before spending.
                return await self.purchase(spend, data, key, binding)
            finally:
                lock.release()
        finally:
            del admitted[key]
            if not admitted:
                del self.turns[spend]

    async def purchase(self, spend, data, key, binding):
        # Keep tokenizer initialization and encoding off the event loop and
        # outside database transactions. Replay and recovery use saved receipts.
        session_tokens = None
        if data["model"] == metered.BOUMSTER_MODELS[metered.BOUMSTER_CODING]:
            session_tokens = await asyncio.to_thread(qwen3.estimate, data)
        elif data["model"] == metered.CLAUDE_MODEL:
            session_tokens = await asyncio.to_thread(claude_estimate, data)
        with self.exclusive("spend", spend) as creation:
            with self.store.transaction() as db:
                job = self.store.load(db, "creation", creation)
                require(job["state"] == "active", 401, "invalid_api_key")
                replay = self.replay(db, creation, key, binding)
                if replay:
                    return replay
                require("topup" not in job, 409, "topup_pending")
                pending = job.get("purchase")
                if pending:
                    require(
                        pending["request"] == key and pending["binding"] == binding,
                        409,
                        "purchase_pending",
                    )
                else:
                    job["purchase"], data = self.reserve(
                        job, data, key, binding, session_tokens
                    )
                    self.store.save(db, job)
            result = await self.settle(job, None if pending else data, session_tokens)
            require(result is not None, 409, "purchase_not_charged")
            return result

    def completed_answer(self, spend, key, binding):
        # A lookup must never enter the purchase queue, even on a cache miss.
        with closing(sqlite3.connect(self.store.gateway.db)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            job = self.store.load(db, "spend", spend)
            require(job and job["state"] == "active", 401, "invalid_api_key")
            answer = self.replay(db, job["creation"], key, binding)
            require(answer is not None, 404, "answer_not_found")
            reference = secrets.token_hex(12)
            response = web.json_response(
                {"binding": binding, "answer": answer},
                headers={
                    **metered.PRIVATE,
                    "X-Clear402-Delivery": "lookup",
                    "X-Clear402-Lookup-ID": reference,
                },
            )
            LOOKUPS.info("clear402 completed_answer_found lookup_id=%s", reference)
            return response

    async def complete(self, request):
        try:
            require(
                not request.query_string
                and request.content_type == "application/json"
                and "X-Clear-Token-Format" not in request.headers
            )
            keys = request.headers.getall("Idempotency-Key", [])
            require(
                not keys or (len(keys) == 1 and re.fullmatch(r"[!-~]{1,128}", keys[0]))
            )
            key = digest(keys[0]) if keys else secrets.token_hex(32)
            spend = digest(request.headers["Authorization"].partition(" ")[2][3:])
            group = self.group(request[SESSION_CREDIT])
            limit = (
                lingsante.REQUEST_BYTES
                if any(m in group for m in (lingsante.MODEL, hosted.MUSE_MODEL))
                else coding.EXTENDED_BYTES
            )
            try:
                data = await funding.read(request.content, limit)
                if (
                    data.get("model") not in (lingsante.MODEL, hosted.MUSE_MODEL)
                    and request.content.total_bytes > coding.EXTENDED_BYTES
                ):
                    raise ValueError
            except (ValueError, TypeError, RecursionError):
                return error(
                    400,
                    f"Send a JSON object up to {limit} bytes with unique fields.",
                    "invalid_messages",
                )
            if "clear402_lookup" in data:
                binding = data["clear402_lookup"]
                require(
                    keys
                    and set(data) == {"clear402_lookup"}
                    and isinstance(binding, str)
                    and re.fullmatch(r"[0-9a-f]{64}", binding)
                )
                return self.completed_answer(spend, key, binding)
            model = data.get("model")
            if not isinstance(model, str) or model not in group:
                return error(
                    400,
                    "Choose a session model ID from /v1/models.",
                    "invalid_messages",
                )
            try:
                data, stream, usage = parse(data, group[model])
            except SessionRequestError as exc:
                return error(400, str(exc), "invalid_messages")
            except (ValueError, TypeError, RecursionError):
                return error(
                    400,
                    "Check supported request fields, message order and tool definitions. Include a matching result for each tool call.",
                    "invalid_messages",
                )
            result = await self.run(spend, data, key, request)
            if isinstance(result, web.Response):
                return result
            response = deliver(result, stream, usage)
            response.headers["X-Clear402-Delivery"] = "completion"
            return response
        except Failure as exc:
            if exc.code == "call_limit_exceeded":
                return error(
                    exc.status,
                    "Estimated input exceeds Claude’s per-call budget. Shorten the conversation or send a smaller document. No charge.",
                    exc.code,
                )
            return error(exc.status, exc.code.replace("_", " "), exc.code)
        except Exception:  # noqa: BLE001 - keep uncertain payments reserved
            return error(
                503,
                "Check session balance and recover pending payment.",
                "purchase_pending",
            )

    async def recover(self, request):
        try:
            require(
                not request.query_string
                and not request.can_read_body
                and "X-Cashu" not in request.headers
            )
            require(
                not request.headers.get("Authorization", "").startswith("Bearer sk-"),
                403,
                "recovery_required",
            )
            key = digest(funding.credential(request, "Authorization", "Bearer rk-"))
            with self.exclusive("recovery", key) as creation:
                with self.store.transaction() as db:
                    job = self.store.load(db, "creation", creation)
                if "purchase" in job:
                    await self.settle(job, None)
                return web.json_response(self.store.lookup("recovery", key, False))
        except Failure as exc:
            return error(exc.status, exc.code.replace("_", " "), exc.code)
        except Exception:  # noqa: BLE001 - never expose custody details
            return error(503, "Purchase pending.", "purchase_pending")
