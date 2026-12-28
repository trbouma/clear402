"""Disposable Cashu sat purchases through the API and Python SDK."""

import asyncio
import json
from dataclasses import replace
from http.client import HTTPConnection
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from acorn.cash_split import CashSplitResult
from aiohttp.test_utils import TestClient, TestServer
from clear402_agent import (
    EncryptedStore,
    FundedClient,
    FundingRequired,
    PaymentPending,
    PolicyError,
    ReviewRequired,
    protocol,
)
from cryptography.fernet import Fernet
from test_agent_sdk import Disposable, P, ask
from test_completions import CHAT, MODEL, PATH
from test_service import headers, policy, wallet

from clear402 import cash, change, create_app
from clear402.lightning import MINT
from clear402.settlement import receiver_cipher

KEYSET = "01" + "23" * 32
CONFIG = {
    "routes": {"cash-test": MODEL},
    "keyset": KEYSET,
    "max_tender": 100,
    "max_fee": 2,
    "input_fee_ppk": 100,
}
ROUTE = PATH + "?route=cash-test"
CLEAR = replace(policy, route_id="regular")
SAT = replace(
    P,
    route="cash-test",
    mint=MINT,
    unit="sat",
    keyset=KEYSET,
    price=21,
    max_tender=100,
    max_fee=1,
    change="direct",
)


def cash_token(total, tag="input", amounts=None):
    amounts = amounts or [1 << i for i in range(total.bit_length()) if total & (1 << i)]
    proofs = [
        {"s": f"{tag}-{i}", "a": a, "c": b"\x02" + b"z" * 32}
        for i, a in enumerate(amounts)
    ]
    return headers(m=MINT, u="sat", t=[{"i": bytes.fromhex(KEYSET), "p": proofs}])[
        "X-Cashu"
    ]


@pytest.fixture
def budget(tmp_path):
    key = Fernet.generate_key()
    path = tmp_path / "budget"
    EncryptedStore.create(path, key)

    def reopen(offer=P):
        return FundedClient(policy=offer, store=EncryptedStore(path, key))

    return reopen


@pytest.fixture
def service(tmp_path, monkeypatch):
    receiver = wallet()
    receiver.pubkey_hex = "a" * 64
    infer = AsyncMock(return_value="Hello back")
    eligible = AsyncMock(return_value=True)
    monkeypatch.setattr(change, "eligible", eligible)
    monkeypatch.setattr("clear402.unspent", AsyncMock(return_value=True))
    db = tmp_path / "receipts"

    def start(config=CONFIG):
        return TestServer(
            create_app(
                CLEAR,
                receiver,
                db,
                routes={CLEAR: MODEL},
                infer=infer,
                early=True,
                cipher=receiver_cipher("test"),
                change_secret="test",
                change_limits="regular=10",
                cashu_sats=json.dumps(config) if config else "",
            )
        )

    return SimpleNamespace(
        start=start, w=receiver, infer=infer, eligible=eligible, db=db
    )


async def quote(client):
    r = await client.get("/api/terms?route=cash-test")
    assert r.status == 200
    terms = await r.json()
    assert terms["unit"] == "sat" and terms["price"] == 21
    assert not terms["early_reply"] and "prepay_max" not in terms
    assert terms["change"]["input_fee_ppk"] == 100 and terms["change"]["max_fee"] == 2
    return {
        "X-Clear402-Change": terms["change"]["quote"],
        "Idempotency-Key": "a" * 64,
        "Authorization": "Bearer " + cash_token(100),
    }


