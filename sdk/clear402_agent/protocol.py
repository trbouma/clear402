"""Strict, local checks for the subset of Cashu and chat used by Clear402."""

import base64
import hashlib
import io
import json
import re
from dataclasses import dataclass
from http.client import HTTPSConnection
from urllib.parse import urlsplit

import bech32
import cbor2


class PolicyError(ValueError):
    """The request, funding or offer does not match sponsor policy."""


def require(condition):
    if not condition:
        raise PolicyError("Unexpected Clear402 terms, token or response")


def positive(value):
    return type(value) is int and 0 < value < 2**53


@dataclass(frozen=True, kw_only=True)
class Policy:
    gateway: str
    model: str
    route: str
    mint: str
    unit: str
    keyset: str
    price: int
    max_tender: int
    change: str = "exact"
    max_fee: int = 0

    def __post_init__(self):
        for origin in (self.mint, self.gateway):
            url = urlsplit(origin)
            require(
                url.hostname
                and url.scheme == "https"
                and origin == "https://" + url.netloc
                and url.username is None
                and url.port != 0
                and re.fullmatch(r"[a-zA-Z0-9.-]+(:[0-9]+)?", url.netloc)
            )
        require(isinstance(self.model, str) and self.model.strip())
        require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", self.route))
        require(type(self.max_fee) is int and 0 <= self.max_fee < 2**53)
        if self.unit == "sat":
            require(re.fullmatch(r"00[0-9a-f]{14}|01[0-9a-f]{64}", self.keyset))
            require(self.change == "direct")
        else:
            require(re.fullmatch(r"cmu-[0-9a-f]{16}", self.unit))
            require(re.fullmatch(r"01[0-9a-f]{64}", self.keyset))
            require(self.max_fee == 0)
        require(
            positive(self.price)
            and positive(self.max_tender)
            and self.price <= self.max_tender
        )
        require(self.change in ("exact", "direct", "mint"))
        if self.unit == "sat":
            require(self.max_tender > self.price)

    def check_asset(self, data, key="keyset"):
        require(
            (data["mint"], data["unit"], data[key])
            == (self.mint, self.unit, self.keyset)
        )

    def proofs(self, token, amount):
        """Check denomination and identity locally. Only settlement verifies value."""
        try:
            require(positive(amount) and amount <= self.max_tender)
            data = decode(standard_token(token), "cashuB")
            require(data["m"] == self.mint and data["u"] == self.unit)
            require(isinstance(data["t"], list) and len(data["t"]) == 1)
            group = data["t"][0]
            require(group["i"] == bytes.fromhex(self.keyset))
            proofs = group["p"]
            require(isinstance(proofs, list) and 1 <= len(proofs) <= 128)
            seen = set()
            for proof in proofs:
                a, secret, sig = proof["a"], proof["s"], proof["c"]
                require(positive(a) and a & (a - 1) == 0)
                require(
                    isinstance(secret, str)
                    and 0 < len(secret) <= 512
                    and not secret.lstrip().startswith(("[", "{"))
                    and "w" not in proof
                )
                require(isinstance(sig, bytes) and len(sig) == 33 and sig[0] in (2, 3))
                seen.add(hashlib.sha256(secret.encode()).hexdigest())
            require(len(seen) == len(proofs) and sum(p["a"] for p in proofs) == amount)
            return seen
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            OverflowError,
            RecursionError,
        ):
            raise PolicyError("Invalid or mismatched Cashu bearer token") from None


def standard_token(value):
    """Restore V4 locally before the SDK binds a tender or saves change."""
    require(isinstance(value, str) and len(value) <= 8192)
    if not value.startswith(("cashub1", "CASHUB1")):
        return value
    require(value.isascii() and (value.islower() or value.isupper()))
    try:
        words = [bech32.CHARSET.index(c) for c in value[7:].lower()]
    except ValueError:
        raise PolicyError("Invalid sharing token") from None
    require(len(words) > 7 and words[0] <= 2)
    require(
        bech32.bech32_polymod(bech32.bech32_hrp_expand("cashub") + words) == 0x2BC830A3
    )
    raw = bech32.convertbits(words[1:-6], 5, 8, pad=False)
    require(raw and words[0] in (0, -len(raw) % 3))
    encoded = base64.urlsafe_b64encode(bytes(raw)).decode("ascii").rstrip("=")
    return "cashuB" + encoded + "=" * words[0]


