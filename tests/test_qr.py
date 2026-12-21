import asyncio
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from acorn.acorn import Acorn, Keys
from acorn.payment_request import decode_payment_request
from aiohttp import ClientConnectorError
from aiohttp.test_utils import TestClient, TestServer

from clear402 import Policy, create_app
from clear402.qr import GRACE, WINDOW, Checkout
from clear402.routes import load_routes
from clear402.settlement import receiver_cipher

pytestmark = pytest.mark.asyncio
policy = Policy("https://mint.example", "cmu-0011223344556677", "01" + "ab" * 32)
relay = "wss://relay.example.com"
ticket = {"X-Clear402-Checkout": "a" * 32}
body = {
    "message": "A private question",
    "price": 1,
    "keyset": policy.keyset,
    "model": "gemma3:1b",
}
event = "c" * 64


async def test_disabled(tmp_path):
    async with TestClient(TestServer(create_app(policy, None, tmp_path / "db"))) as c:
        assert "qr" not in await (await c.get("/api/terms")).json()
        assert (await c.post("/api/qr", headers=ticket, json=body)).status == 404


@pytest.fixture
def service(monkeypatch, tmp_path):
    # Control worker steps deterministically while using real Acorn request encoding.
    monkeypatch.setattr(Checkout, "run", AsyncMock())
    w = Acorn(
        nsec=Keys().private_key_bech32(),
        home_relay=relay,
        relays=[relay],
        mints=[policy.mint],
    )
    w.sweep_clear_transfers = AsyncMock(return_value={"previewed": []})
    w.get_clear_receipts = AsyncMock()
    w.accept_pending_clear_receipt = AsyncMock()
    w.get_clear_transaction_history = AsyncMock()
    infer = AsyncMock(return_value="Private answer")

    def start(routes=None):
        app = create_app(
            policy,
            w,
            tmp_path / "db",
            infer=infer,
            cipher=receiver_cipher("lab"),
            early=True,
            routes=routes or {policy: body["model"]},
            qr=True,
        )
        checkout = app.cleanup_ctx[-1].__self__
        return TestClient(TestServer(app)), checkout

    return start, w, infer


async def create(c):
    r = await c.post("/api/qr", headers=ticket, json=body)
    assert r.status == 200
    data = await r.json()
    assert data["state"] == "waiting"
    assert len(data["matrix"]) == len(data["matrix"][0])
    return data["reference"]


async def status(c):
    return await (await c.get("/api/qr", headers=ticket)).json()


def payment(w, ref):
    common = {
        "payment_request_id": ref,
        "event_id": event,
        "amount": 1,
        "unit": policy.unit,
        "keyset_ids": [policy.keyset],
    }
    item = dict(common, mints=[policy.mint], timestamp=int(time.time()))
    w.sweep_clear_transfers.return_value = {"previewed": [item]}
    w.get_clear_receipts.return_value = [
        dict(common, mint=policy.mint, status="pending")
    ]
    w.accept_pending_clear_receipt.return_value = dict(
        common, mint=policy.mint, accepted=True, status="OK"
    )
    w.get_clear_transaction_history.return_value = [
        {
            "source_event": event,
            "direction": "in",
            "operation": "accept",
            "mint": policy.mint,
            "unit": policy.unit,
            "amount": 1,
        }
    ]
    return item


async def test_request_and_http_402(service):
    start, _, infer = service
    c, q = start()
    async with c:
        terms = await (await c.get("/api/terms")).json()
        assert terms["qr"] and terms["early_reply"]
        challenge = await c.post("/api/chat", json={"message": body["message"]})
        assert (
            challenge.status == 402
            and challenge.headers["X-Cashu"] == policy.challenge()
        )
        assert (await c.post("/api/qr", json=body)).status == 400
        assert (
            await c.post("/api/qr?unit=wrong", headers=ticket, json=body)
        ).status == 400
        assert (
            await c.post("/api/qr", headers=ticket, json=dict(body, price=2))
        ).status == 409
        ref = await create(c)
        assert await create(c) == ref
        assert (
            await c.post("/api/qr", headers=ticket, json=dict(body, message="changed"))
        ).status == 409
        assert (
            await c.get("/api/qr", headers={"X-Clear402-Checkout": "b" * 32})
        ).status == 404
        assert "matrix" not in await status(c)
        with closing(q.connect()) as db, db:
            row = db.execute("select * from qr_orders").fetchone()
            assert body["message"].encode() not in row["payload"]
            req = decode_payment_request(row["code"])
            assert (
                row["code"].startswith("CREQB")
                and req.payment_id == ref
                and req.single_use
            )
            assert req.transports[0].transport_type == "nostr"
        assert not await q.dispatch()
        infer.assert_not_called()


