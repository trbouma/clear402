import time
from contextlib import closing
from unittest.mock import AsyncMock

import bolt11
import pytest
from acorn.models import mintQuote
from aiohttp.test_utils import TestClient, TestServer
from bolt11 import Bolt11, MilliSatoshi, Tag, TagChar, Tags

from clear402 import Policy, create_app, lightning
from clear402.qr import Checkout, matrix
from clear402.settlement import receiver_cipher

pytestmark = pytest.mark.asyncio
policy = Policy("https://mint.example", "cmu-0011223344556677", "01" + "ab" * 32)
ticket = {"X-Clear402-Checkout": "a" * 32}
body = {"message": "Write a short haiku", "model": "gemma3:1b", "sats": 21}
path = "/api/qr/lightning"


def invoice(amount=21000, age=0):
    tags = Tags(
        [
            Tag(TagChar.description, "Local test"),
            Tag(TagChar.payment_hash, "12" * 32),
            Tag(TagChar.payment_secret, "34" * 32),
        ]
    )
    return bolt11.encode(
        Bolt11("bc", int(time.time()) - age, tags, MilliSatoshi(amount)),
        private_key="01" * 32,
    )


def receiver(code):
    wallet = AsyncMock()
    wallet.get_quote_state.return_value = mintQuote(
        quote="test-quote", request=code, state="UNPAID"
    )
    entry = {
        "quote": "test-quote",
        "mint": lightning.MINT,
        "invoice": code,
        "amount": 21,
    }
    wallet.get_pending_deposits.return_value = []
    wallet.register_pending_deposit.return_value = entry
    wallet.finalize_pending_deposit.return_value = dict(entry, status="COMPLETE")
    wallet.get_tx_history.return_value = [
        {
            "tx_type": "C",
            "amount": 21,
            "invoice": code,
            "description_hash": "cashu-mint:https://mint.safebox.dev:test-quote",
        }
    ]
    return wallet


@pytest.fixture
def setup(monkeypatch, tmp_path):
    code = invoice()
    new = AsyncMock(return_value={"quote": "test-quote", "request": code})
    monkeypatch.setattr(lightning, "new_invoice", new)
    monkeypatch.setattr(Checkout, "run", AsyncMock())
    wallet = receiver(code)
    infer = AsyncMock(return_value="An answer")

    def start(routes=None):
        app = create_app(
            policy,
            wallet,
            tmp_path / "db",
            cipher=receiver_cipher("test"),
            routes=routes or {policy: body["model"]},
            qr=True,
            lightning=True,
            early=True,
            infer=infer,
        )
        return TestClient(TestServer(app)), app.cleanup_ctx[-1].__self__

    return start, new, wallet, infer


async def status(c):
    return await (await c.get("/api/qr", headers=ticket)).json()


def due(q):
    with closing(q.connect()) as db, db:
        db.execute("update qr_orders set due=0")


@pytest.mark.parametrize(
    "model",
    [
        "gemma3:1b",
        "openrouter://vendor/model",
        "numes://deepseek/deepseek-v4.1-flash:free",
    ],
)
async def test_lightning_payment(setup, model, monkeypatch):
    monkeypatch.setitem(body, "model", model)
    start, new, w, infer = setup
    c, q = start()
    async with c:
        terms = await (await c.get("/api/terms")).json()
        assert terms["lightning_sats"] == 21 and terms["qr"]
        r = await c.post("/api/chat", json={"message": body["message"]})
        assert r.status == 402 and r.headers["X-Cashu"] == policy.challenge()
        assert (
            await c.post(path, json=dict(body, sats=20), headers=ticket)
        ).status == 409
        new.assert_not_called()
        for _ in range(2):
            data = await (await c.post(path, json=body, headers=ticket)).json()
            assert data["matrix"] == matrix(new.return_value["request"].upper())
            assert "test-quote" not in str(data)
        new.assert_awaited_once_with("https://mint.safebox.dev")
        assert (
            await c.post(path, json=body, headers={"X-Clear402-Checkout": "b" * 32})
        ).status == 409
        assert not await q.collect()
        w.sweep_clear_transfers.assert_not_called()
        await q.lightning.collect()
        assert (await status(c))["state"] == "waiting"
        w.register_pending_deposit.assert_not_called()
        assert not await q.dispatch()
    c, q = start()
    async with c:
        due(q)
        w.get_quote_state.return_value.state = "PAID"
        await q.lightning.collect()
        w.finalize_pending_deposit.assert_awaited_once_with("test-quote")
        assert (await status(c))["state"] == "paid"
        await q.dispatch()
        assert (await status(c))["detail"] == "An answer"
        assert not await q.lightning.collect()
        assert not await q.dispatch()
        infer.assert_awaited_once_with(model, body["message"])


