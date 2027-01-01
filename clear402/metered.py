"""Opt-in, single-token metered inference. Never infer a second time to settle a saved answer."""

import hashlib
import hmac
import json
import logging
import os
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass, replace

from aiohttp import ClientConnectionError, web

from . import (
    change,
    coding,
    completions,
    continuation,
    conversation,
    gemini,
    hosted,
    lingsante,
)
from .availability import TIMEOUT, Boumster
from .routes import Policy
from .settlement import fingerprint

SOURCE = "inference-numes-deepseek-1017"
ROUTE = "metered-numes-deepseek-1017"
CODING_ROUTE = ROUTE + "-coding"
BOUMSTER_MODELS = {
    f"metered-boumster-qwen25-coder-{size}": f"qwen2.5-coder:{size}"
    for size in ("3b", "7b")
}
BOUMSTER_CODING = "metered-boumster-qwen3-8b-coding"
BOUMSTER_SECONDARY = "metered-boumster-qwen3-8b-secondary"
BOUMSTER_MODELS[BOUMSTER_CODING] = "qwen3:8b"
BOUMSTER_MODELS[BOUMSTER_SECONDARY] = BOUMSTER_MODELS[BOUMSTER_CODING]
# Output limit selects a tested profile. Preserve the original signed offer.
BOUMSTER_CODING_TIMEOUTS = {2048: coding.CODING_TIMEOUT_SECONDS, 4096: 480}
BOUMSTER_CONTEXT = 2048
BOUMSTER_7B_OUTPUT = 2048
BOUMSTER_LARGE_CONTEXT = 8192
MISTRAL_CHAT_ROUTE = "metered-openrouter-mistral-small"
CHEAPER_ROUTE = "metered-cheaperinference-qwen4-35b-a3b"
CLAUDE_ROUTE = "metered-openrouter-claude-sonnet-4-6"
CLAUDE_TIMEOUT_SECONDS = 600
CLAUDE_MODEL = "openrouter://anthropic/claude-sonnet-4.6"
QWEN_ROUTE = "metered-openrouter-qwen3-coder"
QWEN_MODEL = "openrouter://qwen/qwen3-coder"
MODEL = "numes-btc://deepseek/deepseek-v4.1-flash-1017"
UNIT = "cmu-008057f10479383f"
MINT = "https://brazil-mint.safebox.dev"
KEYSET = "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7"
SCALE = 1_000_000
MAX_CALL_CHARGE = 10_000
MAX_INFERENCE_TENDER = 100_000
QUOTE = "X-Clear402-Metered"
MODE_HEADER = "X-Clear402-Metering"
PASS = "pass-through"
PRIVATE = {"Cache-Control": "no-store"}


def diagnostic(body, limit):
    """Never include upstream text, headers, prompts, or arbitrary finish reasons."""
    fields = {"Limit": limit}
    if isinstance(body, dict):
        usage = body.get("usage")
        if isinstance(usage, dict):
            for k, label in (
                ("prompt_tokens", "Input"),
                ("completion_tokens", "Output"),
            ):
                value = usage.get(k)
                if type(value) is int and 0 <= value <= 1048576:
                    fields[label] = value
        choices = body.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            reason = choices[0].get("finish_reason")
            if reason in ("length", "stop", "tool_calls", "content_filter"):
                fields["Finish"] = reason
    return {f"X-Clear402-Coding-{k}": str(v) for k, v in fields.items()}


def error(status, code, details=None, *, provider_failure=None):
    headers = PRIVATE.copy()
    if details:
        logging.getLogger(__name__).warning("Coding failure %s %s", code, details)
        headers.update(details)
    if code in {
        "coding_timeout",
        "coding_output_limit",
        "coding_invalid_response",
        "provider_unavailable",
        "purchase_cancelled",
    }:
        headers["X-Clear402-Failure"] = code
    message = code.replace("_", " ")
    if provider_failure is not None:
        # Existing clients use the original status and code for recovery.
        headers[hosted.PROVIDER_REASON] = provider_failure.reason
        message = provider_failure.message
    return completions.error(status, message, code, **headers)


class BudgetExceeded(ValueError):
    """The estimated input leaves no budget for even one output token."""


