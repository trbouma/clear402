"""No live credits or provider access. Exercise the production payment handlers."""

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from test_service import headers, wallet

from clear402 import Policy, change, create_app, hosted
from clear402 import metered as m
from clear402.settlement import receiver_cipher

pytestmark = pytest.mark.asyncio
MODEL = m.MODEL.partition("://")[2]
POLICY = Policy(m.MINT, m.UNIT, m.KEYSET, route_id=m.SOURCE, lightning_sats=None)
PATH = "/v1/chat/completions?route=" + m.ROUTE
CANCEL = "/v1/payments/cancel?route=" + m.ROUTE
BODY = {
    "model": m.MODEL,
    "messages": [{"role": "user", "content": "Review"}],
    "max_charge": 10,
}
RATES = "1000,4000,2000"
KEY = "Idempotency-Key"


def token(amount, secret="input"):
    return headers(secret, amount, m.KEYSET, m=m.MINT, u=m.UNIT)["X-Cashu"]


@pytest.fixture
def case(tmp_path, monkeypatch):
    db = tmp_path / "receipts"
    w = wallet()
    w.pubkey_hex = "a" * 64
    w.accept_pending_clear_receipt.return_value.update(
        mint=m.MINT, unit=m.UNIT, amount=8
    )
    split = w.accept_clear_payment_with_change
    split.return_value = SimpleNamespace(
        mint=m.MINT,
        unit=m.UNIT,
        keyset=m.KEYSET,
        received=100,
        charged=8,
        change=92,
        proof_event_id="evt",
        change_token=token(92, "remainder"),
    )
    response = {
        "model": MODEL,
        "choices": [
            {
                "message": {"role": "assistant", "content": "Reviewed"},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 2000,
            "completion_tokens": 1500,
            "total_tokens": 3500,
        },
    }
    infer = AsyncMock(return_value=response)
    unspent = AsyncMock(return_value=True)
    monkeypatch.setattr("clear402.unspent", unspent)
    monkeypatch.setattr(change, "eligible", AsyncMock(return_value=True))
    monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
    monkeypatch.setenv("CLEAR402_NUMES_BTC_API_KEY", "test-only")
    monkeypatch.setenv("CLEAR402_NUMES_BTC_MAX_TOKENS", "2048")
    monkeypatch.setattr(hosted, "metered_btc", infer)

    def start(
        rates=RATES,
        policy=POLICY,
        limit=1000,
        *,
        coding_overhead="",
        coding_rates="",
        metered_sheet=(),
        active_default=False,
    ):
        default = replace(policy, route_id="active") if active_default else policy
        routes = {policy: m.MODEL}
        if active_default:
            routes[default] = "gemma3:1b"
        return TestClient(
            TestServer(
                create_app(
                    default,
                    w,
                    db,
                    routes=routes,
                    cipher=receiver_cipher("test"),
                    early=True,
                    change_secret="test",
                    change_limits=f"{m.SOURCE}={limit}",
                    metered_rates=rates,
                    metered_sheet=metered_sheet,
                    metered_coding_overhead=coding_overhead,
                    metered_coding_rates=coding_rates,
                )
            )
        )

    return SimpleNamespace(
        start=start,
        db=db,
        w=w,
        split=split,
        response=response,
        infer=infer,
        unspent=unspent,
    )


async def tender(c, body=BODY, amount=100):
    r = await c.post(PATH, json=body)
    assert r.status == 402 and r.headers["Cache-Control"] == "no-store"
    q = await r.json()
    return {m.QUOTE: q["quote"], KEY: "b" * 64, "X-Cashu": token(amount)}, q["terms"]


async def test_opt_in_and_fixed_discovery(case):
    async with case.start("") as c:
        fixed = await (await c.get("/v1/models")).json()
        assert (await (await c.get("/v1/models?operation=metered")).json())[
            "data"
        ] == []
        assert (await c.post(PATH, json=BODY)).status == 400
    with closing(sqlite3.connect(case.db)) as db:
        assert not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='metered_receipts'"
        ).fetchall()
    async with case.start() as c:
        assert await (await c.get("/v1/models")).json() == fixed
        (offer,) = (await (await c.get("/v1/models?operation=metered")).json())["data"]
        services = (await (await c.get("/info")).json())["services"]
        assert services["metered"]["catalogue"] == "/v1/models?operation=metered"
        assert "metered-coding" not in services
        assert "Metered text" in await (await c.get("/services")).text()
        assert offer["route_id"] == m.ROUTE and offer["input_per_million"] == 1000
        assert "price" not in offer
        r = await c.post(
            "/v1/chat/completions?route=" + m.SOURCE,
            json={k: v for k, v in BODY.items() if k != "max_charge"},
        )
        assert r.status == 402 and r.headers["X-Cashu"] == POLICY.challenge()
    for bad in ["1,0,0", "-1,2,3", "1000,4000", "0,1,1", "1,1,99999999"]:
        with pytest.raises(ValueError):
            case.start(bad)
    with pytest.raises(ValueError):
        case.start(policy=replace(POLICY, keyset="01" + "bb" * 32))