@pytest.mark.parametrize("amount,age", [(20000, 0), (21001, 0), (21000, 4000)])
async def test_invalid_invoice(setup, amount, age):
    start, new, _w, infer = setup
    new.return_value["request"] = invoice(amount, age)
    c, q = start()
    async with c:
        assert (await c.post(path, json=body, headers=ticket)).status == 503
        assert not await q.lightning.collect()
        infer.assert_not_called()


async def test_issued_requires_wallet_credit(setup):
    start, _new, w, _infer = setup
    c, q = start()
    async with c:
        await c.post(path, json=body, headers=ticket)
        w.get_quote_state.return_value.state = "ISSUED"
        history = w.get_tx_history.return_value
        w.get_tx_history.side_effect = [[dict(history[0], amount=20)], history]
        await q.lightning.collect()
        assert (await status(c))["state"] == "accepting"
        assert not await q.dispatch()
        due(q)
        await q.lightning.collect()
        assert (await status(c))["state"] == "paid"
        w.finalize_pending_deposit.assert_not_called()


async def test_wrong_quote(setup):
    start, _new, w, _infer = setup
    c, q = start()
    async with c:
        await c.post(path, json=body, headers=ticket)
        w.get_quote_state.return_value.state = "PAID"
        w.get_quote_state.return_value.quote = "other"
        await q.lightning.collect()
        assert (await status(c))["state"] == "review"
        assert not await q.dispatch()
        w.register_pending_deposit.assert_not_called()


async def test_expired_unpaid_lightning_order(setup):
    start, _, wallet, infer = setup
    c, q = start()
    async with c:
        await c.post(path, json=body, headers=ticket)
        with closing(q.connect()) as db, db:
            db.execute("UPDATE lightning_quotes SET deadline=1")
        data = await (
            await c.get("/api/qr", headers={**ticket, "X-Clear402-Show": "1"})
        ).json()
        assert data["seconds"] == 0 and "matrix" not in data
        await q.lightning.collect()
        assert (await status(c))["state"] == "expired"
        wallet.register_pending_deposit.assert_not_called()
        infer.assert_not_called()


async def test_lightning_disabled(tmp_path):
    app = create_app(
        policy,
        receiver(invoice()),
        tmp_path / "db",
        cipher=receiver_cipher("test"),
        qr=True,
    )
    async with TestClient(TestServer(app)) as c:
        assert "lightning_sats" not in await (await c.get("/api/terms")).json()
        assert (await c.post(path, json=body, headers=ticket)).status == 404


async def test_invoice_binds_history_before_payment(setup):
    start, new, w, infer = setup
    history = [{"question": "First question", "answer": "First answer"}]
    c, q = start()
    async with c:
        invalid = dict(body, history=[{"role": "system", "content": "bad"}])
        assert (await c.post(path, json=invalid, headers=ticket)).status == 400
        new.assert_not_called()
        for _ in range(2):
            assert (
                await c.post(path, json=dict(body, history=history), headers=ticket)
            ).status == 200
        assert (await c.post(path, json=body, headers=ticket)).status == 409
        new.assert_awaited_once()
        w.get_quote_state.return_value.state = "PAID"
        await q.lightning.collect()
    c, q = start()
    async with c:
        await q.dispatch()
        infer.assert_awaited_once_with(body["model"], body["message"], history=history)
        w.finalize_pending_deposit.assert_awaited_once()