def measure(body, terms, payload=None):
    """Only a complete answer with internally consistent provider counts is billable."""
    choices = body["choices"]
    if (
        body.get("error")
        or body["model"]
        != terms.get("response_model", terms.get("model", MODEL).split("://")[-1])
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
        names, seen = coding.conversation(
            payload, vision=terms.get("route_id") in lingsante.ROUTES
        )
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
    passthrough = terms.get("metering_mode") == PASS
    total = usage.get("total_tokens", i + o)
    if (
        type(total) is not int
        or not 0 < i <= (1_048_576 if passthrough else terms["input_bound"])
        or not 0 < o <= terms["max_tokens"]
        or total != i + o
    ):
        raise ValueError
    counts = {"prompt_tokens": i, "completion_tokens": o, "total_tokens": total}
    weighted = i * terms["input_per_million"] + o * terms["output_per_million"]
    if "cached_input_per_million" in terms:
        # Cache reads are a subset of prompt tokens. Never trust client counts.
        details = usage.get("prompt_tokens_details", {})
        if not isinstance(details, dict):
            raise ValueError("Invalid prompt usage")
        cached = details.get("cached_tokens", 0)
        if type(cached) is not int or not 0 <= cached <= i:
            raise ValueError("Invalid cached input count")
        counts["prompt_tokens_details"] = {"cached_tokens": cached}
        weighted -= cached * (
            terms["input_per_million"] - terms["cached_input_per_million"]
        )
    price = (weighted + SCALE - 1) // SCALE
    if passthrough:
        # Preserve actual usage even when the operator covers an overrun.
        price = min(price, terms["max_charge"])
    if not 0 < price <= terms["max_charge"]:
        raise ValueError
    return answer.strip(), counts, price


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


def configure(
    rows,
    routes,
    changes,
    database,
    secret,
    names,
    ollama_url,
    config="",
    coding_overhead="",
    coding_rates="",
):
    """Build independent offers sharing the existing settlement and recovery store."""
    pilots = {}
    used = {p.route_id for p in routes}
    sources = {}
    for policy in routes:
        selector = policy.route_id or f"default:{policy.unit}"
        sources.setdefault(selector, []).append(policy)

    if (coding_overhead or coding_rates) and not config:
        raise ValueError("Metered coding requires CLEAR402_METERED_RATES")
    if config:
        # Reconstruct the original two offers without changing signed terms.
        if not re.fullmatch(r"[1-9][0-9]{0,8},[1-9][0-9]{0,8},[1-9][0-9]{0,5}", config):
            raise ValueError(
                "Expected metered input rate,output rate,verified prompt overhead"
            )
        i, o, overhead = map(int, config.split(","))
        p = next((p for p in routes if p.route_id == SOURCE), None)
        if (
            p not in changes
            or routes[p] != MODEL
            or (p.mint, p.unit, p.keyset) != (MINT, UNIT, KEYSET)
            or used.intersection((ROUTE, CODING_ROUTE))
        ):
            raise ValueError(
                "Metering requires the DeepSeek 1017 Inference Credit change route"
            )
        if coding_overhead and not re.fullmatch(r"[1-9][0-9]{0,5}", coding_overhead):
            raise ValueError("Expected positive verified metered coding overhead")
        limit = hosted.settings("numes-btc")[1]
        base = Pilot(
            route=ROUTE,
            policy=p,
            offer=changes[p],
            database=database,
            key=secret.encode(),
            friendly_name="Inference Credits",
            input_rate=i,
            output_rate=o,
            overhead=overhead,
            limit=limit,
            tender_limit=changes[p].limit,
        )
        pilots[ROUTE] = base
        tender = base.tender_limit
        if coding_rates:
            if not coding_overhead or not re.fullmatch(
                r"[1-9][0-9]{0,8},[1-9][0-9]{0,8},[1-9][0-9]{0,5}", coding_rates
            ):
                raise ValueError(
                    "Expected coding input rate, output rate and tender limit"
                )
            i, o, tender = map(int, coding_rates.split(","))
            if not 2 <= tender <= MAX_INFERENCE_TENDER:
                raise ValueError("Coding tender limit must be between 2 and 100000")
        # Only the dedicated BTC coding pilot can override the shared text limit.
        coding_limit = os.getenv("CLEAR402_METERED_CODING_MAX_TOKENS", "")
        if coding_limit and coding_limit not in {
            str(n) for n in coding.DEEPSEEK_OUTPUT_LIMITS
        }:
            raise ValueError(
                "Expected metered coding output limit of 1024, 4096, 8192 or 16384"
            )
        # Keep the paused route addressable for replay and cancellation.
        pilots[CODING_ROUTE] = replace(
            base,
            route=CODING_ROUTE,
            allow_passthrough=os.getenv("CLEAR402_METERED_CODING_PASSTHROUGH") == "1",
            limit=int(coding_limit or limit),
            structured=True,
            extended=os.getenv("CLEAR402_METERED_CODING_CONTEXT") == "1",
            overhead=int(coding_overhead or 0),
            paused=not coding_overhead,
            input_rate=i,
            output_rate=o,
            tender_limit=tender,
        )

    required = {
        "source",
        "route_id",
        "operation",
        "input_per_million",
        "output_per_million",
        "prompt_overhead",
        "output_limit",
    }
    for row in rows:
        # These offers borrow only the source credit identity and change journal.
        boumster = isinstance(row, dict) and row.get("backend") == "boumster"
        if boumster:
            row = row.copy()
            row.pop("backend")
            local_model = row.pop("model", None)
        qwen = isinstance(row, dict) and row.get("model") == QWEN_MODEL
        mistral_chat = (
            isinstance(row, dict) and row.get("model") == hosted.MISTRAL_SMALL
        )
        google = isinstance(row, dict) and row.get("model") == gemini.MODEL
        cheaper = isinstance(row, dict) and row.get("model") == hosted.CHEAPER_MODEL
        claude = isinstance(row, dict) and row.get("model") == CLAUDE_MODEL
        call_ceiling = MAX_CALL_CHARGE
        if claude:
            row = row.copy()
            call_ceiling = row.pop("max_charge_limit", MAX_CALL_CHARGE)
            if (
                type(call_ceiling) is not int
                or not 1 <= call_ceiling <= MAX_INFERENCE_TENDER
            ):
                raise ValueError("Claude max_charge_limit must be between 1 and 100000")
        care_model = row.get("model") if isinstance(row, dict) else None
        care = care_model in (lingsante.MODEL, hosted.MUSE_MODEL)
        hosted_profile = qwen or mistral_chat or google or claude or cheaper or care
        if hosted_profile:
            row = row.copy()
            row.pop("model")
        # Additional session routes require an explicit operator choice.
        extra_session = isinstance(row, dict) and "session" in row
        if extra_session:
            row = row.copy()
            if row.pop("session") is not True:
                raise ValueError("Expected session: true on an additional coding offer")
        if qwen:
            passthrough = row.pop("pass_through", False)
            if type(passthrough) is not bool:
                raise ValueError("Expected a boolean Qwen pass-through flag")
        # Normalize whole-credit shorthand before hashing or saving the offer.
        per_token = {"input_per_token", "output_per_token"}
        if isinstance(row, dict) and "cached_input_per_token" in row:
            per_token.add("cached_input_per_token")
        if isinstance(row, dict) and per_token.intersection(row):
            if (
                not per_token.issubset(row)
                or {
                    "input_per_million",
                    "output_per_million",
                    "cached_input_per_million",
                }.intersection(row)
                or any(type(row[k]) is not int for k in per_token)
            ):
                raise ValueError("Use one complete pair of integer metered rates")
            row = row.copy()
            for field in per_token:
                row[field.replace("_per_token", "_per_million")] = (
                    row.pop(field) * SCALE
                )
        if (
            not isinstance(row, dict)
            or set(row)
            - {"max_tender", "response_model", "paused", "cached_input_per_million"}
            != required
        ):
            raise ValueError("Invalid metered rate fields")
        route = row["route_id"]
        if (
            not isinstance(route, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", route)
            or route in pilots
            or route in used
            or (route in BOUMSTER_MODELS) != boumster
            or (route == gemini.ROUTE) != google
            or (route == lingsante.ROUTE) != (care_model == lingsante.MODEL)
            or (route == lingsante.MUSE_ROUTE) != (care_model == hosted.MUSE_MODEL)
            or (route == CHEAPER_ROUTE) != cheaper
            or (route == CLAUDE_ROUTE) != claude
            or route in (ROUTE, CODING_ROUTE)
        ):
            raise ValueError("Invalid or conflicting metered route ID")
        source = row["source"]
        if care:
            # ClearCare has no fixed-price source. Reuse only the shared Clear
            # journal, never another offer's credit identity or tender limit.
            journal = next((o.journal for o in changes.values() if not o.cash), None)
            if (
                source != "clearcare"
                or journal is None
                or not extra_session
                or row["input_per_million"] != 0
                or row.get("cached_input_per_million") != 0
                or row["output_per_million"] != 5000
                or row["prompt_overhead"] != 256
                or row["output_limit"] not in (lingsante.LEGACY_LIMIT, lingsante.LIMIT)
                or (
                    care_model == hosted.MUSE_MODEL
                    and (
                        row["output_limit"] != lingsante.LIMIT
                        or row.get("max_tender") != 1000
                    )
                )
                or "response_model" in row
            ):
                raise ValueError("Invalid ClearCare profile")
            p, model = lingsante.CREDIT, care_model
            base_offer = change.Offer.build(p, model, 1000, journal)
        else:
            if not isinstance(source, str) or len(sources.get(source, [])) != 1:
                raise ValueError("Expected one metered source route")
            p = sources[source][0]
            if p not in changes or changes[p].cash:
                raise ValueError(
                    "Metered source requires a Clear route with change enabled"
                )
            model, base_offer = routes[p], changes[p]
            if model in (lingsante.MODEL, hosted.MUSE_MODEL):
                raise ValueError("Health model requires the ClearCare profile")
        if row["operation"] not in ("chat", "coding"):
            raise ValueError("Expected chat or coding metered operation")
        secondary = (p.mint, p.unit, p.keyset) != (MINT, UNIT, KEYSET)
        if extra_session and (
            not secondary
            or row["operation"] != "coding"
            or route == QWEN_ROUTE
            or (qwen and passthrough)
        ):
            raise ValueError(
                "Expected a separate standard coding route for another Clear credit"
            )
        cached_rate = row.get("cached_input_per_million")
        if "cached_input_per_million" in row and (
            type(cached_rate) is not int
            or type(row["input_per_million"]) is not int
            or not 0 <= cached_rate <= row["input_per_million"]
        ):
            raise ValueError(
                "Expected cached input rate between zero and the input rate"
            )
        if boumster:
            local_coding = route in (BOUMSTER_CODING, BOUMSTER_SECONDARY)
            # Secondary sessions borrow only the configured Clear identity and journal.
            primary = (
                not secondary
                and source == "inference-mistral"
                and model == hosted.MISTRAL_SMALL
            )
            if (
                local_model != BOUMSTER_MODELS[route]
                or extra_session != (route == BOUMSTER_SECONDARY)
                or (not extra_session and not primary)
                or row["operation"] != ("coding" if local_coding else "chat")
                or cached_rate is None
                or row["prompt_overhead"] != 256
                or "response_model" in row
            ):
                raise ValueError("Invalid Boumster Inference Credit profile")
            if local_coding and (
                row["input_per_million"] != 0
                or cached_rate != 0
                or type(row["output_per_million"]) is not int
                or row["output_per_million"] > 500_000
                or (not extra_session and row["output_per_million"] != 500_000)
                or type(row["output_limit"]) is not int
                or row["output_limit"] not in BOUMSTER_CODING_TIMEOUTS
                or (not extra_session and row.get("max_tender") != MAX_INFERENCE_TENDER)
            ):
                raise ValueError("Invalid Boumster Qwen3 coding profile")
            model = local_model
        if qwen:
            if (
                (not extra_session and (route != QWEN_ROUTE or secondary))
                or row["operation"] != "coding"
                or (
                    cached_rate is None
                    and (
                        row["input_per_million"] != SCALE
                        or row["output_per_million"] != SCALE
                    )
                )
                or row["prompt_overhead"] != 256
                or row["output_limit"] != 16384
                or (not extra_session and row.get("max_tender") != MAX_INFERENCE_TENDER)
                or "response_model" in row
            ):
                raise ValueError("Invalid Qwen Inference Credit coding profile")
            model = QWEN_MODEL
        if claude or cheaper:
            if (
                source != "inference-mistral"
                or model != hosted.MISTRAL_SMALL
                or row["operation"] != "coding"
                or secondary
                or cached_rate is None
                or row["prompt_overhead"] != 256
                or row["output_limit"] != (8192 if cheaper else 16384)
                or row.get("max_tender") != MAX_INFERENCE_TENDER
                or "response_model" in row
            ):
                if cheaper:
                    raise ValueError("Invalid Cheaper Inference coding profile")
                raise ValueError("Invalid Claude Sonnet 4.6 coding profile")
            model = hosted.CHEAPER_MODEL if cheaper else CLAUDE_MODEL
        if google:
            if (
                source != "inference-mistral"
                or model != hosted.MISTRAL_SMALL
                or row["operation"] != "coding"
                or (p.mint, p.unit, p.keyset) != (MINT, UNIT, KEYSET)
                or cached_rate != 0
                or row["input_per_million"] != 0
                or row["output_per_million"] != SCALE
                or row["prompt_overhead"] != 256
                or row["output_limit"] != gemini.LIMIT
                or row.get("max_tender") != MAX_INFERENCE_TENDER
                or "response_model" in row
            ):
                raise ValueError("Invalid Gemini coding profile")
            model = gemini.MODEL
        if mistral_chat and (
            route != MISTRAL_CHAT_ROUTE
            or source != "inference-mistral"
            or model != hosted.MISTRAL_SMALL
            or row["operation"] != "chat"
            or (p.mint, p.unit, p.keyset) != (MINT, UNIT, KEYSET)
            or cached_rate is None
            or "response_model" in row
        ):
            raise ValueError("Invalid Mistral Small Inference Credit chat profile")
        provider = hosted.provider_for(model)
        response_model = row.get("response_model")
        if "response_model" in row and (
            not isinstance(response_model, str)
            or not re.fullmatch(r"[a-zA-Z0-9_./:-]{1,256}", response_model)
        ):
            raise ValueError("Invalid metered response model")
        paused = row.get("paused", False)
        if type(paused) is not bool:
            raise ValueError("Expected a boolean metered pause flag")
        structured = row["operation"] == "coding"
        maximum = 16384 if qwen or claude else 8192
        if boumster:
            maximum = max(BOUMSTER_CODING_TIMEOUTS) if local_coding else 512
            if (
                model == "qwen2.5-coder:7b"
                and row["output_limit"] == BOUMSTER_7B_OUTPUT
            ):
                maximum = BOUMSTER_7B_OUTPUT
        if provider != "ollama":
            provider_limit = hosted.settings(provider)[1]
            if mistral_chat:
                maximum = hosted.MISTRAL_CHAT_LIMIT
            elif not structured or provider != "openrouter":
                maximum = provider_limit
        tender = row.get("max_tender", base_offer.limit)
        for name, value, upper in [
            ("input_per_million", row["input_per_million"], 999_999_999),
            ("output_per_million", row["output_per_million"], 999_999_999),
            ("prompt_overhead", row["prompt_overhead"], 999_999),
            ("output_limit", row["output_limit"], maximum),
            (
                "max_tender",
                tender,
                MAX_INFERENCE_TENDER
                if (hosted_profile or boumster) and not extra_session
                else min(base_offer.limit, 10_000),
            ),
        ]:
            # Only explicit three-rate offers can make all input free.
            minimum = 0 if name == "input_per_million" and cached_rate == 0 else 1
            if type(value) is not int or not minimum <= value <= upper:
                raise ValueError(f"Invalid metered {name} for {route}")
        pilots[route] = Pilot(
            route=route,
            policy=p,
            offer=change.Offer.build(p, model, tender, base_offer.journal)
            if hosted_profile or boumster
            else base_offer,
            boumster=boumster,
            mistral_chat=mistral_chat,
            qwen=qwen,
            extra_session=extra_session,
            extended=qwen or google or claude or cheaper or care,
            call_ceiling=call_ceiling,
            allow_passthrough=passthrough if qwen else False,
            database=database,
            key=secret.encode(),
            friendly_name="ClearCare - for Healthcare"
            if care
            else names.get(p) or p.unit,
            input_rate=row["input_per_million"],
            cached_input_rate=cached_rate,
            output_rate=row["output_per_million"],
            overhead=row["prompt_overhead"],
            limit=row["output_limit"],
            tender_limit=tender,
            structured=structured,
            ollama_base=ollama_url(boumster=True)
            if boumster
            else ollama_url()
            if provider == "ollama"
            else None,
            response_model=response_model,
            paused=paused,
        )
    if pilots:
        with closing(sqlite3.connect(database)) as db, db:
            if gemini.ROUTE in pilots:
                db.execute("""CREATE TABLE IF NOT EXISTS gemini_tool_context (
                    handle TEXT PRIMARY KEY, sealed BLOB NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS metered_receipts (
                retry TEXT PRIMARY KEY, operation TEXT UNIQUE NOT NULL,
                terms TEXT NOT NULL, usage TEXT NOT NULL, charged INTEGER NOT NULL,
                created INTEGER NOT NULL)""")
    return pilots


@dataclass(frozen=True, repr=False, kw_only=True)
class Pilot:
    route: str
    policy: Policy
    offer: change.Offer
    database: str
    key: bytes
    friendly_name: str
    input_rate: int
    output_rate: int
    overhead: int
    limit: int
    tender_limit: int
    structured: bool = False
    ollama_base: str | None = None
    response_model: str | None = None
    paused: bool = False
    allow_passthrough: bool = False
    extended: bool = False
    qwen: bool = False
    extra_session: bool = False
    boumster: bool = False
    mistral_chat: bool = False
    cached_input_rate: int | None = None
    monitor: Boumster | None = None
    call_ceiling: int = MAX_CALL_CHARGE
    claude_timeout: int = CLAUDE_TIMEOUT_SECONDS
    legacy_image_limits: bool = False

    @property
    def available(self):
        return not self.paused and (
            self.monitor is None or self.monitor.status(self.model) == "Online"
        )

    @property
    def dedicated_coding(self):
        return (
            self.route
            in (
                CODING_ROUTE,
                gemini.ROUTE,
                CLAUDE_ROUTE,
                CHEAPER_ROUTE,
                *lingsante.ROUTES,
            )
            or self.qwen
        )

    @property
    def context_bytes(self):
        if self.route in lingsante.ROUTES and not self.legacy_image_limits:
            return lingsante.REQUEST_BYTES
        return coding.EXTENDED_BYTES if self.dedicated_coding else None

    @property
    def model(self):
        return self.offer.model

    def describe(self):
        terms = {
            "route_id": self.route,
            "model": self.model,
            "provider": hosted.provider_for(self.model),
            "mint": self.policy.mint,
            "unit": self.policy.unit,
            "keyset": self.policy.keyset,
            "friendly_name": self.friendly_name,
            "pricing": "metered-v1",
            "input_per_million": self.input_rate,
            "output_per_million": self.output_rate,
            "denominator": SCALE,
            "rounding": "ceil_total",
            "max_tender": self.tender_limit,
            "usage_fields": ["prompt_tokens", "completion_tokens"],
            "prompt_overhead": self.overhead,
            "output_limit": self.limit,
        }
        if self.cached_input_rate is not None:
            terms["pricing"] = "metered-v2"
            terms["cached_input_per_million"] = self.cached_input_rate
            terms["usage_fields"].append("prompt_tokens_details.cached_tokens")
        # Preserve signed terms for existing offers and saved purchases.
        if (
            self.dedicated_coding or self.mistral_chat or self.boumster
        ) and self.tender_limit > MAX_CALL_CHARGE:
            terms["max_charge_limit"] = self.call_ceiling
        if self.structured:
            terms["coding"] = coding.capabilities(self.limit)
            if self.route in lingsante.ROUTES:
                terms["max_charge_limit"] = (
                    self.limit * self.output_rate + SCALE - 1
                ) // SCALE
                terms["coding"].update(
                    context_tokens=lingsante.CONTEXT,
                    image_input={
                        "formats": list(lingsante.FORMATS),
                        "max_images": 1,
                        "max_bytes": 128 * 1024
                        if self.legacy_image_limits
                        else lingsante.MAX_BYTES,
                        "max_side": lingsante.SIDE,
                        "transport": "data_url",
                    },
                )
            if self.route == CLAUDE_ROUTE:
                terms["coding"]["timeout_seconds"] = self.claude_timeout
            if self.boumster:
                terms["max_charge_limit"] = (
                    self.limit * self.output_rate + SCALE - 1
                ) // SCALE
                terms["coding"].update(
                    context_tokens=BOUMSTER_LARGE_CONTEXT,
                    thinking=False,
                    timeout_seconds=BOUMSTER_CODING_TIMEOUTS[self.limit],
                )
            if self.route == gemini.ROUTE:
                terms["max_charge_limit"] = gemini.LIMIT
            if self.extended:
                terms["coding"].update(
                    max_chars=lingsante.REQUEST_BYTES
                    if self.route in lingsante.ROUTES and not self.legacy_image_limits
                    else coding.EXTENDED_CHARS,
                    max_bytes=self.context_bytes or coding.EXTENDED_BYTES,
                    sealed_tool_context=self.route == CODING_ROUTE,
                )
        if self.response_model:
            terms["response_model"] = self.response_model
        return dict(terms, rate_version=change.digest(terms))

    def terms(self, messages, cap, expiry, *, passthrough=False, session_tokens=None):
        offer = self.describe()
        if cap > offer.get("max_charge_limit", offer["max_tender"]):
            raise ValueError("Tender limit exceeded")
        structured = isinstance(messages, dict)
        limit = self.limit
        if structured:
            limit = min(
                limit,
                messages.get(
                    "max_tokens", messages.get("max_completion_tokens", limit)
                ),
            )
        terms = dict(
            offer,
            max_charge=cap,
            expires_at=expiry,
            request_digest=change.digest(messages),
        )
        if structured and self.route == CODING_ROUTE:
            if not self.extended:
                coding.canonical(messages)
            if messages.get("clear402_context"):
                if not self.extended or not passthrough:
                    raise ValueError
                continuation.restore(messages, self.key)
        if passthrough:
            if not (self.allow_passthrough and self.dedicated_coding and structured):
                raise ValueError("Pass-through unavailable")
            return dict(terms, metering_mode=PASS, max_tokens=limit)
        # Native coding clients reproduce the original byte-based quote.
        # Only the session adapter supplies a locally counted prompt.
        if session_tokens is not None:
            if (
                not (self.boumster or self.route == CLAUDE_ROUTE)
                or not structured
                or type(session_tokens) is not int
                or session_tokens <= 0
            ):
                raise ValueError("Invalid session token count")
            bound = self.overhead + session_tokens
        elif self.route in lingsante.ROUTES:
            bound = lingsante.input_bound(messages, self.overhead, self.limit)
        elif structured:
            bound = self.overhead + len(
                coding.canonical(
                    messages,
                    max_chars=coding.EXTENDED_CHARS
                    if self.extended
                    else coding.MAX_CHARS,
                ).encode()
            )
        else:
            bound = self.overhead + sum(len(m["content"].encode()) for m in messages)
        # Ollama can silently trim older turns. Bound the entire exchange
        # before quoting, including the template and space for the answer.
        if self.boumster:
            # The original 512-token profile keeps its original signed bounds.
            context = (
                BOUMSTER_LARGE_CONTEXT
                if structured or self.limit == BOUMSTER_7B_OUTPUT
                else BOUMSTER_CONTEXT
            )
            # Coding clients verify the exact budget-derived output size.
            # Decline before payment rather than silently trimming their tools.
            if (
                structured
                and bound + min(limit, cap * SCALE // self.output_rate) > context
            ):
                raise ValueError("Boumster coding context full")
            limit = min(limit, context - bound)
            if limit < 1:
                raise ValueError("Boumster context full")
        available = (cap * SCALE - self.input_rate * bound) // self.output_rate
        if available < 1:
            raise BudgetExceeded
        return dict(terms, input_bound=bound, max_tokens=min(available, limit))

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
        structured = self.structured
        route = self.route
        if (
            list(request.query.items()) != [("route", route)]
            or not isinstance(data, dict)
            or "Authorization" in request.headers
            or "X-Clear402-Change" in request.headers
        ):
            return error(400, "invalid_metered_request")
        modes = request.headers.getall(MODE_HEADER, [])
        if modes and (modes != [PASS] or not self.dedicated_coding):
            return error(400, "unsupported_metering_mode")
        passthrough = bool(modes)
        cap = data.pop("max_charge", None)
        try:
            if structured:
                # Accept saved requests even after a rollback to a smaller offer.
                request_limit = (
                    max(coding.DEEPSEEK_OUTPUT_LIMITS)
                    if self.dedicated_coding
                    else 8192
                )
                model, canonical, _ = coding.parse(
                    data,
                    request_limit=request_limit,
                    vision=self.route in lingsante.ROUTES,
                    extended=self.dedicated_coding
                    and (self.extended or QUOTE in request.headers),
                )
                if (
                    self.qwen
                    or self.route
                    in (gemini.ROUTE, CLAUDE_ROUTE, CHEAPER_ROUTE, *lingsante.ROUTES)
                ) and "clear402_context" in data:
                    raise ValueError
                messages = json.loads(canonical)
            else:
                model, message, history = completions.parse_chat(
                    data,
                    history_turns,
                    question_limit=2304 if self.mistral_chat or self.boumster else 500,
                )
                messages = conversation.messages(message, history)
            if model != self.model or type(cap) is not int or not 1 <= cap <= 2**53 - 1:
                raise ValueError
        except (ValueError, RecursionError, TypeError):
            return error(400, "invalid_metered_request")
        tokens = request.headers.getall("X-Cashu", [])
        keys = request.headers.getall("Idempotency-Key", [])
        quotes = request.headers.getall(QUOTE, [])
        if not tokens and not quotes and not keys:
            if passthrough and not self.allow_passthrough:
                return error(400, "unsupported_metering_mode")
            if self.paused:
                return error(
                    400, "unsupported_coding" if structured else "metered_paused"
                )
            if not self.available:
                return error(502, "provider_unavailable")
            try:
                terms = self.terms(
                    messages, cap, int(time.time()) + 300, passthrough=passthrough
                )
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
                        if self.paused:
                            return error(
                                409,
                                "unsupported_coding"
                                if structured
                                else "metered_paused",
                            )
                        # Saved purchases bypass availability and replay their original receipt.
                        if not self.available:
                            return error(502, "provider_unavailable")
                        failure = await self.prepare(
                            db,
                            purchase,
                            messages,
                            cap,
                            check_notes,
                            passthrough=passthrough,
                        )
                        if failure is not None:
                            return failure
                    async with wallet_lock:
                        return await self.finish(db, wallet, accept, purchase)
            except sqlite3.IntegrityError:
                return error(409, "payment_already_bound")
            except Exception:  # noqa: BLE001 - wallet failures require reconciliation
                return error(503, "pending_reconciliation")

    async def generate(self, messages, limit):
        if self.ollama_base:
            payload = messages if self.structured else {"messages": messages}
            if self.boumster and self.structured:
                # Provider-only option applied after quote validation. Never
                # mutate the canonical request used for payment and replay.
                payload = dict(payload, reasoning_effort="none")
            return await coding.generate(
                self.model,
                payload,
                limit,
                ollama_base=self.ollama_base,
                **(
                    {"total_timeout": BOUMSTER_CODING_TIMEOUTS[self.limit]}
                    if self.boumster and self.structured
                    else {}
                ),
                **({"connect_timeout": TIMEOUT} if self.monitor else {}),
            )
        if self.route == CODING_ROUTE:
            return await coding.generate(
                self.model, messages, limit, btc_coding_limit=self.limit
            )
        if self.structured:
            if self.route == CLAUDE_ROUTE:
                # Keep extended thinking off. Never mutate the signed conversation.
                messages = dict(messages, reasoning={"effort": "none"})
                return await coding.generate(
                    self.model, messages, limit, total_timeout=self.claude_timeout
                )
            return await coding.generate(self.model, messages, limit)
        if hosted.provider_for(self.model) == "numes-btc":
            return await hosted.metered_btc(self.model, messages, limit)
        if self.mistral_chat:
            return await hosted.metered_chat(
                self.model, messages, limit, mistral_chat=True
            )
        return await hosted.metered_chat(self.model, messages, limit)

    async def prepare(
        self,
        db,
        purchase,
        messages,
        cap,
        check_notes,
        *,
        passthrough=False,
        session_tokens=None,
    ):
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
                    (fingerprint(self.policy.mint, p.secret),),
                ).fetchone()
                for p in proofs
            )
        ):
            return error(409, "payment_already_bound")
        expiry = int(quote.split(".")[0])
        try:
            options = {"passthrough": passthrough, "session_tokens": session_tokens}
            if self.route == lingsante.ROUTE:
                # Only the original signed profile can settle an older purchase.
                # Try the smaller context reservation even if the new one would overflow.
                candidates = [self]
                if self.limit == lingsante.LIMIT:
                    candidates.append(replace(self, limit=lingsante.LEGACY_LIMIT))
                candidates.append(
                    replace(
                        self, limit=lingsante.LEGACY_LIMIT, legacy_image_limits=True
                    )
                )
                for candidate in candidates:
                    try:
                        terms = candidate.terms(messages, cap, expiry, **options)
                    except ValueError:
                        continue
                    if hmac.compare_digest(quote, self.quote(terms)):
                        break
                else:
                    raise ValueError("Unrecognized LingSante quote")
            elif self.route == CLAUDE_ROUTE:
                # Timeout is part of the signed rate version. Reconstruct
                # existing offers only for matching, unexpired signatures.
                ceilings = [self.call_ceiling]
                if self.call_ceiling != MAX_CALL_CHARGE and cap <= MAX_CALL_CHARGE:
                    ceilings.append(MAX_CALL_CHARGE)
                candidates = (
                    replace(self, call_ceiling=ceiling, claude_timeout=timeout)
                    for ceiling in ceilings
                    if cap <= ceiling
                    for timeout in (self.claude_timeout, coding.CODING_TIMEOUT_SECONDS)
                )
                for candidate in candidates:
                    terms = candidate.terms(messages, cap, expiry, **options)
                    if hmac.compare_digest(quote, self.quote(terms)):
                        break
                else:
                    raise ValueError("Unrecognized Claude quote")
            elif self.route == BOUMSTER_SECONDARY and self.output_rate != 500_000:
                # Old caps can exceed the new ceiling. Reconstruct only the
                # exact previous signed terms before applying the new limits.
                prior = replace(self, output_rate=500_000)
                terms = prior.terms(messages, cap, expiry, **options)
                if not hmac.compare_digest(quote, self.quote(terms)):
                    terms = self.terms(messages, cap, expiry, **options)
            else:
                terms = self.terms(messages, cap, expiry, **options)
            if (
                self.route == BOUMSTER_CODING
                and self.limit == 4096
                and not hmac.compare_digest(quote, self.quote(terms))
            ):
                # Reconstruct the previous signed offer during a profile upgrade.
                terms = replace(self, limit=2048).terms(
                    messages,
                    cap,
                    expiry,
                    passthrough=passthrough,
                    session_tokens=session_tokens,
                )
            if (
                self.boumster
                and not self.structured
                and self.limit == BOUMSTER_7B_OUTPUT
                and not hmac.compare_digest(quote, self.quote(terms))
            ):
                # Honor only still-live, signed quotes from previous 7B
                # profiles. Never reprice a submitted request at the new rate.
                prior = self
                if (
                    self.output_rate == 500_000
                    and self.input_rate == self.cached_input_rate == 0
                ):
                    prior = replace(self, output_rate=SCALE)
                    terms = prior.terms(messages, cap, expiry, passthrough=passthrough)
                if not hmac.compare_digest(quote, self.quote(terms)):
                    terms = replace(prior, limit=512).terms(
                        messages, cap, expiry, passthrough=passthrough
                    )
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
        if not self.available:  # A probe may have failed during proof validation.
            return error(502, "provider_unavailable")
        signatures = []
        if self.structured:
            body = None
            limit = terms["max_tokens"]

            def failure_response(status, code, provider_failure=None):
                details = (
                    diagnostic(body, limit)
                    if self.dedicated_coding or (self.boumster and self.structured)
                    else None
                )
                return error(status, code, details, provider_failure=provider_failure)

            try:
                enabled = messages.get("clear402_context")
                upstream = (
                    continuation.restore(messages, self.key) if enabled else messages
                )
                if self.route == gemini.ROUTE:
                    upstream = gemini.restore(db, messages, self.key)
                body = await self.generate(upstream, limit)
                if self.route == gemini.ROUTE:
                    signatures = gemini.capture(body, self.key)
                answer, usage, price = measure(body, terms, messages)
                if enabled:
                    answer = continuation.seal(answer, body, self.key)
            except TimeoutError:
                return failure_response(504, "coding_timeout")
            except coding.OutputLimit:
                return failure_response(502, "coding_output_limit")
            except hosted.ProviderUnavailable as exc:
                return failure_response(502, "provider_unavailable", exc)
            except ClientConnectionError:
                return failure_response(
                    502, "provider_unavailable", hosted.ProviderUnavailable()
                )
            except Exception:  # noqa: BLE001 - never forward provider details
                return failure_response(502, "coding_invalid_response")
        else:
            try:
                body = await self.generate(messages, terms["max_tokens"])
                answer, usage, price = measure(body, terms)
            except hosted.ProviderUnavailable as exc:
                return error(502, "unconfirmed_metered_response", provider_failure=exc)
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
            if signatures:
                db.executemany(
                    "INSERT INTO gemini_tool_context VALUES (?,?)", signatures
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
                    (
                        retry,
                        op,
                        self.policy.mint,
                        self.policy.unit,
                        self.policy.keyset,
                        price,
                    ),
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
        if (
            terms["route_id"] != self.route
            or terms["model"] != self.model
            or (terms["mint"], terms["unit"], terms["keyset"])
            != (self.policy.mint, self.policy.unit, self.policy.keyset)
            or ("coding" in terms) != self.structured
        ):
            return error(409, "request_already_bound")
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
                    dispatch_model=self.model,
                )
                if response.status != 200:
                    return error(503, "pending_reconciliation")
            payment = {
                "mint": self.policy.mint,
                "unit": self.policy.unit,
                "keyset": self.policy.keyset,
                "received": amount,
                "charged": price,
                "change": 0,
            }
        return web.json_response(
            {
                "id": "chatcmpl-" + op[:32],
                "object": "chat.completion",
                "created": created,
                "model": self.model,
                "choices": [json.loads(answer)]
                if self.structured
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