async def test_split_recovery_and_repricing(case):
    async with case.start() as c:
        h, terms = await tender(c)
        assert 1500 <= terms["max_tokens"] < 2048
        case.split.side_effect = TimeoutError
        assert (await c.post(PATH, json=BODY, headers=h)).status == 503
        assert (await c.post(CANCEL, headers=h)).status == 409
        assert (
            await c.post(PATH, json=dict(BODY, max_charge=11), headers=h)
        ).status == 409
        assert (
            await c.post(PATH, json=BODY, headers={**h, KEY: "c" * 64})
        ).status == 409
        with closing(sqlite3.connect(case.db)) as db:
            assert db.execute("SELECT charged FROM metered_receipts").fetchone() == (8,)
            assert db.execute("SELECT answer FROM pending_answers").fetchone() == (
                "Reviewed",
            )
    case.split.side_effect = None
    case.unspent.return_value = False
    async with case.start("2000,8000,2000", limit=50) as c:
        responses = await asyncio.gather(
            *(c.post(PATH, json=BODY, headers=h) for _ in range(2))
        )
        assert all(
            r.status == 200 and r.headers["Cache-Control"] == "no-store"
            for r in responses
        )
        receipt = await responses[0].json()
        assert receipt == await responses[1].json()
        assert (
            receipt["metering"] == terms and receipt["usage"] == case.response["usage"]
        )
        assert receipt["payment"]["charged"] == 8 and receipt["payment"]["change"] == 92
        assert receipt["payment"]["change_token"] == token(92, "remainder")
        assert case.split.await_args.kwargs["max_tender"] == 1000
    case.infer.assert_awaited_once()
    case.unspent.assert_awaited_once()


async def test_exact_restart(case):
    body = dict(BODY, max_charge=8)
    case.response["usage"] = {"prompt_tokens": 2000, "completion_tokens": 1400}
    case.w.accept_pending_clear_receipt.side_effect = TimeoutError
    async with case.start() as c:
        h, _ = await tender(c, body, 8)
        assert (await c.post(PATH, json=body, headers=h)).status == 503
        assert (await c.post(CANCEL, headers=h)).status == 409
    case.w.accept_pending_clear_receipt.side_effect = None
    case.unspent.return_value = False
    async with case.start() as c:
        for _ in range(2):
            r = await c.post(PATH, json=body, headers=h)
            assert r.status == 200
            payment = (await r.json())["payment"]
            assert (
                payment["charged"] == 8
                and payment["change"] == 0
                and "change_token" not in payment
            )
    case.w.stage_pasted_clear_token.assert_awaited_once()
    case.infer.assert_awaited_once()
    case.split.assert_not_awaited()


@pytest.mark.parametrize(
    "usage",
    [
        None,
        {},
        {"prompt_tokens": True, "completion_tokens": 1},
        {"prompt_tokens": 1, "completion_tokens": 1.5},
        {"prompt_tokens": 1, "completion_tokens": 0},
        {"prompt_tokens": 3000, "completion_tokens": 1},
        {"prompt_tokens": 1, "completion_tokens": 2048},
        {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 42},
    ],
)
async def test_usage_failure_and_verified_cancellation(case, usage):
    case.response["usage"] = usage
    async with case.start() as c:
        h, _ = await tender(c)
        assert (await c.post(PATH, json=BODY, headers=h)).status == 502
        case.unspent.return_value = False
        assert (await c.post(CANCEL, headers=h)).status == 409
        case.unspent.return_value = True
        assert (await (await c.post(CANCEL, headers=h)).json())["charged"] == 0
        assert (await c.post(PATH, json=BODY, headers=h)).status == 409
    case.infer.assert_awaited_once()
    case.split.assert_not_awaited()
    case.w.stage_pasted_clear_token.assert_not_awaited()