@pytest.mark.asyncio
async def test_isolated_discovery(service):
    async with TestClient(service.start(None)) as c:
        before = await (await c.get("/api/terms")).json()
        assert (await c.post(ROUTE, json=CHAT)).status == 400
    async with TestClient(service.start()) as c:
        assert (await (await c.get("/api/terms")).json()) == before
        models = await (await c.get("/v1/models")).json()
        original, sat = models["data"][0]["clear402"]
        assert sat["route_id"] == "cash-test" and original["unit"] == CLEAR.unit
        r = await c.post(PATH, json=CHAT)
        assert r.status == 402 and r.headers["X-Cashu"] == CLEAR.challenge()
        r = await c.post(ROUTE, json=CHAT)
        assert r.status == 402 and protocol.decode(r.headers["X-Cashu"], "creqA") == {
            "u": "sat",
            "a": 21,
            "m": [MINT],
        }
        assert (
            await c.post("/api/chat?route=cash-test", json={"message": "Hi"})
        ).status == 400
        assert (
            await c.post(ROUTE, json=CHAT, headers={"X-Cashu": cash_token(21)})
        ).status == 409
        service.w.stage_pasted_clear_token.assert_not_called()
        service.infer.assert_not_called()


@pytest.mark.asyncio
async def test_guards(service):
    async with TestClient(service.start()) as c:
        h = await quote(c)
        for token in [
            cash_token(21),
            cash_token(22),
            cash_token(101),
            cash_token(27, amounts=[27]),
            cash_token(32, amounts=[1] * 32),
            headers()["X-Cashu"],
        ]:
            r = await c.post(
                ROUTE, json=CHAT, headers={**h, "Authorization": "Bearer " + token}
            )
            assert r.status == 400
        assert (
            await c.post(ROUTE, json=CHAT, headers={**h, "X-Clear402-Change": "b" * 64})
        ).status == 409
        service.eligible.return_value = False
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 503
        service.infer.assert_not_called()
        service.w.accept_cash_payment_with_change.assert_not_called()


def result(total):
    return CashSplitResult(
        MINT,
        "sat",
        KEYSET,
        total,
        21,
        1,
        total - 22,
        (str(total),),
        "history",
        cash_token(total - 22, str(total)),
    )


@pytest.mark.asyncio
async def test_api_replay_and_conflict(service, monkeypatch):
    service.w.accept_cash_payment_with_change.return_value = result(100)
    async with TestClient(service.start()) as c:
        h = await quote(c)
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        data = await r.json()
        assert data["payment"] == {
            "mint": MINT,
            "unit": "sat",
            "keyset": KEYSET,
            "received": 100,
            "charged": 21,
            "fee": 1,
            "change": 78,
            "change_token": result(100).change_token,
        }
        assert data["settlement"] == "settled" and "ticket" not in data
        assert (
            service.w.accept_cash_payment_with_change.call_args.kwargs["max_fee"] == 1
        )
        assert (
            await c.post(ROUTE, json=CHAT, headers={**h, "Idempotency-Key": "c" * 64})
        ).status == 409
        assert (
            await c.post(
                ROUTE,
                json=CHAT,
                headers={**h, "Authorization": "Bearer " + cash_token(64)},
            )
        ).status == 409
        service.w.stage_pasted_clear_token.assert_not_called()
    monkeypatch.setattr(change.CashSplitJournal, "status", lambda *args: "complete")
    async with TestClient(service.start()) as c:
        assert (await (await c.post(ROUTE, json=CHAT, headers=h)).json())[
            "payment"
        ] == data["payment"]
    assert service.infer.await_count == 1
    assert result(100).change_token.encode() not in service.db.read_bytes()


