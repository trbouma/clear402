"""A disposable harness and mint. Never contact configured payment services."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from http.client import HTTPConnection
from threading import Barrier
from unittest.mock import AsyncMock

import pytest
from acorn.clear_split import ClearSplitResult
from aiohttp import web
from aiohttp.test_utils import TestServer
from clear402_agent import (
    EncryptedStore,
    FundedClient,
    FundingRequired,
    PaymentPending,
    Policy,
    PolicyError,
    ReviewRequired,
    StoreError,
    protocol,
)
from cryptography.fernet import Fernet
from test_completions import INFERENCE, MODEL
from test_service import headers, wallet

from clear402 import change, create_app
from clear402.settlement import receiver_cipher

P = Policy(
    gateway="https://gateway.example",
    model=MODEL,
    route=INFERENCE.route_id,
    mint=INFERENCE.mint,
    unit=INFERENCE.unit,
    keyset=INFERENCE.keyset,
    price=1,
    max_tender=2,
    change="mint",
)
START = headers("sponsor-proof", 2)["X-Cashu"]
CHANGE = headers("change-proof")["X-Cashu"]
FRESH = headers("replacement-proof")["X-Cashu"]
REFILL = headers("topup-proof")["X-Cashu"]


def ask(client, step="one", q="First question", **kwargs):
    return client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": q}],
        purchase_id=step,
        **kwargs,
    )


@pytest.fixture
def budget(tmp_path):
    path = tmp_path / "budget.sqlite3"
    key = Fernet.generate_key()
    EncryptedStore.create(path, key)

    def open_client(policy=P):
        return FundedClient(policy=policy, store=EncryptedStore(path, key))

    return open_client


def terms():
    return {
        "mint": P.mint,
        "unit": P.unit,
        "keyset": P.keyset,
        "price": P.price,
        "route_id": P.route,
        "model": MODEL,
        "challenge": INFERENCE.challenge(),
        "early_reply": False,
        "paid_stub": False,
        "preview": False,
        "change": {"quote": "a" * 64, "max_tender": 10},
    }


class Disposable:
    def __init__(self):
        self.terms = terms()
        self.challenge = INFERENCE.challenge()
        self.calls = []
        self.payments = {}
        self.fail = set()
        self.payment = {
            "mint": P.mint,
            "unit": P.unit,
            "keyset": P.keyset,
            "charged": 1,
            "received": 2,
            "change": 1,
            "change_token": CHANGE,
        }
        self.refreshed = {
            "mint": P.mint,
            "unit": P.unit,
            "keyset_id": P.keyset,
            "amount": 1,
            "token": FRESH,
        }
        self.status = "settled"
        self.info = {
            "mint_url": P.mint,
            "clear_token_refresh": {
                "mode": "on",
                "fee": 0,
                "recovery_seconds": 86400,
                "path": "/v1/token/refresh",
            },
        }

    def __call__(self, origin, path, *, body=None, headers=None, status=200):
        self.calls.append((origin, path, body, headers))
        if path.startswith("/api/terms"):
            return self.terms
        if path == "/v1/info":
            return self.info
        if status == 402:
            assert "Authorization" not in headers
            return self.challenge
        if path == "/api/settlement":
            assert headers == {"X-Clear402-Ticket": "c" * 64}
            return {"settlement": self.status}
        key = headers["Idempotency-Key"]
        assert self.payments.setdefault(key, self.calls[-1]) == self.calls[-1]
        kind = "refresh" if origin == P.mint else "pay"
        if kind in self.fail:
            self.fail.remove(kind)
            raise TimeoutError(START)
        if kind == "refresh":
            assert body == {"token": CHANGE} and set(headers) == {"Idempotency-Key"}
            return self.refreshed
        result = {
            "id": "chatcmpl-" + key[:32],
            "model": MODEL,
            "object": "chat.completion",
            "choices": [{"message": {"role": "assistant", "content": "Answer"}}],
        }
        if "X-Clear402-Change" in headers:
            result.update(settlement="settled", payment=self.payment)
        elif self.terms["early_reply"]:
            result.update(settlement="pending", ticket="c" * 64)
        return result


@pytest.fixture
def service(monkeypatch):
    d = Disposable()
    monkeypatch.setattr(protocol, "request", d)
    return d


def test_resume_each_remote_effect_and_refill(budget, service, tmp_path, caplog):
    c = budget()
    c.fund(START, amount=2)
    service.fail = {"pay", "refresh"}
    with pytest.raises(PaymentPending) as err:
        ask(c)
    assert err.value.__context__ is None
    assert c.pending_purchase_id == "one" and c.remaining_credits == 0
    with pytest.raises(PaymentPending):
        ask(budget(), "two")
    with pytest.raises(PolicyError):
        c.fund(REFILL, amount=1)
    with pytest.raises(PolicyError):
        ask(c, q="changed")
    with pytest.raises(PaymentPending):
        budget().resume("one")
    assert len(service.payments) == 2
    answer = budget().resume("one")
    assert answer.choices[0].message.content == "Answer"
    assert c.remaining_credits == 1 and c.pending_purchase_id is None
    calls = len(service.calls)
    assert ask(c) == answer and len(service.calls) == calls
    with pytest.raises(PolicyError):
        ask(c, q="not the same")
    second = ask(c, "two", "Second question")
    assert second.id != answer.id and c.remaining_credits == 0
    assert service.calls[-1][-1]["Authorization"] == "Bearer " + FRESH
    assert "X-Clear402-Change" not in service.calls[-1][-1]
    calls = len(service.calls)
    with pytest.raises(FundingRequired):
        ask(c, "three")
    assert len(service.calls) == calls
    with pytest.raises(PolicyError):
        c.fund(CHANGE, amount=1)
    c.fund(REFILL, amount=1)
    assert ask(c, "three").charged == 1 and not c.remaining_credits
    assert len(service.payments) == 4
    for secret in (START, FRESH, CHANGE, REFILL, *service.payments, "First question"):
        assert secret not in repr(answer) + str(err.value) + caplog.text
        assert secret.encode() not in (tmp_path / "budget.sqlite3").read_bytes()


def test_exact_pending_ticket_and_direct_change(budget, service):
    p = replace(P, change="direct")
    c = budget(p)
    c.fund(START, amount=2)
    ask(c)
    assert not any(x[0] == P.mint for x in service.calls)
    service.terms["early_reply"] = True
    service.status = "pending"
    with pytest.raises(PaymentPending):
        ask(c, "two")
    assert service.calls[-2][-1]["Authorization"] == "Bearer " + CHANGE
    service.status = "settled"
    assert budget(p).resume("two").charged == 1
    assert len(service.payments) == 2 and c.remaining_credits == 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("mint", "https://other.example"),
        ("model", "wrong"),
        ("keyset", "00"),
        ("price", 2),
        ("price", True),
        ("unit", "sat"),
        ("change", None),
        ("preview", True),
        ("change", {"max_tender": 1, "quote": "a" * 64}),
        ("paid_stub", True),
    ],
)
def test_preflight(budget, service, field, value):
    c = budget()
    c.fund(START, amount=2)
    service.terms[field] = value
    with pytest.raises(PolicyError):
        ask(c)
    assert c.remaining_credits == 2 and not service.payments


def test_bad_challenge_fee_and_unsupported_request(budget, service):
    c = budget()
    c.fund(START, amount=2)
    with pytest.raises(PolicyError):
        ask(c, stream=True)
    with pytest.raises(PolicyError):
        ask(c, n=2)
    assert not service.calls
    service.info["clear_token_refresh"]["fee"] = 1
    with pytest.raises(PolicyError):
        ask(c)
    service.info["clear_token_refresh"]["fee"] = 0
    service.challenge = service.terms["challenge"] = replace(
        INFERENCE, price=2
    ).challenge()
    with pytest.raises(PolicyError):
        ask(c)
    assert not service.payments


@pytest.mark.parametrize(
    "bad",
    [
        "invalid",
        "cashuB!",
        headers(amount=4)["X-Cashu"],
        headers(m="https://wrong.example")["X-Cashu"],
        headers(u="sat")["X-Cashu"],
        headers(keyset="01" + "ff" * 32)["X-Cashu"],
        headers(" [condition]")["X-Cashu"],
    ],
)
def test_invalid_funding(budget, bad):
    c = budget()
    with pytest.raises(PolicyError):
        c.fund(bad, amount=1)
    assert c.remaining_credits == 0


def test_policy_and_storage_binding(budget, tmp_path):
    with pytest.raises(PolicyError):
        replace(P, gateway="http://gateway.example")
    with pytest.raises(PolicyError):
        replace(P, mint="https://other.example@mint.example")
    c = budget(replace(P, change="exact"))
    with pytest.raises(PolicyError):
        c.fund(START, amount=2)
    with pytest.raises(PolicyError):
        budget()
    with pytest.raises(StoreError):
        FundedClient(
            policy=P,
            store=EncryptedStore(tmp_path / "budget.sqlite3", Fernet.generate_key()),
        )
    with pytest.raises(FileExistsError):
        EncryptedStore.create(tmp_path / "budget.sqlite3", Fernet.generate_key())


@pytest.mark.parametrize("where", ["payment", "refresh", "ticket", "expiry"])
def test_inconsistent_response_blocks_further_spending(
    budget, service, where, monkeypatch
):
    c = budget()
    if where == "ticket":
        c.fund(FRESH, amount=1)
        service.terms["early_reply"] = True
        service.status = "review"
    else:
        c.fund(START, amount=2)
        if where == "payment":
            service.payment["charged"] = 0
        elif where == "expiry":
            service.fail.add("refresh")
            with pytest.raises(PaymentPending):
                ask(c)
            monkeypatch.setattr("clear402_agent.client.time.time", lambda: 10**11)
        else:
            service.refreshed["token"] = CHANGE
    with pytest.raises(ReviewRequired):
        ask(c)
    calls = len(service.calls)
    with pytest.raises(ReviewRequired):
        budget().resume("one")
    assert len(service.calls) == calls and c.remaining_credits == 0


@pytest.mark.parametrize("same_id", [False, True])
def test_worker_race(budget, service, same_id):
    budget().fund(FRESH, amount=1)
    gate = Barrier(2)

    def run(step):
        c = budget()
        gate.wait(timeout=5)
        try:
            return ask(c, step)
        except (PaymentPending, FundingRequired):
            return None

    with ThreadPoolExecutor(2) as workers:
        a, b = workers.map(run, ["one", "one" if same_id else "two"])
    assert len(service.payments) == 1
    assert (a == b and a is not None) if same_id else ((a is None) != (b is None))
    assert sum(bool(h and "Authorization" in h) for *_, h in service.calls) == 1


@pytest.mark.asyncio
async def test_real_gateway(budget, monkeypatch, tmp_path):
    w = wallet()
    w.pubkey_hex = "a" * 64
    w.accept_clear_payment_with_change.return_value = ClearSplitResult(
        P.mint, P.unit, P.keyset, 2, 1, 1, "proof", "history", CHANGE
    )
    monkeypatch.setattr("clear402.unspent", AsyncMock(return_value=True))
    monkeypatch.setattr(change, "eligible", AsyncMock(return_value=True))
    infer = AsyncMock(return_value="Hello back")
    app = create_app(
        INFERENCE,
        w,
        tmp_path / "gateway",
        routes={INFERENCE: MODEL},
        infer=infer,
        change_secret="test-secret",
        change_limits=P.route + "=10",
        cipher=receiver_cipher("test-secret"),
    )
    mint = web.Application()

    async def info(request):
        return web.json_response(Disposable().info)

    async def refresh(request):
        assert await request.json() == {"token": CHANGE}
        assert "Authorization" not in request.headers
        return web.json_response(Disposable().refreshed)

    mint.router.add_get("/v1/info", info)
    mint.router.add_post("/v1/token/refresh", refresh)
    async with TestServer(app) as gateway, TestServer(mint) as issuer:
        ports = {"gateway.example": gateway.port, "mint.example": issuer.port}
        monkeypatch.setattr(
            protocol,
            "HTTPSConnection",
            lambda host, timeout: HTTPConnection(
                "127.0.0.1", ports[host], timeout=timeout
            ),
        )
        c = budget()
        c.fund(START, amount=2)
        first = await asyncio.to_thread(ask, c)
        assert first.choices[0].message.content == "Hello back"
        assert await asyncio.to_thread(ask, c) == first
        second = await asyncio.to_thread(ask, c, "two", "What next?")
        assert first.id != second.id and c.remaining_credits == 0
        assert (
            infer.await_count == 2
            and w.accept_clear_payment_with_change.await_count == 1
        )
        assert FRESH in str(w.stage_pasted_clear_token.call_args)


def test_remainder_below_price_can_be_returned(tmp_path, service):
    policy = replace(P, price=3, max_tender=4, change="direct")
    store = EncryptedStore.create(tmp_path / "budget.sqlite3", Fernet.generate_key())
    client = FundedClient(policy=policy, store=store)
    service.terms["price"] = 3
    service.challenge = service.terms["challenge"] = replace(
        INFERENCE, price=3
    ).challenge()
    service.payment.update(received=4, charged=3)
    client.fund(headers(amount=4)["X-Cashu"], amount=4)
    assert ask(client).charged == 3
    calls = len(service.calls)
    with pytest.raises(FundingRequired):
        ask(client, "two")
    assert len(service.calls) == calls and client.remaining_credits == 1
    assert store.release("send-back") == CHANGE
    assert client.remaining_credits == 0
    client.fund(headers("other", 4)["X-Cashu"], amount=4)
    assert store.release("send-back") == CHANGE
    assert client.remaining_credits == 4


def test_crash_before_local_commit(budget, service, monkeypatch):
    c = budget()
    c.fund(START, amount=2)
    original = protocol.request

    class Crash(BaseException):
        pass

    for phase in ("gateway", "mint"):

        def crash(origin, path, phase=phase, **kwargs):
            result = original(origin, path, **kwargs)
            if origin == ("https://" + phase + ".example") and "Idempotency-Key" in (
                kwargs.get("headers") or {}
            ):
                raise Crash
            return result

        monkeypatch.setattr(protocol, "request", crash)
        with pytest.raises(Crash):
            ask(budget())
    monkeypatch.setattr(protocol, "request", original)
    assert budget().resume("one").charged == 1
    assert c.remaining_credits == 1 and len(service.payments) == 2


def test_no_redirect_or_retry(monkeypatch):
    from unittest.mock import MagicMock

    connection = MagicMock()
    connection.return_value.getresponse.return_value.status = 307
    monkeypatch.setattr(protocol, "HTTPSConnection", connection)
    with pytest.raises(PolicyError):
        protocol.request(
            P.gateway,
            "/v1/chat/completions",
            body={"model": MODEL},
            headers={"Authorization": "Bearer " + START},
        )
    connection.assert_called_once()
    connection.return_value.request.assert_called_once()


def test_bech32m_funding_and_change(budget, service):
    from acorn.token_codec import cashub_to_bech32m

    c = budget(replace(P, change="direct"))
    shared = cashub_to_bech32m(START)
    with pytest.raises(PolicyError):
        c.fund(shared[:-1], amount=2)
    assert c.remaining_credits == 0 and not service.calls
    service.payment["change_token"] = cashub_to_bech32m(CHANGE)
    c.fund(shared.upper(), amount=2)
    assert ask(c).charged == 1
    assert service.calls[-1][-1]["Authorization"] == "Bearer " + START
    assert c.remaining_credits == 1
    assert P.proofs(cashub_to_bech32m(CHANGE), 1) == P.proofs(CHANGE, 1)
    assert ask(c, "two").charged == 1
    assert service.calls[-1][-1]["Authorization"] == "Bearer " + CHANGE