async def test_bind_quote_and_reject_stale_or_unsafe_purchase(case, monkeypatch):
    async with case.start() as c:
        for cap in (1, 0, True, 1001, 1.5):
            assert (await c.post(PATH, json=dict(BODY, max_charge=cap))).status == 400
        h, terms = await tender(c)
        for body in [
            dict(BODY, max_charge=12),
            dict(BODY, messages=[{"role": "user", "content": "New"}]),
        ]:
            assert (await c.post(PATH, json=body, headers=h)).status == 409
        for value in [
            token(9),
            token(100) + "," + token(100),
            headers("wrong")["X-Cashu"],
        ]:
            assert (
                await c.post(PATH, json=BODY, headers={**h, "X-Cashu": value})
            ).status == 400
        assert (
            await c.post(PATH, json=BODY, headers={**h, "X-Cashu": token(1001)})
        ).status == 409
    async with case.start("1100,4000,2000") as c:
        assert (await c.post(PATH, json=BODY, headers=h)).status == 409
    async with case.start() as c:
        monkeypatch.setattr(
            m, "time", SimpleNamespace(time=lambda: terms["expires_at"])
        )
        assert (await c.post(PATH, json=BODY, headers=h)).status == 409
    case.infer.assert_not_awaited()


async def test_real_adapter_against_disposable_btc_server(case, monkeypatch):
    from clear402 import hosted

    async def key(request):
        return web.json_response(
            {
                "data": {
                    "billing_currency": "BTC",
                    "disabled": False,
                    "is_management_key": False,
                }
            }
        )

    calls = []

    async def chat(request):
        assert request.headers["Authorization"] == "Bearer test-only"
        assert "X-Cashu" not in request.headers and m.QUOTE not in request.headers
        calls.append(await request.json())
        return web.json_response(case.response)

    app = web.Application()
    app.router.add_get("/key", key)
    app.router.add_post("/chat/completions", chat)
    monkeypatch.setattr(hosted, "metered_btc", real_btc)
    async with TestServer(app) as server, case.start() as c:
        monkeypatch.setitem(
            hosted.APIS, "numes-btc", str(server.make_url("/")).rstrip("/")
        )
        h, terms = await tender(c)
        assert (await c.post(PATH, json=BODY, headers=h)).status == 200
        assert calls == [
            {
                "model": MODEL,
                "messages": m.conversation.messages("Review", []),
                "max_tokens": terms["max_tokens"],
                "stream": False,
            }
        ]


real_btc = hosted.metered_btc


async def test_cross_worker_cancel_during_inference(case):
    async with case.start() as a, case.start() as b:
        h, _ = await tender(a)

        async def cancel(*args):
            assert (await b.post(CANCEL, headers=h)).status == 200
            return case.response

        case.infer.side_effect = cancel
        assert (await a.post(PATH, json=BODY, headers=h)).status == 409
        case.split.assert_not_awaited()
        case.w.stage_pasted_clear_token.assert_not_awaited()


async def test_cap_equals_tender_with_change_and_concurrent_retry(case):
    hbody = dict(BODY, max_charge=10)
    case.split.return_value = replace_split = SimpleNamespace(
        **vars(case.split.return_value)
    )
    replace_split.received = 10
    replace_split.change = 2
    replace_split.change_token = token(2, "back")
    async with case.start() as c:
        h, _ = await tender(c, hbody, 10)
        rs = await asyncio.gather(
            *(c.post(PATH, json=hbody, headers=h) for _ in range(2))
        )
        for r in rs:
            assert r.status == 200 and (await r.json())["payment"]["change"] == 2
        assert len({call.args[1] for call in case.split.await_args_list}) == 1
        case.infer.assert_awaited_once()