@pytest.mark.asyncio
async def test_sdk_lost_reply_and_spend_change(service, budget, monkeypatch):
    service.w.accept_cash_payment_with_change.side_effect = [
        result(100),
        result(100),
        result(78),
        result(56),
        result(34),
    ]
    monkeypatch.setattr(change.CashSplitJournal, "status", lambda *args: "complete")
    async with service.start() as server:
        monkeypatch.setattr(
            protocol,
            "HTTPSConnection",
            lambda host, timeout: HTTPConnection(
                "127.0.0.1", server.port, timeout=timeout
            ),
        )
        original = protocol.request

        def lose(*args, **kwargs):
            data = original(*args, **kwargs)
            if isinstance(data, dict) and "payment" in data:
                raise TimeoutError
            return data

        c = budget(SAT)
        c.fund(cash_token(100), amount=100)
        monkeypatch.setattr(protocol, "request", lose)
        with pytest.raises(PaymentPending):
            await asyncio.to_thread(ask, c)
        assert c.remaining_amount == 0 and c.pending_purchase_id == "one"
        monkeypatch.setattr(protocol, "request", original)
        c = budget(SAT)
        paid = await asyncio.to_thread(c.resume, "one")
        assert paid.fee == 1 and paid.charged == 21 and c.remaining_amount == 78
        assert await asyncio.to_thread(ask, c) == paid
        await asyncio.to_thread(ask, c, "two")
        assert c.remaining_amount == 56 and service.infer.await_count == 2
        assert (
            service.w.accept_cash_payment_with_change.call_args.args[2]
            == result(100).change_token
        )

        for step, remaining in (("three", 34), ("four", 12)):
            c = budget(SAT)
            paid = await asyncio.to_thread(ask, c, step)
            assert paid.fee == 1 and c.remaining_amount == remaining
        with pytest.raises(FundingRequired):
            await asyncio.to_thread(ask, c, "five")
        assert service.infer.await_count == 4
        assert c._store.release("reclaim") == result(34).change_token
        assert c.remaining_amount == 0


@pytest.mark.parametrize(
    "bad",
    [
        {"max_fee": True},
        {"input_fee_ppk": -1},
        {"max_tender": 22},
        {"routes": {"regular": MODEL}},
        {"routes": {"sat": "unknown"}},
        {"keyset": "ab"},
    ],
)
def test_bad_config(bad):
    with pytest.raises(ValueError):
        cash.offers({CLEAR: MODEL}, json.dumps(CONFIG | bad))


def test_credit_only_model():
    with pytest.raises(ValueError):
        cash.offers({replace(CLEAR, lightning_sats=None): MODEL}, json.dumps(CONFIG))


@pytest.fixture
def remote(monkeypatch):
    fake = Disposable()
    p = next(iter(cash.offers({CLEAR: MODEL}, json.dumps(CONFIG))[0]))
    fake.terms.update(
        mint=MINT,
        keyset=KEYSET,
        unit="sat",
        price=21,
        route_id=SAT.route,
        challenge=p.challenge(),
    )
    fake.challenge = p.challenge()
    fake.terms["change"].update(max_tender=100, max_fee=2, input_fee_ppk=100)
    fake.payment.update(
        mint=MINT,
        unit="sat",
        keyset=KEYSET,
        received=100,
        charged=21,
        fee=1,
        change=78,
        change_token=cash_token(78, "new"),
    )
    monkeypatch.setattr(protocol, "request", fake)
    return fake


@pytest.mark.parametrize("amount,exc", [(22, FundingRequired), (100, PolicyError)])
def test_no_tender_when_insufficient_or_over_fee(budget, remote, amount, exc):
    c = budget(SAT)
    c.fund(cash_token(amount), amount=amount)
    if amount == 100:
        remote.terms["change"]["input_fee_ppk"] = 500
    with pytest.raises(exc):
        ask(c)
    assert not remote.payments and c.remaining_amount == amount


@pytest.mark.parametrize(
    "field,value",
    [("fee", True), ("fee", 2), ("change", 79), ("change_token", cash_token(79))],
)
def test_inconsistent_receipt_freezes_budget(budget, remote, field, value):
    c = budget(SAT)
    c.fund(cash_token(100), amount=100)
    remote.payment[field] = value
    with pytest.raises(ReviewRequired):
        ask(c)
    assert c.remaining_amount == 0 and c.pending_purchase_id == "one"