@pytest.mark.parametrize(
    "model",
    [
        "gemma3:1b",
        "openrouter://vendor/model",
        "numes://deepseek/deepseek-v4.1-flash:free",
    ],
)
async def test_match_once_and_restart(service, model, monkeypatch):
    monkeypatch.setitem(body, "model", model)
    start, w, infer = service
    c, q = start()
    async with c:
        item = payment(w, await create(c))
        w.sweep_clear_transfers.return_value = {
            "previewed": [
                dict(item, **change)
                for change in (
                    {"amount": 2},
                    {"unit": "sat"},
                    {"mints": ["https://other.example"]},
                    {"keyset_ids": ["wrong"]},
                    {"payment_request_id": "unknown"},
                    {"timestamp": 1},
                    {"event_id": None},
                )
            ]
        }
        assert not await q.collect()
        assert w.sweep_clear_transfers.call_args.kwargs["preview_only"]
        assert (await status(c))["state"] == "waiting"
        w.sweep_clear_transfers.return_value = {
            "previewed": [item, dict(item, event_id="d" * 64)]
        }
        assert await q.collect()
        assert not await q.dispatch()
        w.accept_pending_clear_receipt.assert_not_called()
        w.get_clear_receipts.side_effect = [[], w.get_clear_receipts.return_value]
        assert await q.collect()
        assert w.sweep_clear_transfers.call_args.kwargs["event_id"] == event
        assert (await status(c))["state"] == "paid"
        infer.assert_not_called()
    c, q = start()
    async with c:
        await asyncio.gather(q.dispatch(), q.dispatch())
        assert (await status(c))["detail"] == "Private answer"
        assert (await c.post("/api/qr/retry", headers=ticket)).status == 200
        assert not await q.dispatch()
        assert not await q.collect()
        assert (await status(c))["detail"] == "Private answer"
        infer.assert_awaited_once_with(body["model"], body["message"])
        w.accept_pending_clear_receipt.assert_awaited_once_with(event)


async def test_reconcile_same_receipt_before_inference(service):
    start, w, infer = service
    c, q = start()
    async with c:
        payment(w, await create(c))
        await q.collect()
        history = w.get_clear_transaction_history.return_value
        w.get_clear_transaction_history.side_effect = [
            [dict(history[0], amount=9)],
            history,
        ]
        await q.collect()
        assert (await status(c))["state"] == "accepting"
        assert not await q.dispatch()
        w.get_clear_receipts.return_value[0]["status"] = "accepted"
        with closing(q.connect()) as db, db:
            db.execute("update qr_orders set due=0")
        await q.collect()
        w.accept_pending_clear_receipt.assert_awaited_once()
        infer.side_effect = [ClientConnectorError(None, OSError()), "Recovered"]
        await q.dispatch()
        assert (await status(c))["state"] == "retry"
        await c.post("/api/qr/retry", headers=ticket)
        await q.dispatch()
        assert (await status(c))["detail"] == "Recovered"


async def test_expiry_and_interrupted_dispatch(service):
    start, w, infer = service
    c, q = start()
    async with c:
        await create(c)
        with closing(q.connect()) as db, db:
            db.execute("update qr_orders set created=created-?", (WINDOW + GRACE + 1,))
        assert not await q.collect()
        assert (await status(c))["state"] == "expired"
        w.sweep_clear_transfers.assert_not_called()
        with closing(q.connect()) as db, db:
            db.execute("update qr_orders set state='running'")
    c, q = start()
    async with c:
        await c.post("/api/qr/retry", headers=ticket)
        assert (await status(c))["state"] == "review"
        assert not await q.dispatch()
        infer.assert_not_called()


