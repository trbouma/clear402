"""Clear402 payment gateway for the Mainstay family."""

import asyncio
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import replace
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from . import (
    availability,
    briefings,
    cash,
    change,
    coding,
    completions,
    conversation,
    daily,
    decisions,
    discovery,
    hosted,
    metered,
    prepaid,
    sharing,
)
from .admin import admin_handler
from .lightning import MINT
from .rates import rates_handler
from .routes import MAX_SATS, load_sheet, select_route, validate_routes
from .routes import Policy as Policy
from .routes import load_routes as load_routes
from .settlement import SettlementQueue, fingerprint, matches, receiver_cipher
from .states import unspent

try:
    VERSION = version("clear402")
except PackageNotFoundError:
    VERSION = "0.1.0"


def receiver_key():
    path = os.getenv("CLEAR402_NSEC_FILE")
    if path and os.getenv("CLEAR402_NSEC"):
        raise ValueError("Configure only one receiving wallet key source")
    key = Path(path).read_text().strip() if path else os.environ["CLEAR402_NSEC"]
    if not key.startswith("nsec1"):
        raise ValueError("Expected a receiving wallet nsec")
    return key


def ollama_url(*, boumster=False):
    if boumster:
        base = os.getenv("CLEAR402_BOUMSTER_OLLAMA_URL", "").rstrip("/")
    else:
        base = os.getenv("CLEAR402_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    url = urlsplit(base)
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or (boumster and url.path)
        or url.port == 0
    ):
        raise ValueError("Expected an HTTP(S) Ollama base URL without credentials")
    return base


def bind_receiver(database, public_key):
    # A retry must never move an existing purchase to another receiving wallet.
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS receiver (id INTEGER PRIMARY KEY CHECK(id=1), pubkey TEXT NOT NULL)"
        )
        db.execute("INSERT OR IGNORE INTO receiver VALUES (1, ?)", (public_key,))
        if db.execute("SELECT pubkey FROM receiver WHERE id=1").fetchone() != (
            public_key,
        ):
            raise ValueError("Receipt database belongs to a different receiving wallet")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def sample_reply(message):
    return {
        "how does 402 work?": "HTTP 402 asks for payment. Clear402 checks the Mint Notes first, generates an answer and asks Acorn to settle payment.",
        "write a short haiku": "One small note of light\nA question crosses the hills\nAn answer comes home",
        "can i pay twice?": "Each new question requires payment. Retrying the same paid request with its original token and retry ID returns the saved answer.",
    }.get(
        message.lower(),
        "Your question reached Clear402. This is a sample reply. Once connected, the model will answer here.",
    )


async def generate(model, message, *, history=()):
    if hosted.provider_for(model) != "ollama":
        return await hosted.generate(model, message, history)
    async with (
        ClientSession(timeout=ClientTimeout(total=90)) as client,
        client.post(
            ollama_url() + "/api/chat",
            json={
                "model": model,
                "stream": False,
                "options": {"num_predict": 384},
                "messages": conversation.messages(message, history),
            },
            allow_redirects=False,
        ) as response,
    ):
        response.raise_for_status()
        body = await response.json()
        text = body["message"]["content"]
        if not body.get("done") or not isinstance(text, str) or not text.strip():
            raise ValueError("Incomplete model response")
        return text.strip()


async def load_names(routes):
    """Read display metadata once per configured mint, never from submitted tokens."""
    names = {}
    async with ClientSession(timeout=ClientTimeout(total=3)) as client:
        for mint in dict.fromkeys(p.mint for p in routes):
            try:
                async with client.get(
                    mint + "/v1/keysets", allow_redirects=False
                ) as response:
                    if response.status != 200:
                        continue
                    raw = bytearray()
                    async for chunk in response.content.iter_chunked(8192):
                        raw.extend(chunk)
                        if len(raw) > 262144:
                            break
                    if len(raw) > 262144:
                        continue
            except (ClientError, TimeoutError, ValueError):
                continue
            try:
                payload = json.loads(raw)
            except (ValueError, RecursionError):
                continue
            rows = payload.get("keysets") if isinstance(payload, dict) else None
            if not isinstance(rows, list):
                continue
            for policy in routes:
                if policy.mint != mint:
                    continue
                matches = [
                    r
                    for r in rows
                    if isinstance(r, dict)
                    and r.get("unit") == policy.unit
                    and r.get("id") == policy.keyset
                ]
                if len(matches) != 1:
                    continue
                for field in ("friendly_name", "friendly_alias", "friendly_unit_alias"):
                    value = matches[0].get(field)
                    if (
                        isinstance(value, str)
                        and value.isprintable()
                        and 0 < len(value.strip()) <= 120
                    ):
                        names[policy] = value.strip()
                        break
    return names