def test_legacy_policy(budget):
    c = budget()
    with c._store.transaction() as state:
        del state["policy"]["max_fee"]
    assert budget().remaining_credits == 0


@pytest.mark.parametrize("mode", ["exact", "mint"])
def test_sat_policy_requires_direct_change(mode):
    with pytest.raises(PolicyError):
        replace(SAT, change=mode)


@pytest.mark.asyncio
async def test_mismatched_acorn_receipt_is_never_released(service):
    service.w.accept_cash_payment_with_change.return_value = replace(result(100), fee=2)
    async with TestClient(service.start()) as c:
        h = await quote(c)
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 503
        text = await r.text()
        assert "Hello back" not in text and "cashuB" not in text


@pytest.mark.asyncio
async def test_actual_mint_rate_check(monkeypatch):
    from aiohttp import web

    p = next(iter(cash.offers({CLEAR: MODEL}, json.dumps(CONFIG))[0]))
    meta = {"id": KEYSET, "unit": "sat", "active": True, "input_fee_ppk": 100}
    app = web.Application()

    async def info(request):
        return web.json_response({"nuts": {"9": {"supported": True}}})

    async def keys(request):
        return web.json_response({"keysets": [meta]})

    app.router.add_get("/v1/info", info)
    app.router.add_get("/v1/keysets", keys)
    async with TestServer(app) as server:
        monkeypatch.setattr(cash, "MINT", str(server.make_url("/")).rstrip("/"))
        p = replace(p, mint=cash.MINT)
        assert await change.eligible(p)
        for rate in (0, 101, True, None):
            meta["input_fee_ppk"] = rate
            assert not await change.eligible(p)


@pytest.mark.asyncio
async def test_batch_sats_aggregate_fee(service):
    # Twelve proofs at 100 ppk cost two sats. Apply one aggregate rounding.
    first = cash_token(48, "first", [8] * 6)
    second = cash_token(24, "second", [4] * 6)
    split = service.w.accept_cash_payment_with_change
    split.return_value = CashSplitResult(
        MINT,
        "sat",
        KEYSET,
        72,
        21,
        2,
        49,
        ("72",),
        "history",
        cash_token(49, "returned"),
    )
    async with TestClient(service.start()) as c:
        h = await quote(c)
        del h["Authorization"]
        for field in (
            first + "," + cash_token(64, "over"),
            first + "," + cash_token(16, "fee", [1] * 16),
            first + "," + headers("wrong")["X-Cashu"],
            cash_token(20, "short") + "," + cash_token(2, "small"),
        ):
            assert (
                await c.post(ROUTE, json=CHAT, headers={**h, "X-Cashu": field})
            ).status == 400
        service.infer.assert_not_called()
        split.assert_not_called()
        r = await c.post(
            ROUTE,
            json=CHAT,
            headers={**h, "X-Cashu": f"{first},{second},{first},{second}"},
        )
        assert r.status == 200
        payment = (await r.json())["payment"]
        assert (
            payment["received"],
            payment["charged"],
            payment["fee"],
            payment["change"],
        ) == (72, 21, 2, 49)
        assert payment["change_token"] == split.return_value.change_token
        split.assert_awaited_once()
        assert split.await_args.kwargs["max_fee"] == 2


@pytest.mark.asyncio
async def test_shared_sats_keep_mint_fee(service):
    from acorn.token_codec import cashub_to_bech32m

    service.w.accept_cash_payment_with_change.return_value = result(100)
    async with TestClient(service.start()) as c:
        h = await quote(c)
        h["Authorization"] = "Bearer " + cashub_to_bech32m(cash_token(100))
        h["X-Clear-Token-Format"] = "bech32m"
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200
        payment = (await r.json())["payment"]
        assert (payment["charged"], payment["fee"], payment["change"]) == (21, 1, 78)
        assert payment["change_token"] == cashub_to_bech32m(result(100).change_token)
        service.w.accept_cash_payment_with_change.assert_awaited_once()