async def test_round_once_and_refuse_over_cap(case):
    terms = {
        "input_per_million": 1000,
        "output_per_million": 4000,
        "input_bound": 500,
        "max_tokens": 500,
        "max_charge": 1,
    }
    case.response["usage"] = {"prompt_tokens": 500, "completion_tokens": 125}
    assert m.measure(case.response, terms)[2] == 1
    case.response["usage"]["completion_tokens"] += 1
    with pytest.raises(ValueError):
        m.measure(case.response, terms)
    assert m.measure(case.response, dict(terms, max_charge=2))[2] == 2
    case.response["choices"][0]["finish_reason"] = "length"
    with pytest.raises(ValueError):
        m.measure(case.response, dict(terms, max_charge=2))


async def test_retire_deepseek_preserves_saved_payment(case, monkeypatch):
    async with case.start(active_default=True) as c:
        h, _ = await tender(c)
        case.split.side_effect = TimeoutError
        assert (await c.post(PATH, json=BODY, headers=h)).status == 503
    case.split.side_effect = None
    monkeypatch.setenv("CLEAR402_RETIRE_DEEPSEEK", "1")
    async with case.start(active_default=True, coding_overhead="256") as c:
        for path in ("/services", "/v1/models", "/info", "/api/terms", "/rates",
                     "/v1/models?operation=metered", "/v1/models?operation=metered-coding"):
            r = await c.get(path)
            assert r.status == 200 and "deepseek" not in (await r.text()).lower()
        assert (await c.post(PATH, json=BODY)).status == 400
        assert (await c.get("/api/terms?route=" + m.SOURCE)).status == 410
        fixed = {k: v for k, v in BODY.items() if k != "max_charge"}
        url = "/v1/chat/completions?route=" + m.SOURCE
        assert (await c.post(url, json=fixed)).status == 410
        assert (await c.post(url, json=fixed, headers={
            "X-Cashu": token(1, "unused"), KEY: "b" * 64})).status == 410
        recovered = await c.post(PATH, json=BODY, headers=h)
        assert recovered.status == 200
        assert (await recovered.json())["payment"]["change"] == 92


async def test_retired_grant_can_finish_without_new_prepayment(case, monkeypatch):
    from clear402 import prepaid

    monkeypatch.setenv("CLEAR402_RETIRE_DEEPSEEK", "1")
    suffix = "?route=" + m.SOURCE
    owner = {"X-Clear402-Pass": "e"*32}
    async with case.start(active_default=True) as c:
        with closing(sqlite3.connect(case.db)) as db, db:
            prepaid.grant(db, "original", {
                "account": prepaid.digest(["e"*32, POLICY.terms(), m.MODEL]), "requests": 2})
        terms = await (await c.get("/api/terms"+suffix, headers=owner)).json()
        assert terms["retired"] and terms["challenge"] is None
        assert (await c.get("/api/terms"+suffix, headers={"X-Clear402-Pass": "d"*32})).status == 410
        pack = {"requests": 2, "model": m.MODEL, "keyset": m.KEYSET, "price": 2}
        assert (await c.post("/api/prepay"+suffix, headers=owner, json=pack)).status == 410
        monkeypatch.setattr("clear402.prepaid.conversation.respond", AsyncMock(return_value="ok"))
        r = await c.post("/api/prepay/chat"+suffix, headers={**owner, KEY:"a"*32},
                         json={"model": m.MODEL, "message": "test"})
        assert (await r.json())["remaining"] == 1


async def test_metered_bech32m_replay(case):
    from acorn.token_codec import cashub_to_bech32m

    async with case.start() as c:
        h, _ = await tender(c)
        shared = {
            **h,
            "X-Cashu": cashub_to_bech32m(h["X-Cashu"]),
            "X-Clear-Token-Format": "bech32m",
        }
        r = await c.post(PATH, json=BODY, headers=shared)
        assert r.status == 200
        payment = (await r.json())["payment"]
        assert payment["change_token"] == cashub_to_bech32m(token(92, "remainder"))
        replay = await c.post(PATH, json=BODY, headers=h)
        assert (await replay.json())["payment"]["change_token"] == token(
            92, "remainder"
        )
        case.infer.assert_awaited_once()
