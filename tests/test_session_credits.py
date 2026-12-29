"""Synthetic two-mint session tests. Never use production credentials."""

import json
from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
import test_funding as mint
import test_session_inference as pilot
from acorn.token_codec import cashub_to_bech32m
from test_sessions import BALANCE, BODY, CLOSE, CREATE, HEADERS, OWNER, SPEND

from clear402 import funding as f
from clear402 import hosted, metered

pytestmark = pytest.mark.asyncio
case = mint.case
multi = mint.multi
setup = pilot.setup
SECOND = replace(mint.SECOND, route_id="second")
OTHER = replace(mint.OTHER, route_id="other")
TERMS = dict(mint=SECOND.mint, **mint.selector(SECOND))
TOP = "/v1/session/topup"
ORDER = {**SPEND, "Idempotency-Key": "5" * 64}
SECOND_ROW = dict(
    pilot.ROW,
    source="second",
    route_id="second-coder",
    pass_through=False,
    session=True,
    max_tender=100,
    output_per_token=2,
)
OTHER_ROW = dict(
    pilot.discovery.sheet.PRESET,
    source="other",
    route_id="other-tools",
    operation="coding",
    session=True,
)


def start(setup, multi, rows=None):
    return setup[0](
        [pilot.ROW, *(rows if rows is not None else [SECOND_ROW, OTHER_ROW])],
        {
            pilot.discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL,
            SECOND: "gemma3:1b",
            OTHER: pilot.discovery.sheet.MODEL,
        },
        funding_socket=multi.path,
        funding_routes=json.dumps(multi.extra),
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
    )


async def create(c, credit):
    value = mint.token(75, "old", credit=credit)
    r = await c.post(
        CREATE, headers=HEADERS, json=dict(BODY, token=cashub_to_bech32m(value))
    )
    assert r.status == 200, await r.text()
    data = await r.json()
    assert data["available"] == 75
    assert (
        data["mint"] == credit.mint
        and data["unit"] == credit.unit
        and data["keyset_id"] == credit.keyset
    )
    return data


async def test_same_model_different_rate_change_and_replay(multi, setup, monkeypatch):
    multi.exchange_credit = SECOND
    gen = AsyncMock(return_value=pilot.output())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    change = pilot.change(75, 10)
    change.unit, change.keyset = SECOND.unit, SECOND.keyset
    change.change_token = mint.token(65, "change", credit=SECOND)
    setup[1].accept_clear_payment_with_change.return_value = change
    async with start(setup, multi) as c:
        await create(c, SECOND)
        models = await (await c.get("/v1/models", headers=SPEND)).json()
        (model,) = models["data"]
        (offer,) = model["clear402"]
        assert (
            offer["route_id"] == "second-coder"
            and offer["output_per_million"] == 2000000
        )
        assert offer["unit"] == SECOND.unit
        before = list(multi.called)
        for credit in (f.CREDIT, OTHER):
            token = mint.token(5, "wrong", credit=credit)
            r = await c.post(TOP, headers=ORDER, json={"token": token, "amount": 5})
            assert r.status == 400 and (await r.json())["error"] == "credit_mismatch"
        assert multi.called == before and not multi.other_calls
        r = await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        assert r.status == 200, await r.text()
        assert await pilot.balance(c) == (65, 0)
    async with start(setup, multi) as c:
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 200
        gen.assert_awaited_once()
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 65 and refund["token"] == change.change_token


async def test_different_mint_filters_models_and_rejects_direct_request(multi, setup):
    async with start(setup, multi) as c:
        page = await (await c.get("/sessions")).text()
        assert OTHER.unit in page and SECOND.unit in page
        await create(c, OTHER)
        (model,) = (await (await c.get("/v1/models", headers=SPEND)).json())["data"]
        assert model["id"] == pilot.discovery.sheet.MODEL
        assert (await c.post(pilot.CHAT, headers=SPEND, json=pilot.TEXT)).status == 400
        assert await pilot.balance(c) == (75, 0)
        assert not multi.called
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert f.inspect(refund["token"], OTHER)[0] == 75


