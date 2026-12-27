"""Opt-in, single-token DeepSeek chat. Never infer a second time to settle a saved answer."""

import hashlib
import hmac
import json
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass, replace

from aiohttp import ClientConnectionError, web

from . import change, coding, completions, conversation, hosted
from .settlement import fingerprint

SOURCE = "inference-numes-deepseek-1017"
ROUTE = "metered-numes-deepseek-1017"
CODING_ROUTE = ROUTE + "-coding"
MODEL = "numes-btc://deepseek/deepseek-v4.1-flash-1017"
UNIT = "cmu-008057f10479383f"
MINT = "https://brazil-mint.safebox.dev"
KEYSET = "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7"
SCALE = 1_000_000
QUOTE = "X-Clear402-Metered"
PRIVATE = {"Cache-Control": "no-store"}


def error(status, code):
    headers = PRIVATE.copy()
    if code in {
        "coding_timeout", "coding_output_limit", "coding_invalid_response",
        "provider_unavailable", "purchase_cancelled",
    }:
        headers["X-Clear402-Failure"] = code
    return completions.error(status, code.replace("_", " "), code, **headers)


def measure(body, terms, payload=None):
    """Only a complete answer with internally consistent provider counts is billable."""
    choices = body["choices"]
    if (
        body.get("error")
        or body["model"] != MODEL.split("://")[1]
        or not isinstance(choices, list)
        or len(choices) != 1
    ):
        raise ValueError
    choice = choices[0]
    # A truncated coding reply can omit the message entirely.
    if payload is not None and choice.get("finish_reason") == "length":
        raise coding.OutputLimit
    message = choice["message"]
    if payload is not None:
        # Persist only the sanitized choice. Reasoning contributes to usage,
        # but is neither returned to the harness nor stored with the receipt.
        coding.require(
            "function_call" not in message or message["function_call"] is None
        )
        names, seen = coding.conversation(payload)
        answer = coding.Pilot.validate_choice(body, payload, names, seen)
    else:
        answer = message["content"]
        if (
            choice.get("error")
            or choice["finish_reason"] != "stop"
            or message["role"] != "assistant"
            or message.get("tool_calls")
            or message.get("function_call")
            or not isinstance(answer, str)
            or not answer.strip()
        ):
            raise ValueError
        answer.encode("utf-8")
    usage = body["usage"]
    i, o = usage["prompt_tokens"], usage["completion_tokens"]
    if type(i) is not int or type(o) is not int:
        raise ValueError
    total = usage.get("total_tokens", i + o)
    if (
        type(total) is not int
        or not 0 < i <= terms["input_bound"]
        or not 0 < o <= terms["max_tokens"]
        or total != i + o
    ):
        raise ValueError
    weighted = i * terms["input_per_million"] + o * terms["output_per_million"]
    price = (weighted + SCALE - 1) // SCALE
    if not 0 < price <= terms["max_charge"]:
        raise ValueError
    return (
        answer.strip(),
        {"prompt_tokens": i, "completion_tokens": o, "total_tokens": total},
        price,
    )


@dataclass(frozen=True, repr=False)
class Purchase:
    retry: str
    operation: str
    token: str
    proofs: list
    amount: int
    quote: str

    @property
    def payment(self):
        return hashlib.sha256(self.token.encode()).hexdigest()