def create_app(
    policy,
    wallet,
    database,
    *,
    routes=None,
    infer=generate,
    names=None,
    preview=False,
    paid_stub=False,
    cipher=None,
    early=False,
    qr=False,
    lightning=False,
    funding_socket="",
    funding_routes="",
    session_mints="",
    funding_tokens=False,
    sessions=False,
    session_inference=False,
    image_price="",
    image_output_per_million="",
    svg_cap="",
    svg_rate="",
    session_page=False,
    cashu_sats="",
    change_limits="",
    metered_sheet=(),
    metered_rates="",
    metered_coding_overhead="",
    metered_coding_rates="",
    inference_refresh_max="",
    change_secret=None,
    coding_source="",
    coding_max_tokens=coding.DEFAULT_MAX_TOKENS,
    decision_source="",
    decision_model="",
    daily_mix=False,
    briefing_gdelt=False,
    briefing_source="",
    briefing_feeds="",
    briefing_price="",
    history_turns=conversation.DEFAULT_TURNS,
):
    if not 0 <= history_turns <= conversation.MAX_TURNS:
        raise ValueError("CLEAR402_HISTORY_TURNS must be between 0 and 8")
    if preview or paid_stub:
        history_turns = 0
    lightning_mint = MINT if lightning else ""
    if preview and paid_stub:
        raise ValueError("Choose only one test mode")
    default = policy
    routes = dict(routes) if routes is not None else {default: "gemma3:1b"}
    if default not in routes:
        raise ValueError("Missing default route")
    validate_routes(routes)
    retired = frozenset()
    if os.getenv("CLEAR402_RETIRE_DEEPSEEK") == "1":
        retired = frozenset((decisions.NUMES_MODEL, metered.MODEL))
    active = {p: model for p, model in routes.items() if model not in retired}
    if default not in active:
        raise ValueError("Select an active default before retiring DeepSeek")

    def select(request):
        return select_route(routes, default, request.query)

    # Allow escaped Unicode in bounded conversation JSON. Token limits stay separate.
    app = web.Application(client_max_size=96 * 1024, middlewares=[sharing.token_format])
    lock = asyncio.Lock()
    with closing(sqlite3.connect(database)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS purchases (
            operation TEXT PRIMARY KEY, payment TEXT UNIQUE NOT NULL,
            event TEXT UNIQUE, result TEXT)""")

        # Keep the cancellation barrier active even if change is later disabled.
        db.execute("""CREATE TABLE IF NOT EXISTS cancelled_changes (
            retry TEXT PRIMARY KEY, binding TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS dispatches (
            operation TEXT PRIMARY KEY, model TEXT NOT NULL)""")

        db.execute("""CREATE TABLE IF NOT EXISTS pending_answers (
            operation TEXT PRIMARY KEY, answer TEXT NOT NULL)""")

    wallet_lock = asyncio.Lock()
    queue = None
    if cipher is not None:
        queue = SettlementQueue(database, wallet, cipher, wallet_lock)
        app.cleanup_ctx.append(queue.lifecycle)
    if early and queue is None:
        raise ValueError("Early replies require encrypted settlement storage")

    changes = {}
    cash_routes = {}
    if change_limits or cashu_sats:
        if (
            preview
            or paid_stub
            or not queue
            or not wallet
            or not change_secret
            or str(database) == ":memory:"
        ):
            raise ValueError("Change requires a durable production receiver")
        if cashu_sats:
            cash_routes, cap = cash.offers(routes, cashu_sats)
            cash_journal = change.open_journal(database, change_secret, sats=True)
            changes.update(
                {
                    p: change.Offer.build(p, model, cap, cash_journal)
                    for p, model in cash_routes.items()
                }
            )
        if change_limits:
            limits = change.limits_for(routes, change_limits)
            journal = change.open_journal(database, change_secret)
            changes.update(
                {
                    p: change.Offer.build(p, routes[p], limit, journal)
                    for p, limit in limits.items()
                }
            )

    api_routes = routes | cash_routes
    meters = metered.configure(
        metered_sheet, api_routes, changes, database, change_secret, names or {},
        ollama_url, metered_rates, metered_coding_overhead, metered_coding_rates,
    )
    for route, meter in meters.items():
        if meter.model in retired:
            meters[route] = replace(meter, paused=True)
    if os.getenv("CLEAR402_BOUMSTER_MONITOR", "1") != "0":
        monitor = None
        for route, meter in meters.items():
            if meter.boumster and not meter.paused:
                if monitor is None:
                    monitor = availability.Boumster(meter.ollama_base)
                    app.cleanup_ctx.append(monitor.lifecycle)
                meters[route] = replace(meter, monitor=monitor)
    if coding_source and (preview or paid_stub):
        raise ValueError("Coding requires a real inference backend")
    coding_pilot = (
        coding.Pilot(coding_source, routes, coding_max_tokens) if coding_source else None
    )
    pilot = previous_decision = None
    if decision_source:
        if decision_model in retired:
            raise ValueError("Change the decision model before retiring DeepSeek")
        if preview or paid_stub:
            raise ValueError("Decision inference requires a real inference backend")
        pilot = decisions.Pilot(
            decision_source,
            routes,
            default,
            api_routes,
            changes,
            ollama_url(),
            decision_model,
        )
        pilot.friendly_name = (names or {}).get(pilot.policy)
        if decisions.NUMES_MODEL in retired and decision_model == decisions.MISTRAL_MODEL:
            # Same source and original quote binding for saved Decisions purchases.
            previous_decision = decisions.Pilot(
                decision_source, routes, default, api_routes, changes, ollama_url(),
                decisions.NUMES_MODEL,
            )
    briefing = None
    if briefing_source:
        if preview or paid_stub or wallet is None:
            raise ValueError("Briefings require a live receiving wallet and inference backend")
        briefing = briefings.Pilot(
            briefing_source, briefing_feeds, briefing_price, routes, api_routes,
            names or {}, changes, qr,
        )
    if briefing_gdelt:
        if not briefing:
            raise ValueError("GDELT requires the World Brief source")
        briefing.wire = briefings.GdeltPilot(
            briefing_source, briefing_feeds, "1", routes, api_routes, names or {}, changes, qr,
        )
    collection = daily.Daily(briefing, api_routes) if daily_mix else None
    for service in (pilot, previous_decision, briefing, getattr(briefing, "wire", None), collection):
        if service and service.route in meters:
            raise ValueError("Metered route conflicts with packaged service")
    change_assets = {(p.mint, p.unit, p.keyset) for p in changes}

    def delivered(db, operation, result):
        if queue:
            job = db.execute(
                "SELECT ticket,state FROM settlement_jobs WHERE operation=?",
                (operation,),
            ).fetchone()
            if job:
                return web.json_response(
                    {"detail": result, "ticket": job[0], "settlement": job[1]}
                )
        return reply(200, result)

    async def payment_status(request):
        state = (
            queue.status(request.headers.get("X-Clear402-Ticket", ""))
            if queue
            else None
        )
        if not state:
            return reply(404, "Unknown payment")
        return web.json_response({"settlement": state})

    async def check_notes(policy, proofs):
        try:
            if not await unspent(policy.mint, proofs):
                return reply(409, "Mint Note spent or pending. Check your wallet.")
        except Exception:  # noqa: BLE001 - keep upstream errors private
            return reply(
                503,
                "Mint state unavailable. Payment not attempted. Retry the same request.",
            )
        return None

    def cancelled_reply():
        return reply(409, "Purchase cancelled.",
                     **{"X-Clear402-Failure": "purchase_cancelled"})

    def cancelled(db, retry):
        return db.execute(
            "SELECT binding FROM cancelled_changes WHERE retry=?", (retry,)
        ).fetchone()

    async def cancel_payment(request):
        # The original private key identifies a single Clear purchase. An
        # exact tender has no change quote, so bind the route and price instead.
        meter = meters.get(request.query.get("route"))
        if meter and list(request.query.items()) != [("route", meter.route)]:
            return reply(400, "Expected a single metered route.")
        policy = meter.policy if meter else select(request)
        offer = changes.get(policy)
        quotes = request.headers.getall(metered.QUOTE, [])
        if meter:
            if (len(quotes) != 1 or not re.fullmatch(r"[0-9]{10}\.[a-f0-9]{64}", quotes[0])
                    or "X-Clear402-Change" in request.headers):
                return reply(400, "Expected saved metered quote.")
        elif quotes:
            return reply(400, "Unexpected metered quote.")
        keys = request.headers.getall("Idempotency-Key", [])
        tokens = request.headers.getall("X-Cashu", [])
        if (
            not offer or offer.cash or not request.query
            or set(request.query) - {"route", "mint", "unit"}
            or len(keys) != 1 or not re.fullmatch("[a-f0-9]{64}", keys[0])
            or len(tokens) != 1 or "," in tokens[0] or "Authorization" in request.headers
            or request.headers.getall("X-Clear402-Change", []) not in ([], [offer.quote])
        ):
            return reply(400, "Expected a single Clear payment and its saved terms.")
        exact = "X-Clear402-Change" not in request.headers
        try:
            if meter:
                proofs = meter.tender(tokens[0])
            else:
                proofs = policy.validate(tokens[0]) if exact else offer.validate(policy, tokens[0])
        except (ValueError, TypeError, IndexError, AttributeError):
            return reply(400, "Invalid tender.")
        retry = digest(keys[0])
        payment = digest(tokens[0])
        if meter:
            binding = change.digest("cancel-metered-v1", retry, payment, quotes[0])
        elif exact:
            binding = change.digest(
                "cancel-exact-v1", retry, payment, policy.route_id or policy.unit,
                policy.mint, policy.unit, policy.keyset, policy.price,
            )
        else:
            binding = change.digest("cancel-v1", retry, payment, offer.quote)
        async with lock:
            with closing(sqlite3.connect(database)) as db:
                # Never infer non-payment from an upstream error. Both the
                # original retry key and all proofs must be free of claims.
                def claimed():
                    return (
                        db.execute("SELECT 1 FROM split_keys WHERE retry=?", (retry,)).fetchone()
                        or db.execute("SELECT 1 FROM purchases WHERE payment=?", (payment,)).fetchone()
                        or any(db.execute(
                            "SELECT 1 FROM submitted_proofs WHERE fingerprint=?",
                            (fingerprint(policy.mint, p.secret),),
                        ).fetchone() for p in proofs)
                        or cancelled(db, retry) not in (None, (binding,))
                    )

                if claimed():
                    return reply(409, "Cannot cancel. Recover the saved purchase.")
                failure = await check_notes(policy, proofs)
                if failure is not None:
                    return failure
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if claimed():
                        return reply(409, "Cannot cancel. Recover the saved purchase.")
                    if not cancelled(db, retry):
                        db.execute("INSERT INTO cancelled_changes VALUES (?,?)", (retry, binding))
        return web.json_response(
            {"status": "cancelled", "binding": binding, "charged": 0},
            headers={"Cache-Control": "no-store"},
        )

    if change_limits:
        app.router.add_post("/v1/payments/cancel", cancel_payment)

    async def settle(
        operation,
        token,
        message,
        policy,
        proofs,
        history,
        pack=None,
        *,
        split=None,
        retry=None,
        decision=None,
        retired_purchase=False,
    ):
        deferred = not decision and early and message is not None and split is None
        payment = digest(token)
        with closing(sqlite3.connect(database)) as db:
            row = db.execute(
                "SELECT operation,payment,event,result FROM purchases WHERE operation=? OR payment=?",
                (operation, payment),
            ).fetchone()
            if row and row[:2] != (operation, payment):
                return reply(409, "Operation or payment already bound")
            event, result = row[2:] if row else (None, None)
            # Exact calls carry the same private retry key as overpayments.
            # A completed receipt must still be recoverable.
            cancellable = policy.unit != "sat" and retry is not None
            if cancellable and not row and cancelled(db, retry):
                return cancelled_reply()
            if split:
                bound = db.execute(
                    "SELECT operation FROM split_keys WHERE retry=?", (retry,)
                ).fetchone()
                if bound != ((operation,) if row else None):
                    return reply(409, "Change request already bound")
            if result:
                if split:
                    async with wallet_lock:
                        return await split.confirm(
                            db,
                            wallet,
                            operation,
                            token,
                            policy,
                            proofs,
                            result,
                            completed=True,
                        )
                return delivered(db, operation, result)
            # Older versions dispatched only after payment. Never replay an
            # unresolved legacy dispatch, even when the proof is now spent.
            if db.execute(
                "SELECT 1 FROM dispatches WHERE operation=?", (operation,)
            ).fetchone():
                return reply(
                    503,
                    "Earlier payment accepted. Keep your retry ID for reconciliation.",
                )
            saved = db.execute(
                "SELECT answer FROM pending_answers WHERE operation=?", (operation,)
            ).fetchone()
            if saved:
                answer = saved[0]
            elif event and message:
                # A pre-upgrade receipt could already have been charged.
                return reply(
                    503, "Legacy receipt requires reconciliation. Keep your retry ID."
                )
            else:
                # Completed receipts and saved answers above must remain recoverable.
                if retired_purchase:
                    return reply(410, "Model retired. No new payment accepted.")
                if queue and any(
                    db.execute(
                        "SELECT 1 FROM submitted_proofs WHERE fingerprint=?",
                        (fingerprint(policy.mint, p.secret),),
                    ).fetchone()
                    for p in proofs
                ):
                    return reply(409, "Mint Note already submitted")
                if (
                    deferred
                    and db.execute(
                        "SELECT count(*) FROM settlement_jobs WHERE state='pending'"
                    ).fetchone()[0]
                    >= 32
                ):
                    return reply(503, "Settlement backlog. Payment not attempted.")
                failure = await check_notes(policy, proofs)
                if failure is not None:
                    return failure
                if split and not await change.eligible(policy):
                    return reply(
                        503, "Change unavailable at this mint. Payment not attempted."
                    )
                answer = "Access granted"
                if message:
                    try:
                        if decision:
                            answer = await decision.infer(message)
                        elif paid_stub:
                            answer = sample_reply(message)
                        else:
                            answer = await conversation.respond(
                                infer, api_routes[policy], message, history
                            )
                        if not isinstance(answer, str) or not answer.strip():
                            raise ValueError("Empty model response")
                    except coding.CodingTimeout:
                        return reply(
                            504,
                            "Coding inference timed out. Payment was not attempted for this call.",
                            **{"X-Clear402-Failure": "coding_timeout"},
                        )
                    except coding.OutputLimit:
                        return reply(
                            502,
                            "The model reached its output limit. Payment was not attempted for this call.",
                            **{"X-Clear402-Failure": "coding_output_limit"},
                        )
                    except coding.InvalidResponse:
                        return reply(
                            502,
                            "The coding response was incomplete or invalid. Payment was not attempted for this call.",
                            **{"X-Clear402-Failure": "coding_invalid_response"},
                        )
                    except hosted.ProviderUnavailable as exc:
                        return reply(
                            502,
                            exc.message + " Payment was not attempted for this call.",
                            **{
                                "X-Clear402-Failure": "provider_unavailable",
                                hosted.PROVIDER_REASON: exc.reason,
                            },
                        )
                    except briefings.Unavailable:
                        return reply(410, "Briefing expired. No payment attempted. Review current reports.")
                    except Exception:  # noqa: BLE001 - keep upstream errors private
                        return reply(
                            502,
                            "The AI model is asleep. Clear402 didn’t consume your token. "
                            "You can copy it back into your wallet.",
                        )
                # The service lock serializes requests. Bind only after a
                # successful result so model failures leave the token usable.
                with db:
                    if cancellable and not row:
                        db.execute("BEGIN IMMEDIATE")
                        if cancelled(db, retry):
                            return cancelled_reply()
                    if not row:
                        db.execute(
                            "INSERT INTO purchases VALUES (?, ?, NULL, NULL)",
                            (operation, payment),
                        )
                    if split:
                        db.execute(
                            "INSERT INTO split_keys VALUES (?,?,?,?,?,?)",
                            (
                                retry,
                                operation,
                                policy.mint,
                                policy.unit,
                                policy.keyset,
                                policy.price,
                            ),
                        )
                    # Protect the same inputs across exact, prepaid and split
                    # requests. Deferred settlement reserves them in enqueue().
                    if (
                        not deferred
                        and (policy.mint, policy.unit, policy.keyset) in change_assets
                    ):
                        change.reserve_proofs(db, operation, policy, proofs)
                    if deferred:
                        queue.enqueue(db, operation, token, policy, proofs)
                        db.execute(
                            "UPDATE purchases SET result=? WHERE operation=?",
                            (answer, operation),
                        )
                        db.execute(
                            "INSERT INTO dispatches VALUES (?, ?)",
                            (operation, routes[policy]),
                        )
                    else:
                        db.execute(
                            "INSERT INTO pending_answers VALUES (?, ?)",
                            (operation, answer),
                        )
                if deferred:
                    return delivered(db, operation, answer)

            async with wallet_lock:
                if split:
                    return await split.confirm(
                        db, wallet, operation, token, policy, proofs, answer
                    )
                return await accept(
                    db,
                    operation,
                    token,
                    message,
                    policy,
                    proofs,
                    event,
                    answer,
                    saved,
                    pack,
                    decision.model if decision else None,
                )

    async def accept(
        db,
        operation,
        token,
        message,
        policy,
        proofs,
        event,
        answer,
        saved,
        pack,
        dispatch_model,
    ):
        resuming = bool(event)
        if not event:
            if message or saved:
                failure = await check_notes(policy, proofs)
                if failure is not None:
                    return failure
            staged = await wallet.stage_pasted_clear_token(token)
            event = staged["event_id"]
            if staged.get("status") != "pending" or not event:
                return reply(409, "Receipt unavailable")
            with db:
                db.execute(
                    "UPDATE purchases SET event=? WHERE operation=?",
                    (event, operation),
                )
        # Resume a journalled swap directly. Its own success may be the
        # reason the mint now reports SPENT.
        receipt = await wallet.accept_pending_clear_receipt(event)
        if not resuming and receipt.get("already_accepted"):
            with db:
                db.execute(
                    "UPDATE purchases SET event=NULL WHERE operation=?",
                    (operation,),
                )
            return reply(409, "Receipt already accepted")
        if not matches(receipt, event, policy):
            return reply(503, "Pending reconciliation")
        with db:
            db.execute(
                "UPDATE purchases SET result=? WHERE operation=?",
                (answer, operation),
            )
            if pack:
                prepaid.grant(db, "token:" + operation, pack)
            db.execute("DELETE FROM pending_answers WHERE operation=?", (operation,))
            if message:
                db.execute(
                    "INSERT INTO dispatches VALUES (?, ?)",
                    (operation, dispatch_model or routes[policy]),
                )
        return reply(200, answer)

    def reply(status, detail, **headers):
        return web.json_response(
            {"detail": detail},
            status=status,
            headers={"Cache-Control": "no-store", **headers},
        )

    async def paid(request):
        policy = select(request)
        if policy is None:
            return reply(400, "Unsupported CMU")
        message = None
        history = []
        if request.method == "POST":
            # Reject stale selections before a payment or change of provider.
            expected = request.headers.get("X-Clear402-Model")
            browser = "Origin" in request.headers or "Sec-Fetch-Mode" in request.headers
            is_hosted = hosted.provider_for(routes[policy]) != "ollama"
            if (
                not (preview or paid_stub)
                and (expected is not None or (browser and is_hosted))
                and expected != routes[policy]
            ):
                return reply(
                    409, "Model changed. Reload and review the provider before paying."
                )
            try:
                data = await request.json()
                if not isinstance(data, dict) or set(data) - {"message", "history"}:
                    raise ValueError
                message = data["message"]
                if not isinstance(message, str) or not 1 <= len(message.strip()) <= 500:
                    raise ValueError
                message = message.strip()
                message.encode("utf-8")
            except (KeyError, TypeError, ValueError):
                return reply(400, "Enter a message of up to 500 characters")
            try:
                history = conversation.validate_history(
                    data.get("history", []), history_turns
                )
            except ValueError:
                return reply(
                    400, "Invalid conversation history. Check the limits in /api/terms."
                )
        tokens = request.headers.getall("X-Cashu", [])
        if preview:
            if tokens:
                return reply(400, "Preview only. Do not send Mint Notes.")
            if not message:
                return reply(503, "Payments disabled during preview")
            if "X-Clear402-Preview" not in request.headers:
                return reply(402, "Preview only. Simulate payment to continue.")
            return reply(200, sample_reply(message))
        return await charge(
            request,
            policy,
            message,
            history,
            tokens,
            request.headers.getall("Idempotency-Key", []),
        )

    async def charge(
        request, policy, message, history, tokens, keys, *, split=None, decision=None
    ):
        retired_purchase = (decision.model if decision else api_routes[policy]) in retired
        if retired_purchase and not tokens:
            return reply(410, "Model retired.")
        if not tokens:
            return reply(
                402,
                f"{policy.price} {'sat' if policy.unit == 'sat' else 'CMU'} required"
                + (" for a scripted reply" if paid_stub else ""),
                **{"X-Cashu": policy.challenge()},
            )
        if (
            len(tokens) != 1
            or len(keys) != 1
            or not re.fullmatch(r"[a-zA-Z0-9_-]{16,128}", keys[0])
        ):
            return reply(400, "Supply one token and one Idempotency-Key")
        if split and not re.fullmatch("[0-9a-f]{64}", keys[0]):
            return reply(
                400,
                "Change requires a private 64-character lowercase hex Idempotency-Key",
            )
        token = tokens[0]
        batch = None
        try:
            if split and "," in token:
                token, batch = change.combine(policy, token)
            # Apply the existing tender, proof, fee and size limits to the
            # complete payment before any mint check or model invocation.
            proofs = split.validate(policy, token) if split else policy.validate(token)
        except (ValueError, TypeError, IndexError, AttributeError):
            return reply(
                400,
                "Use tokens from the same mint, unit and keyset with no conflicting or partially overlapping proofs. Unique funds must fit the offer and leave positive change."
                if split and "," in tokens[0]
                else "Expected a sat token within the tender and fee limits with positive change"
                if policy.unit == "sat"
                else "Expected a matching overpayment within the tender limit"
                if split
                else "Expected a cashuB or cashub1 token matching the mint, CMU, keyset and exact price",
            )
        operation = digest(
            json.dumps(
                [
                    request.method,
                    request.path,
                    policy.mint,
                    policy.unit,
                    policy.keyset,
                    keys[0],
                ]
                + (
                    [policy.price] if policy.price != 1 else []
                )  # Keep legacy retry hashes.
                + ([{"route": policy.route_id}] if policy.route_id else [])
                + (["paid-stub"] if paid_stub else [])
                + ([message] if message else [])
                + (
                    [decision.model]
                    if decision
                    else [api_routes[policy]]
                    if message and api_routes[policy]
                    else []
                )
                + ([history] if history else [])
                + ([{"change": split.quote}] if split else [])
                + ([{"batch": batch}] if batch else [])
                + ([decision.route, decision.capability] if decision else [])
            )
        )
        async with lock:
            try:
                return await settle(
                    operation,
                    token,
                    message,
                    policy,
                    proofs,
                    history,
                    split=split,
                    retry=digest(keys[0]) if split or re.fullmatch("[a-f0-9]{64}", keys[0]) else None,
                    decision=decision,
                    retired_purchase=retired_purchase,
                )
            except sqlite3.IntegrityError:
                return reply(409, "Receipt already bound")
            except Exception:  # noqa: BLE001 - never disclose wallet errors
                return reply(503, "Pending reconciliation")

    async def free(request):
        return reply(200, "Free resource")

    async def home(request):
        page = Path(__file__).with_name("chat.html").read_text()
        if session_page:
            page = page.replace("<!-- decisions-link -->", '<!-- decisions-link --><a href="/sessions">Sessions</a>')
        if briefing:
            page = page.replace("<!-- decisions-link -->", '<!-- decisions-link --><a href="briefings">Briefings</a>')
        if pilot:
            page = page.replace(
                "<!-- decisions-link -->", '<a href="decisions">Decisions</a>'
            )
        return web.Response(
            text=page,
            content_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            },
        )

    def describe(policy):
        return {
            **({"coding": coding_pilot.describe()} if coding_pilot and policy == coding_pilot.policy else {}),
            **({"route_id": policy.route_id} if policy.route_id else {}),
            **(
                {"lightning_sats": policy.lightning_sats}
                if lightning_mint and policy.lightning_sats is not None
                else {}
            ),
            "mint": policy.mint,
            "unit": policy.unit,
            "keyset": policy.keyset,
            "model": "Preview"
            if preview
            else "Scripted reply"
            if paid_stub
            else api_routes[policy],
            **(
                {"provider": hosted.provider_for(api_routes[policy])}
                if not (preview or paid_stub)
                and hosted.provider_for(api_routes[policy]) != "ollama"
                else {}
            ),
            "paid_stub": paid_stub,
            "friendly_name": "Cashu sats"
            if policy in cash_routes
            else (names or {}).get(policy),
            **({"change": changes[policy].describe()} if policy in changes else {}),
            "price": policy.price,
        }

    async def terms(request):
        if collection and request.query.get("route") == collection.route:
            if list(request.query.items()) != [("route", collection.route)]:
                return reply(400, "Select only daily-mix")
            return web.json_response(collection.terms())
        if briefing:
            for service in briefing.variants():
                if request.query.get("route") == service.route:
                    return service.terms(request)
        if pilot and request.query.get("route") == pilot.route:
            return pilot.terms(request)
        # Never expose sat bearer offers as browser, prepaid or QR routes.
        policy = select_route(api_routes, default, request.query)
        if api_routes.get(policy) in retired:
            if can_prepay and "X-Clear402-Pass" in request.headers:
                owner = prepaid.account(request, policy, routes[policy])
                with closing(sqlite3.connect(database)) as db:
                    if db.execute("SELECT 1 FROM prepaid_grants WHERE account=?", (owner,)).fetchone():
                        # Restore the original tab, including a lost final response.
                        return web.json_response({
                            **describe(policy), "retired": True, "routes": [describe(policy)],
                            "history_turns": history_turns, "history_chars": conversation.MAX_CHARS,
                            "challenge": None, "preview": False, "early_reply": False,
                        })
            return reply(410, "Model retired.")
        if policy in cash_routes:
            return web.json_response(
                {
                    **describe(policy),
                    "history_turns": history_turns,
                    "history_chars": conversation.MAX_CHARS,
                    "preview": False,
                    "early_reply": False,
                    "challenge": policy.challenge(),
                },
                headers={"Cache-Control": "no-store"},
            )
        if policy is None:
            return reply(400, "Unsupported CMU")
        max_requests = prepaid.MAX_REQUESTS
        if lightning_mint and policy.lightning_sats is not None:
            max_requests = min(max_requests, MAX_SATS // policy.lightning_sats)
        return web.json_response(
            {
                **describe(policy),
                **({"prepay_max": max_requests} if can_prepay else {}),
                "history_turns": history_turns,
                "history_chars": conversation.MAX_CHARS,
                "routes": [describe(p) for p in active],
                "preview": preview,
                "early_reply": early,
                **({"qr": True} if qr else {}),
                "challenge": None if preview else policy.challenge(),
            },
            headers={"Cache-Control": "no-store"},
        )

    async def health(request):
        return web.json_response(
            {
                "status": "ok",
                "service": "clear402",
                "version": VERSION,
                "paid_stub": paid_stub,
                "preview": preview,
                "early_reply": early,
            }
        )

    session_store = None
    funding_info = {}
    if funding_socket or funding_routes or session_mints:
        from .funding import Gateway

        if preview or paid_stub:
            raise ValueError("Funding requires a live gateway")
        gateway = Gateway(
            funding_socket, database, cipher, routes,
            session_mints=session_mints, setting=funding_routes, tokens=funding_tokens, inference_refresh_max=inference_refresh_max,
        )
        funding_info = gateway.register(app, sessions=sessions)
        if sessions:
            from .sessions import Sessions
            session_store = Sessions(gateway)
            session_store.register(app)
    elif sessions:
        raise ValueError("Sessions require the Funding Gateway")

    image_terms = svg_terms = None
    if (image_price or image_output_per_million or svg_cap or svg_rate) and not session_inference:
        raise ValueError("Session images require session inference")
    if session_inference:
        from .session_inference import SessionInference

        if not session_store:
            raise ValueError("Session inference requires sessions")
        session_store.inference = SessionInference(
            session_store, meters, lock, wallet_lock, wallet, check_notes, accept
        )
        app.router.add_post("/v1/session/recover", session_store.inference.recover)
        from . import session_images

        image_terms = session_images.install(
            app, session_store.inference, database, changes, image_price, image_output_per_million, svg_cap, svg_rate
        )
        if session_store.inference.images:
            svg_terms = session_store.inference.images.svg

    if session_page:
        from .session_page import SessionPage

        if not session_inference:
            raise ValueError("Session page requires session inference")
        SessionPage(session_store).register(app)

    async def logo(request):
        return web.FileResponse(Path(__file__).with_name("logo.svg"))

    async def headers(request, response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers.setdefault("Cache-Control", "no-store")

    app.on_response_prepare.append(headers)
    can_prepay = (
        not (preview or paid_stub)
        and wallet is not None
        and cipher is not None
        and database != ":memory:"
    )
    if can_prepay:
        passes = prepaid.Prepaid(
            database, cipher, routes, infer, select, settle, lock, history_turns, retired=retired
        )
        app.router.add_get("/api/prepay", passes.status, allow_head=False)
        app.router.add_post("/api/prepay", passes.buy)
        app.router.add_post("/api/prepay/chat", passes.chat)
    checkout = None
    if qr or lightning_mint:
        from .qr import Checkout

        if preview or cipher is None or wallet is None or database == ":memory:":
            raise ValueError("QR checkout requires a durable receiving wallet")

        async def qr_infer(model, message, *, history=()):
            return (
                sample_reply(message)
                if paid_stub
                else await conversation.respond(infer, model, message, history)
            )

        checkout = Checkout(
            database,
            wallet,
            wallet_lock,
            cipher,
            routes | {b.policy: b.model for b in briefing.variants()} if briefing and qr else routes,
            qr_infer,
            paid_stub,
            lightning_mint,
            history_turns,
            retired=retired,
        )

        async def qr_create(request):
            policy = select(request)
            if policy is None or request.headers.getall("X-Cashu", []):
                raise web.HTTPBadRequest()
            return await checkout.create(
                request, policy, lightning=request.match_info.route.name == "lightning"
            )

        app.cleanup_ctx.append(checkout.lifecycle)
        if qr:
            app.router.add_post("/api/qr", qr_create)
        if lightning:
            app.router.add_post("/api/qr/lightning", qr_create, name="lightning")
        app.router.add_get("/api/qr", checkout.status, allow_head=False)
        app.router.add_post("/api/qr/retry", checkout.status)

    app.router.add_get("/api/settlement", payment_status)
    mode_label = "Preview" if preview else "Scripted replies" if paid_stub else "Ollama"
    if not (preview or paid_stub):
        mode_label = " + ".join(
            sorted({hosted.NAMES[hosted.provider_for(m)] for m in routes.values()})
        )
    app.router.add_get(
        "/admin",
        admin_handler(
            routes, describe, wallet, wallet_lock, mode_label, early, database=database
        ),
    )
    app.router.add_get("/rates", rates_handler(active, describe, preview, paid_stub, briefing, meters.values()))
    app.router.add_get("/health", health)
    app.router.add_get("/logo.svg", logo)
    app.router.add_get("/", home)
    app.router.add_get("/api/terms", terms)
    app.router.add_post("/api/chat", paid)
    if not (preview or paid_stub):
        async def metered_chat(meter, request, data):
            return await meter.complete(
                request, data, history_turns, lock, wallet_lock, wallet, check_notes, accept
            )

        completions.register(
            app, api_routes, describe, charge, history_turns, changes, pilot, briefing, coding_pilot,
            meters=meters, meter=metered_chat, retired=retired, sessions=session_store,
        )
        if pilot:
            pilot.register(app, charge, previous_decision)
        if briefing:
            briefing.register(app, charge, checkout)
        if collection:
            collection.register(app, charge)
    app.router.add_get("/api/free", free)
    app.router.add_get("/api/paid", paid, allow_head=False)
    discovery.register(
        app, version=VERSION, preview=preview, stub=paid_stub,
        routes=[describe(p) for p in active], cash=[describe(p) for p in cash_routes],
        meters=meters.values(), decisions=pilot, briefing=briefing, collection=collection,
        funding=funding_info,
        session_catalogue=gateway if session_mints else None, image_terms=image_terms, svg_terms=svg_terms,
    )
    return app


async def startup():
    routes, metered_sheet = load_sheet()
    policy = next(iter(routes))
    if os.getenv("CLEAR402_PREVIEW") == "1":
        return create_app(
            policy,
            None,
            ":memory:",
            routes=routes,
            names=await load_names(routes),
            preview=True,
        )

    from acorn.acorn import Acorn

    mode = os.getenv("CLEAR402_MODE", "ollama")
    if mode not in ("ollama", "paid-stub"):
        raise ValueError("Unknown CLEAR402_MODE")
    if mode == "ollama":
        for provider in {hosted.provider_for(m) for m in routes.values()}:
            if provider == "ollama":
                ollama_url()
            else:
                hosted.settings(provider)
    relay = os.environ["CLEAR402_RELAY"]
    secret = receiver_key()
    lightning = os.getenv("CLEAR402_LIGHTNING") == "1"
    mints = list(dict.fromkeys(p.mint for p in routes))
    cashu_sats = os.getenv("CLEAR402_CASHU_SATS", "")
    if (lightning or cashu_sats) and MINT not in mints:
        mints.append(MINT)
    wallet = Acorn(
        nsec=secret,
        relays=[relay],
        home_relay=relay,
        mints=mints,
    )
    await wallet.load_data()
    database = os.getenv("CLEAR402_DB", "receipts.sqlite3")
    bind_receiver(database, wallet.pubkey_hex)
    return create_app(
        policy,
        wallet,
        database,
        paid_stub=mode == "paid-stub",
        cipher=receiver_cipher(secret),
        session_mints=os.getenv("CLEAR402_SESSION_MINTS", ""),
        funding_routes=os.getenv("CLEAR402_FUNDING_ROUTES", ""),
        funding_socket=os.getenv("CLEAR402_FUNDING_SOCKET", ""),
        funding_tokens=os.getenv("CLEAR402_FUNDING_TOKENS") == "1",
        sessions=os.getenv("CLEAR402_SESSIONS") == "1",
        session_inference=os.getenv("CLEAR402_SESSION_INFERENCE") == "1",
        svg_cap=os.getenv("CLEAR402_SESSION_RECRAFT_MAX_CHARGE", "").strip(),
        svg_rate=os.getenv("CLEAR402_SESSION_RECRAFT_OUTPUT_PER_MILLION", "").strip(),
        image_price=os.getenv("CLEAR402_SESSION_IMAGE_PRICE", "").strip(),
        image_output_per_million=os.getenv("CLEAR402_SESSION_IMAGE_OUTPUT_PER_MILLION", "").strip(),
        session_page=os.getenv("CLEAR402_SESSION_PAGE") == "1",
        cashu_sats=cashu_sats,
        change_limits=os.getenv("CLEAR402_CHANGE_LIMITS", ""),
        metered_coding_rates=os.getenv("CLEAR402_METERED_CODING_RATES", ""),
        inference_refresh_max=os.getenv("CLEAR402_INFERENCE_REFRESH_MAX", ""),
        metered_sheet=metered_sheet,
        metered_rates=os.getenv("CLEAR402_METERED_RATES", ""),
        metered_coding_overhead=os.getenv("CLEAR402_METERED_CODING_OVERHEAD", ""),
        change_secret=secret,
        daily_mix=os.getenv("CLEAR402_DAILY_MIX") == "1",
        briefing_gdelt=os.getenv("CLEAR402_BRIEFING_GDELT") == "1",
        briefing_source=os.getenv("CLEAR402_BRIEFING_SOURCE", "").strip(),
        briefing_feeds=os.getenv("CLEAR402_BRIEFING_FEEDS", "").strip(),
        briefing_price=os.getenv("CLEAR402_BRIEFING_PRICE", "").strip(),
        decision_model=os.getenv("CLEAR402_DECISION_MODEL", "").strip(),
        coding_source=os.getenv("CLEAR402_CODING_SOURCE", "").strip(),
        coding_max_tokens=os.getenv("CLEAR402_CODING_MAX_TOKENS", str(coding.DEFAULT_MAX_TOKENS)),
        decision_source=os.getenv("CLEAR402_DECISION_SOURCE", "").strip(),
        early=os.getenv("CLEAR402_EARLY_REPLY") == "1",
        qr=os.getenv("CLEAR402_QR") == "1",
        lightning=lightning,
        history_turns=int(
            os.getenv("CLEAR402_HISTORY_TURNS", str(conversation.DEFAULT_TURNS))
        ),
        routes=routes,
        names=await load_names(routes),
    )


def main():
    os.umask(0o077)
    web.run_app(
        startup(),
        host=os.getenv("CLEAR402_HOST", "127.0.0.1"),
        port=3341,
        access_log=None,
    )