async def test_no_cross_credit_rebinding_or_unsupported_deposit(multi, setup):
    async with start(setup, multi, []) as c:
        r = await c.post(
            CREATE,
            headers=HEADERS,
            json=dict(BODY, token=mint.token(75, "old", credit=SECOND)),
        )
        assert r.status == 400 and not multi.called
        await pilot.fund(c)
        before = list(multi.called)
        r = await c.post(
            TOP,
            headers=ORDER,
            json={"token": mint.token(1, "wrong", credit=SECOND), "amount": 1},
        )
        assert r.status == 400 and multi.called == before
        assert await pilot.balance(c) == (75, 0)


async def test_secondary_paste_topup_and_duplicate(multi, setup):
    multi.exchange_credit = SECOND
    async with start(setup, multi) as c:
        original = await create(c, SECOND)
        multi.inputs = []
        multi.refresh_amount = 85
        multi.bad = {"token": mint.token(85, "new-output", credit=SECOND)}
        order = {"token": mint.token(10, "more", credit=SECOND), "amount": 10}
        r = await c.post(TOP, headers=ORDER, json=order)
        assert r.status == 200, await r.text()
        receipt = await r.json()
        assert (
            receipt["available"] == 85
            and receipt["session_id"] == original["session_id"]
        )
        assert await (await c.post(TOP, headers=ORDER, json=order)).json() == receipt
        assert len(multi.inputs) == 1
        assert f.inspect(multi.inputs[0]["token"], SECOND)[0] == 85


async def test_secondary_qr_binds_identity_before_payment_and_survives_restart(
    multi, setup
):
    multi.session_page = True
    multi.qr_credit = multi.exchange_credit = SECOND
    multi.refresh_amount = 100
    multi.request = mint.qr(credit=SECOND)
    multi.incoming = mint.token(100, "qr", credit=SECOND)
    path = "/v1/session/fund"
    data = {"amount": 100, "credit": TERMS, "api_key_hash": BODY["api_key_hash"]}
    async with start(setup, multi) as c:
        assert (
            await c.post(path, headers=OWNER, json=dict(data, amount=101))
        ).status == 400
        assert not multi.called
        qr = await (await c.post(path, headers=OWNER, json=data)).json()
        assert qr["unit"] == SECOND.unit and qr["status"] == "UNPAID" and qr["qr"]
        assert (
            await c.post(path, headers=OWNER, json=dict(data, credit=f.TERMS))
        ).status == 409
    async with start(setup, multi) as c:
        multi.status = "PAID"
        paid = await (await c.post(path, headers=OWNER, json={})).json()
        assert paid["status"] == "PAID" and paid["unit"] == SECOND.unit
        ready = await (await c.post(path, headers=OWNER, json={})).json()
        assert (
            ready["state"] == "active"
            and ready["available"] == 100
            and ready["unit"] == SECOND.unit
        )
        assert (await c.get(BALANCE, headers=SPEND)).status == 200
    async with start(setup, multi, []) as c:
        assert (await (await c.get("/v1/models", headers=SPEND)).json())["data"] == []
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 400
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 100 and f.inspect(refund["token"], SECOND)[0] == 100


async def test_depleted_session_cannot_change_denomination(multi, setup, monkeypatch):
    multi.exchange_credit = SECOND
    multi.refresh_amount = 74
    monkeypatch.setattr(
        metered.Pilot, "generate", AsyncMock(return_value=pilot.output(37))
    )
    setup[1].accept_pending_clear_receipt.return_value.update(
        amount=74, mint=SECOND.mint, unit=SECOND.unit
    )
    async with start(setup, multi) as c:
        r = await c.post(
            CREATE,
            headers=HEADERS,
            json=dict(BODY, token=mint.token(74, "old", credit=SECOND)),
        )
        assert r.status == 200
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 200
        assert await pilot.balance(c) == (0, 0)
        r = await c.post(TOP, headers=ORDER, json={"amount": 75, "token": mint.OLD})
        assert r.status == 400 and (await r.json())["error"] == "credit_mismatch"
        multi.inputs = []
        multi.refresh_amount = 10
        multi.bad = {"token": mint.token(10, "replacement", credit=SECOND)}
        order = {"amount": 10, "token": mint.token(10, "deposit", credit=SECOND)}
        r = await c.post(TOP, headers=ORDER, json=order)
        assert r.status == 200 and (await r.json())["available"] == 10
        assert await pilot.balance(c) == (10, 0)