def decode(value, prefix):
    require(isinstance(value, str) and len(value) <= 8192 and value.startswith(prefix))
    encoded = value[len(prefix) :]
    require(re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", encoded))
    raw = base64.b64decode(
        encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True
    )
    stream = io.BytesIO(raw)
    try:
        result = cbor2.CBORDecoder(stream).decode()
    except (cbor2.CBORDecodeError, ArithmeticError):
        raise PolicyError("Invalid Cashu encoding") from None
    require(not stream.read(1) and isinstance(result, dict))
    return result


def endpoint(body):
    return "/v1/decisions" if "questions" in body else "/v1/chat/completions"


def decision_body(policy, state, question_id, instructions):
    require(
        policy.unit != "sat"
        and isinstance(question_id, str)
        and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", question_id)
    )
    require(
        isinstance(instructions, str)
        and instructions.strip()
        and len(instructions) <= 500
    )
    require(
        isinstance(state, (str, dict, list))
        and state
        and (not isinstance(state, str) or state.strip())
    )
    try:
        raw = json.dumps(
            state,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        require(len(raw.encode()) <= 4096 and json.loads(raw) == state)
        instructions.encode()
    except (TypeError, ValueError, RecursionError, OverflowError):
        raise PolicyError("Invalid decision input") from None
    require(not re.search(r"(?i)cashub[A-Za-z0-9_-]{40,}", raw + instructions))
    return {
        "model": policy.model,
        "state": json.loads(raw),
        "questions": {question_id: {"type": "noul", "instructions": instructions}},
    }


def chat_body(policy, model, messages):
    require(
        model == policy.model
        and isinstance(messages, list)
        and len(messages) % 2 == 1
        and len(messages) <= 17
    )
    clean = []
    for i, m in enumerate(messages):
        role = "assistant" if i % 2 else "user"
        require(
            isinstance(m, dict) and set(m) == {"role", "content"} and m["role"] == role
        )
        text = m["content"]
        require(
            isinstance(text, str)
            and text.strip()
            and len(text) <= (6000 if i % 2 else 500)
        )
        require(not re.search(r"(?i)cashub[A-Za-z0-9_-]{40,}", text))
        clean.append({"role": role, "content": text})
    require(sum(len(m["content"]) for m in clean[:-1]) <= 6000)
    return {"model": model, "messages": clean}


def request(origin, path, *, body=None, headers=None, status=200):
    """No proxy, redirects, cookies, automatic retries or ambient credentials."""
    conn = HTTPSConnection(urlsplit(origin).netloc, timeout=120)
    try:
        payload = (
            json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        )
        conn.request(
            "POST" if payload else "GET",
            path,
            payload,
            {"Content-Type": "application/json", **(headers or {})},
        )
        reply = conn.getresponse()
        if reply.status in (408, 429) or reply.status >= 500:
            raise OSError("Service unavailable")
        require(reply.status == status)
        if status == 402:
            return reply.getheader("X-Cashu")
        declared = reply.length
        raw = reply.read(1024 * 1024 + 1)
        if declared is not None and len(raw) < declared:
            raise OSError("Incomplete reply")
        require(len(raw) <= 1024 * 1024)
        data = json.loads(raw)
        require(isinstance(data, dict))
        return data
    finally:
        conn.close()


def preflight(policy, body, amount, *, proof_count=0):
    route = "?route=" + policy.route
    terms = request(policy.gateway, "/api/terms" + route)
    policy.check_asset(terms)
    require(
        terms["route_id"] == policy.route
        and terms["model"] == policy.model
        and positive(terms["price"])
        and terms["price"] == policy.price
        and terms["preview"] is False
        and terms["paid_stub"] is False
        and type(terms["early_reply"]) is bool
    )
    if "questions" in body:
        require(
            terms.get("operation") == "decisions"
            and terms["version"] == 1
            and terms["backend"]
            == {
                "numes://deepseek/deepseek-v4.1-flash:free": "numes-structured",
                "openrouter://mistralai/mistral-small-3.2-24b-instruct": "openrouter-structured",
            }.get(policy.model, "ollama-structured")
            and terms["calibrated"] is False
            and terms["question_types"] == ["noul"]
            and terms["early_reply"] is False
        )
    else:
        require(terms.get("operation") != "decisions")
    headers = {}
    window = None
    fee = 0
    if amount > policy.price:
        offer = terms["change"]
        require(
            policy.change != "exact"
            and positive(offer["max_tender"])
            and amount <= min(policy.max_tender, offer["max_tender"])
        )
        require(re.fullmatch("[0-9a-f]{64}", offer["quote"]))
        headers["X-Clear402-Change"] = offer["quote"]
        if policy.unit == "sat":
            rate, cap = offer["input_fee_ppk"], offer["max_fee"]
            require(all(type(v) is int and 0 <= v < 2**53 for v in (rate, cap)))
            require(positive(proof_count) and not terms["early_reply"])
            fee = (rate * proof_count + 999) // 1000
            require(fee <= min(cap, policy.max_fee))
        if policy.change == "mint":
            info = request(policy.mint, "/v1/info")
            capability = info["clear_token_refresh"]
            window = capability["recovery_seconds"]
            require(
                info["mint_url"] == policy.mint
                and capability["mode"] == "on"
                and capability["path"] == "/v1/token/refresh"
                and type(capability["fee"]) is int
                and capability["fee"] == 0
                and positive(window)
            )
    challenge = request(
        policy.gateway,
        endpoint(body) + route,
        body=body,
        headers=headers,
        status=402,
    )
    require(challenge == terms["challenge"])
    quote = decode(challenge, "creqA")
    require(
        positive(quote["a"])
        and quote == {"a": policy.price, "u": policy.unit, "m": [policy.mint]}
    )
    return headers, terms["early_reply"], window, fee