class Pilot:
    model = MODEL
    route = ROUTE
    coding_route = CODING_ROUTE

    def __init__(
        self,
        config,
        routes,
        changes,
        database,
        secret,
        coding_overhead="",
        coding_rates="",
    ):
        if coding_overhead and not re.fullmatch(r"[1-9][0-9]{0,5}", coding_overhead):
            raise ValueError("Expected positive verified metered coding overhead")
        self.coding_overhead = int(coding_overhead or 0)
        if not re.fullmatch(r"[1-9][0-9]{0,8},[1-9][0-9]{0,8},[1-9][0-9]{0,5}", config):
            raise ValueError(
                "Expected metered input rate,output rate,verified prompt overhead"
            )
        self.input_rate, self.output_rate, self.overhead = map(int, config.split(","))
        self.policy = next((p for p in routes if p.route_id == SOURCE), None)
        p = self.policy
        if (
            not p
            or p not in changes
            or routes[p] != MODEL
            or (p.mint, p.unit, p.keyset) != (MINT, UNIT, KEYSET)
            or any(r.route_id in (ROUTE, CODING_ROUTE) for r in routes)
        ):
            raise ValueError(
                "Metering requires the DeepSeek 1017 Inference Credit change route"
            )
        self.offer = changes[p]
        self.coding_rates = (self.input_rate, self.output_rate, self.offer.limit)
        if coding_rates:
            if not self.coding_overhead or not re.fullmatch(
                r"[1-9][0-9]{0,8},[1-9][0-9]{0,8},[1-9][0-9]{0,4}", coding_rates
            ):
                raise ValueError(
                    "Expected coding input rate, output rate and tender limit"
                )
            self.coding_rates = tuple(map(int, coding_rates.split(",")))
            if not 2 <= self.coding_rates[2] <= 10_000:
                raise ValueError("Coding tender limit must be between 2 and 10000")
        self.key = secret.encode()
        self.database = database
        _, self.limit = hosted.settings("numes-btc")
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS metered_receipts (
                retry TEXT PRIMARY KEY, operation TEXT UNIQUE NOT NULL,
                terms TEXT NOT NULL, usage TEXT NOT NULL, charged INTEGER NOT NULL,
                created INTEGER NOT NULL)""")

    def describe(self, *, structured=False):
        terms = {
            "route_id": ROUTE,
            "model": MODEL,
            "provider": "numes-btc",
            "mint": MINT,
            "unit": UNIT,
            "keyset": KEYSET,
            "friendly_name": "Inference Credits",
            "pricing": "metered-v1",
            "input_per_million": self.input_rate,
            "output_per_million": self.output_rate,
            "denominator": SCALE,
            "rounding": "ceil_total",
            "max_tender": self.offer.limit,
            "usage_fields": ["prompt_tokens", "completion_tokens"],
            "prompt_overhead": self.overhead,
            "output_limit": self.limit,
        }
        if structured:
            if not self.coding_overhead:
                raise ValueError("Metered coding disabled")
            terms.update(
                route_id=CODING_ROUTE,
                input_per_million=self.coding_rates[0],
                output_per_million=self.coding_rates[1],
                max_tender=self.coding_rates[2],
                coding=coding.capabilities(self.limit),
                prompt_overhead=self.coding_overhead,
            )
        return dict(terms, rate_version=change.digest(terms))

    def terms(self, messages, cap, expiry):
        # Operators must validate the byte envelope against the provider template.
        structured = isinstance(messages, dict)
        limit = self.limit
        if structured:
            # Include every tool schema, option, call ID, argument and tool result.
            bound = self.coding_overhead + len(coding.canonical(messages).encode())
            limit = min(
                limit,
                messages.get(
                    "max_tokens", messages.get("max_completion_tokens", limit)
                ),
            )
        else:
            bound = self.overhead + sum(len(m["content"].encode()) for m in messages)
        offer = self.describe(structured=structured)
        if cap > offer["max_tender"]:
            raise ValueError("Tender limit exceeded")
        available = (cap * SCALE - offer["input_per_million"] * bound) // offer[
            "output_per_million"
        ]
        if available < 1:
            raise ValueError
        return dict(
            offer,
            max_charge=cap,
            expires_at=expiry,
            input_bound=bound,
            max_tokens=min(available, limit),
            request_digest=change.digest(messages),
        )

    def quote(self, terms):
        tag = hmac.digest(
            self.key, ("metered-v1:" + change.digest(terms)).encode(), "sha256"
        )
        return str(terms["expires_at"]) + "." + tag.hex()

    def tender(self, token):
        proofs = self.policy.token_proofs(token)
        if len(proofs) > 128 or any(
            p.witness
            or p.secret.lstrip().startswith(("[", "{"))
            or type(p.amount) is not int
            or not re.fullmatch(r"0[23][0-9a-f]{64}", p.C)
            for p in proofs
        ):
            raise ValueError
        return proofs

    async def complete(
        self,
        request,
        data,
        history_turns,
        lock,
        wallet_lock,
        wallet,
        check_notes,
        accept,
    ):
        structured = request.query.get("route") == CODING_ROUTE
        route = CODING_ROUTE if structured else ROUTE
        if (
            list(request.query.items()) != [("route", route)]
            or not isinstance(data, dict)
            or "Authorization" in request.headers
            or "X-Clear402-Change" in request.headers
        ):
            return error(400, "invalid_metered_request")
        cap = data.pop("max_charge", None)
        try:
            if structured:
                model, canonical, _ = coding.parse(data)
                messages = json.loads(canonical)
            else:
                model, message, history = completions.parse_chat(data, history_turns)
                messages = conversation.messages(message, history)
            if model != MODEL or type(cap) is not int or not 1 <= cap <= 2**53 - 1:
                raise ValueError
        except (ValueError, RecursionError, TypeError):
            return error(400, "invalid_metered_request")
        tokens = request.headers.getall("X-Cashu", [])
        keys = request.headers.getall("Idempotency-Key", [])
        quotes = request.headers.getall(QUOTE, [])
        if not tokens and not quotes and not keys:
            if structured and not self.coding_overhead:
                return error(400, "unsupported_coding")
            try:
                terms = self.terms(messages, cap, int(time.time()) + 300)
            except ValueError:
                return error(400, "unsupported_budget")
            return web.json_response(
                {"terms": terms, "quote": self.quote(terms)},
                status=402,
                headers={
                    **PRIVATE,
                    "X-Cashu": replace(self.policy, price=cap).challenge(),
                },
            )
        if (
            len(keys) != 1
            or not re.fullmatch("[a-f0-9]{64}", keys[0])
            or len(tokens) != 1
            or len(quotes) != 1
            or not re.fullmatch(r"[0-9]{10}\.[a-f0-9]{64}", quotes[0])
        ):
            return error(400, "invalid_metered_payment")
        token, quote = tokens[0], quotes[0]
        try:
            proofs = self.tender(token)
            amount = sum(p.amount for p in proofs)
            if amount < cap:
                raise ValueError
        except (ValueError, TypeError, IndexError, AttributeError):
            return error(400, "invalid_tender")
        retry = hashlib.sha256(keys[0].encode()).hexdigest()
        payment = hashlib.sha256(token.encode()).hexdigest()
        op = change.digest(
            "metered-coding-v1" if structured else "metered-v1",
            retry,
            payment,
            quote,
            json.dumps(data, sort_keys=True),
            cap,
        )
        purchase = Purchase(retry, op, token, proofs, amount, quote)
        async with lock:
            try:
                with closing(sqlite3.connect(self.database)) as db:
                    prior = db.execute(
                        "SELECT operation FROM metered_receipts WHERE retry=?", (retry,)
                    ).fetchone()
                    if prior and prior[0] != op:
                        return error(409, "request_already_bound")
                    if not prior:
                        # A paused pilot can still settle or replay a saved choice.
                        if structured and not self.coding_overhead:
                            return error(409, "unsupported_coding")
                        failure = await self.prepare(
                            db, purchase, messages, cap, check_notes
                        )
                        if failure is not None:
                            return failure
                    async with wallet_lock:
                        return await self.finish(db, wallet, accept, purchase)
            except sqlite3.IntegrityError:
                return error(409, "payment_already_bound")
            except Exception:  # noqa: BLE001 - wallet failures require reconciliation
                return error(503, "pending_reconciliation")

    async def prepare(self, db, purchase, messages, cap, check_notes):
        """Only the first attempt may dispatch. Save the outcome before settlement."""
        retry, op, payment = purchase.retry, purchase.operation, purchase.payment
        amount, proofs, quote = purchase.amount, purchase.proofs, purchase.quote
        if db.execute(
            "SELECT 1 FROM cancelled_changes WHERE retry=?", (retry,)
        ).fetchone():
            return error(409, "purchase_cancelled")
        if (
            db.execute("SELECT 1 FROM split_keys WHERE retry=?", (retry,)).fetchone()
            or db.execute(
                "SELECT 1 FROM purchases WHERE payment=?", (payment,)
            ).fetchone()
            or any(
                db.execute(
                    "SELECT 1 FROM submitted_proofs WHERE fingerprint=?",
                    (fingerprint(MINT, p.secret),),
                ).fetchone()
                for p in proofs
            )
        ):
            return error(409, "payment_already_bound")
        expiry = int(quote.split(".")[0])
        try:
            terms = self.terms(messages, cap, expiry)
            if (
                amount > terms["max_tender"]
                or expiry <= time.time()
                or not hmac.compare_digest(quote, self.quote(terms))
            ):
                raise ValueError
        except ValueError:
            return error(409, "stale_metered_quote")
        failure = await check_notes(self.policy, proofs)
        if failure is not None:
            return failure
        if not await change.eligible(self.policy):
            return error(503, "mint_unavailable")
        if terms["route_id"] == CODING_ROUTE:
            try:
                body = await coding.generate(MODEL, messages, terms["max_tokens"])
                answer, usage, price = measure(body, terms, messages)
            except TimeoutError:
                return error(504, "coding_timeout")
            except coding.OutputLimit:
                return error(502, "coding_output_limit")
            except (hosted.ProviderUnavailable, ClientConnectionError):
                return error(502, "provider_unavailable")
            except Exception:  # noqa: BLE001 - never forward provider details
                return error(502, "coding_invalid_response")
        else:
            try:
                body = await hosted.metered_btc(MODEL, messages, terms["max_tokens"])
                answer, usage, price = measure(body, terms)
            except Exception:  # noqa: BLE001 - never forward provider details
                return error(502, "unconfirmed_metered_response")
        created = int(time.time())
        # Same gateway lock as ordinary payments and verified cancellation.
        # The receipt and answer become durable before any mint mutation.
        with db:
            db.execute("BEGIN IMMEDIATE")
            # A different worker may have verified cancellation during inference.
            if db.execute(
                "SELECT 1 FROM cancelled_changes WHERE retry=?", (retry,)
            ).fetchone():
                return error(409, "purchase_cancelled")
            db.execute(
                "INSERT INTO purchases VALUES (?,?,NULL,NULL)",
                (op, payment),
            )
            db.execute("INSERT INTO pending_answers VALUES (?,?)", (op, answer))
            db.execute(
                "INSERT INTO metered_receipts VALUES (?,?,?,?,?,?)",
                (
                    retry,
                    op,
                    json.dumps(terms),
                    json.dumps(usage),
                    price,
                    created,
                ),
            )
            change.reserve_proofs(db, op, self.policy, proofs)
            if amount > price:
                db.execute(
                    "INSERT INTO split_keys VALUES (?,?,?,?,?,?)",
                    (retry, op, MINT, UNIT, KEYSET, price),
                )

    async def finish(self, db, wallet, accept, purchase):
        """Read the original rates and charge even on the first settlement attempt."""
        op, token, proofs, amount = (
            purchase.operation,
            purchase.token,
            purchase.proofs,
            purchase.amount,
        )
        rates, counts, price, created = db.execute(
            "SELECT terms,usage,charged,created FROM metered_receipts WHERE operation=?",
            (op,),
        ).fetchone()
        terms, usage = json.loads(rates), json.loads(counts)
        if not hmac.compare_digest(purchase.quote, self.quote(terms)):
            return error(503, "pending_reconciliation")
        policy = replace(self.policy, price=price)
        event, result, pending = db.execute(
            "SELECT event,result,answer FROM purchases LEFT JOIN pending_answers USING(operation) WHERE operation=?",
            (op,),
        ).fetchone()
        answer = result or pending
        if (
            not answer
            or not 0 < price <= terms["max_charge"] <= amount <= terms["max_tender"]
        ):
            return error(503, "pending_reconciliation")
        if amount > price:
            offer = replace(self.offer, limit=terms["max_tender"])
            response = await offer.confirm(
                db, wallet, op, token, policy, proofs, answer, completed=bool(result)
            )
            payment = json.loads(response.body)["payment"]
        else:
            if not result:
                response = await accept(
                    db,
                    op,
                    token,
                    message=True,
                    policy=policy,
                    proofs=proofs,
                    event=event,
                    answer=answer,
                    saved=pending,
                    pack=None,
                    dispatch_model=MODEL,
                )
                if response.status != 200:
                    return error(503, "pending_reconciliation")
            payment = {
                "mint": MINT,
                "unit": UNIT,
                "keyset": KEYSET,
                "received": amount,
                "charged": price,
                "change": 0,
            }
        return web.json_response(
            {
                "id": "chatcmpl-" + op[:32],
                "object": "chat.completion",
                "created": created,
                "model": MODEL,
                "choices": [json.loads(answer)]
                if terms["route_id"] == CODING_ROUTE
                else [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": answer},
                        "finish_reason": "stop",
                    }
                ],
                "usage": usage,
                "metering": terms,
                "settlement": "settled",
                "payment": payment,
            },
            headers=PRIVATE,
        )