async def test_decline_ambiguous_or_unpinned_routes(multi, setup):
    with pytest.raises(ValueError, match="matching funded"):
        start(setup, multi, [SECOND_ROW, dict(SECOND_ROW, route_id="duplicate")])
    multi.extra = multi.extra[1:]
    with pytest.raises(ValueError, match="matching funded"):
        start(setup, multi, [SECOND_ROW])


@pytest.mark.parametrize("rate,ceiling,cost", [(500000, 2048, 3), (5000, 21, 1)])
async def test_secondary_boumster_key_only_sees_local_model(
    multi, setup, monkeypatch, rate, ceiling, cost
):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    local = dict(pilot.discovery.LOCAL, output_limit=4096)
    row = dict(
        local,
        source="other",
        route_id=metered.BOUMSTER_SECONDARY,
        session=True,
        output_per_million=rate,
        max_tender=100,
    )
    multi.exchange_credit = OTHER
    gen = AsyncMock(return_value=dict(pilot.output(), model=pilot.LOCAL))
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    change = pilot.change(75, cost)
    change.mint = OTHER.mint
    change.unit, change.keyset = OTHER.unit, OTHER.keyset
    change.change_token = mint.token(75 - cost, "change", credit=OTHER)
    setup[1].accept_clear_payment_with_change.return_value = change
    async with start(setup, multi, [local, row]) as c:
        await create(c, OTHER)
        (model,) = (await (await c.get("/v1/models", headers=SPEND)).json())["data"]
        (offer,) = model["clear402"]
        assert model["id"] == pilot.LOCAL
        assert offer["route_id"] == row["route_id"] and offer["unit"] == OTHER.unit
        assert offer["output_per_million"] == rate
        assert offer["max_charge_limit"] == ceiling
        assert (await c.post(pilot.CHAT, headers=SPEND, json=pilot.TEXT)).status == 400
        gen.assert_not_awaited()
        r = await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.LOCAL_TEXT)
        assert r.status == 200, await r.text()
        assert await pilot.balance(c) == (75 - cost, 0)


@pytest.mark.parametrize("cap", [10, 50])
async def test_secondary_rate_preserves_signed_quote(multi, setup, monkeypatch, cap):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    row = dict(
        pilot.discovery.LOCAL,
        source="other",
        route_id=metered.BOUMSTER_SECONDARY,
        output_limit=4096,
        session=True,
        max_tender=100,
    )
    path = pilot.CHAT + "?route=" + row["route_id"]
    body = dict(pilot.LOCAL_TEXT, stream=False, max_charge=cap)
    async with start(setup, multi, [row]) as c:
        old = await (await c.post(path, json=body)).json()
    headers = pilot.discovery.sheet.receipt(old)
    headers["X-Cashu"] = mint.token(75, "original", credit=OTHER)
    gen = AsyncMock(return_value=dict(pilot.output(), model=pilot.LOCAL))
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    change = pilot.change(75, 3)
    change.mint, change.unit, change.keyset = OTHER.mint, OTHER.unit, OTHER.keyset
    change.change_token = mint.token(72, "change", credit=OTHER)
    setup[1].accept_clear_payment_with_change.return_value = change
    async with start(setup, multi, [dict(row, output_per_million=5000)]) as c:
        assert (await c.post(path, json=dict(body, max_charge=22))).status == 400
        assert (
            await c.post(path, json=dict(body, max_charge=cap + 1), headers=headers)
        ).status == 409
        paid = await c.post(path, json=body, headers=headers)
        assert paid.status == 200, await paid.text()
        result = await paid.json()
        assert result["payment"]["charged"] == 3
        assert await (await c.post(path, json=body, headers=headers)).json() == result
        gen.assert_awaited_once()