async def test_clear_followup_recovers_immutable_context(service):
    start, w, infer = service
    history = [{"question": "Name a city", "answer": "Ottawa"}]
    order = dict(body, history=history)
    c, q = start()
    async with c:
        r = await c.post("/api/qr", json=order, headers=ticket)
        data = await r.json()
        assert data["message"] == body["message"] and "history" not in data
        assert (await c.post("/api/qr", json=body, headers=ticket)).status == 409
        with closing(q.connect()) as db:
            assert (
                b"Ottawa"
                not in db.execute("SELECT payload FROM qr_orders").fetchone()[0]
            )
        payment(w, data["reference"])
        assert await q.collect()
        assert await q.collect()
        infer.assert_not_called()
    c, q = start()
    async with c:
        assert await q.dispatch()
        assert not await q.dispatch()
        infer.assert_awaited_once_with(body["model"], body["message"], history=history)
        w.accept_pending_clear_receipt.assert_awaited_once()


async def test_oakgate_prepaid_waits_for_full_amount(service):
    start, w, infer = service
    h = {**ticket, "X-Clear402-Pass": "f" * 32}
    order = {"requests": 3, "model": body["model"], "price": 3, "keyset": policy.keyset}
    c, q = start()
    async with c:
        r = await c.post("/api/qr", json=order, headers=h)
        data = await r.json()
        item = payment(w, data["reference"])
        assert not await q.collect()
        assert (await (await c.get("/api/prepay", headers=h)).json())["remaining"] == 0
        for obj in (
            item,
            w.get_clear_receipts.return_value[0],
            w.accept_pending_clear_receipt.return_value,
            w.get_clear_transaction_history.return_value[0],
        ):
            obj["amount"] = 3
        assert await q.collect()
        assert await q.collect()
        assert await q.dispatch()
        assert (await (await c.get("/api/prepay", headers=h)).json())["remaining"] == 3
        infer.assert_not_called()


async def test_named_route_qr_recovery(service):
    from dataclasses import replace

    start, w, infer = service
    routes = {policy: body["model"], replace(policy, route_id="next"): "other"}
    c, q = start(routes)
    async with c:
        path = "/api/qr?route=next"
        assert (await c.post(path, json=body, headers=ticket)).status == 409
        data = await (
            await c.post(path, json=dict(body, model="other"), headers=ticket)
        ).json()
        assert (await c.post("/api/qr", json=body, headers=ticket)).status == 409
        payment(w, data["reference"])
        await q.collect()
        await q.collect()
        assert (await status(c))["state"] == "paid"
    c, q = start(routes)
    async with c:
        assert await q.dispatch()
        assert (await status(c))["state"] == "complete"
        infer.assert_awaited_once_with("other", body["message"])


async def test_clear_brazil_rate_sheet_checkout(service, monkeypatch):
    sheet = Path(__file__).resolve().parents[1] / "rates.example.yaml"
    monkeypatch.setenv("CLEAR402_ROUTES", str(sheet))
    routes = load_routes()
    brazil = next(p for p in routes if p.unit == "cmu-0021d2d6267eec95")
    start, _, infer = service
    client, checkout = start({policy: body["model"], **routes})
    query = {"mint": brazil.mint, "unit": brazil.unit}
    async with client:
        terms = await (await client.get("/api/terms", params=query)).json()
        assert terms["keyset"] == brazil.keyset and terms["price"] == 1
        wrong = dict(query, mint="https://clear.safebox.dev")
        assert (await client.get("/api/terms", params=wrong)).status == 400
        response = await client.post(
            "/api/chat", params=query, json={"message": body["message"]}
        )
        assert response.status == 402
        assert response.headers["X-Cashu"] == brazil.challenge()
        response = await client.post(
            "/api/qr",
            params=query,
            headers=ticket,
            json=dict(body, keyset=brazil.keyset, model=routes[brazil]),
        )
        assert response.status == 200
        with closing(checkout.connect()) as db:
            code = db.execute("select code from qr_orders").fetchone()["code"]
        request = decode_payment_request(code)
        assert request.mints == (brazil.mint,)
        assert request.unit == brazil.unit and request.amount == 1
        infer.assert_not_called()