async def test_prepaid_lightning(setup):
    start, new, w, infer = setup
    code = invoice(105000)
    new.return_value["request"] = code
    w.get_quote_state.return_value.request = code
    for item in (
        w.register_pending_deposit.return_value,
        w.finalize_pending_deposit.return_value,
        w.get_tx_history.return_value[0],
    ):
        item.update(amount=105, invoice=code)
    h = {**ticket, "X-Clear402-Pass": "f" * 32}
    order = {"requests": 5, "sats": 105, "model": body["model"]}
    c, q = start()
    async with c:
        assert (await c.post(path, json=dict(order, sats=21), headers=h)).status == 409
        new.assert_not_called()
        for _ in range(2):
            r = await c.post(path, json=order, headers=h)
            data = await r.json()
            assert data["requests"] == 5 and data["lightning_sats"] == 105
            assert "message" not in data
        new.assert_awaited_once_with(lightning.MINT, 105)
        assert (await (await c.get("/api/prepay", headers=h)).json())["remaining"] == 0
        w.get_quote_state.return_value.state = "PAID"
        await q.lightning.collect()
    c, q = start()
    async with c:
        assert await q.dispatch()
        assert not await q.dispatch()
        assert (await status(c))["state"] == "complete"
        assert (await (await c.get("/api/prepay", headers=h)).json())["remaining"] == 5
        infer.assert_not_called()


@pytest.mark.parametrize("pack", [1, 3])
async def test_custom_price_on_shared_credit(setup, pack):
    from dataclasses import replace

    start, new, w, infer = setup
    other = replace(policy, route_id="other", lightning_sats=42)
    routes = {policy: body["model"], other: "other"}
    total = 42 * pack
    code = invoice(total * 1000)
    new.return_value["request"] = code
    w.get_quote_state.return_value.request = code
    for item in (
        w.register_pending_deposit.return_value,
        w.finalize_pending_deposit.return_value,
        w.get_tx_history.return_value[0],
    ):
        item.update(amount=total, invoice=code)
    h = {**ticket, "X-Clear402-Pass": "f" * 32}
    payload = {
        "model": "other",
        "sats": total,
        **({"requests": pack} if pack > 1 else {"message": "hi"}),
    }
    suffix = "?route=other"
    c, q = start(routes)
    async with c:
        assert (await (await c.get("/api/terms" + suffix)).json())[
            "lightning_sats"
        ] == 42
        assert (await (await c.get("/api/terms")).json())["lightning_sats"] == 21
        assert (
            await c.post(path + suffix, json=dict(payload, sats=21 * pack), headers=h)
        ).status == 409
        new.assert_not_called()
        data = await (await c.post(path + suffix, json=payload, headers=h)).json()
        assert data["lightning_sats"] == total
        new.assert_awaited_once_with(lightning.MINT, total)
    c, q = start(routes)
    async with c:
        w.get_quote_state.return_value.state = "PAID"
        await q.lightning.collect()
        assert await q.dispatch()
        assert (await status(c))["lightning_sats"] == total
        if pack > 1:
            assert (await (await c.get("/api/prepay" + suffix, headers=h)).json())[
                "remaining"
            ] == pack
            assert (await (await c.get("/api/prepay", headers=h)).json())[
                "remaining"
            ] == 0
            infer.assert_not_called()
        else:
            infer.assert_awaited_once_with("other", "hi")


@pytest.mark.parametrize(
    "model", ["restricted", "numes://deepseek/deepseek-v4.1-flash:free"]
)
async def test_credit_only_model_rejects_lightning_before_reservation(setup, model):
    from dataclasses import replace

    start, new, _, infer = setup
    restricted = replace(policy, route_id="restricted", lightning_sats=None)
    routes = {restricted: model, policy: body["model"]}
    client, checkout = start(routes)
    async with client:
        page = await (await client.get("/rates")).text()
        assert "Lightning" in page and "21 sats" in page
        assert "route=restricted&amp;pay=sats" not in page
        assert 'aria-label="Unavailable"' in page
        query = {"route": "restricted"}
        terms = await (await client.get("/api/terms", params=query)).json()
        assert (
            "lightning_sats" not in terms and "lightning_sats" not in terms["routes"][0]
        )
        assert terms["routes"][1]["lightning_sats"] == 21
        assert terms["qr"] and terms["prepay_max"] >= 3
        for payload in ({"message": "test", "sats": 21}, {"requests": 3, "sats": 63}):
            response = await client.post(
                path,
                params=query,
                headers={**ticket, "X-Clear402-Pass": "f" * 32},
                json={"model": model, **payload},
            )
            assert response.status == 403
        with closing(checkout.connect()) as db:
            assert db.execute("select count(*) from qr_orders").fetchone()[0] == 0
        new.assert_not_awaited()
        infer.assert_not_awaited()
