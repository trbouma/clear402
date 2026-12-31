"""Private QR funding with a fake mint socket. No live keys or payments."""

import asyncio
from pathlib import Path

import pytest
import test_session_inference as pilot
from test_sessions import BALANCE, CLOSE, OWNER, SPEND

from clear402 import funding as f
from clear402.qr import matrix

case = pilot.case
setup = pilot.setup
pytestmark = pytest.mark.asyncio
PATH = "/v1/session/fund"
NEW = {"amount": 100, "api_key_hash": f.digest("b" * 64)}


def start(setup, case, *, row=pilot.ROW, limit="100000"):
    case.session_page = True
    case.refresh_amount = 100
    return setup[0](
        [row],
        {pilot.discovery.sheet.MISTRAL: pilot.hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
        inference_refresh_max=limit,
    )


async def post(c, body=None):
    r = await c.post(PATH, headers=OWNER, json=body or {})
    assert r.status == 200, await r.text()
    return await r.json()


async def test_page_opt_in(setup, case):
    async with pilot.start(setup, case) as c:
        assert (await c.get("/sessions")).status == 404
        assert (await c.post(PATH, json=NEW, headers=OWNER)).status == 404
        assert 'href="/sessions"' not in await (await c.get("/")).text()
    async with start(setup, case, limit="1000") as c:
        assert 'href="/sessions"' in await (await c.get("/")).text()
        r = await c.get("/sessions")
        assert "no-store" in r.headers["Cache-Control"]
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
        html = await r.text()
        assert 'max="1000"' in html
        assert '<option value="api">Prepaid Key' in html
        assert 'data-copy="sk">Copy Prepaid Key' in html
        assert 'data-copy="rk">Copy Recovery Key' in html
        assert 'Prepaid Key or Recovery Key' in html
        assert 'Session API Key' not in html
        for body in [dict(NEW, amount=n) for n in (0, True, 1.5, 1001)] + [
            dict(NEW, api_key_hash=f.digest("a" * 64)),
            dict(NEW, token="bad"),
        ]:
            assert (await c.post(PATH, json=body, headers=OWNER)).status == 400
        assert (await c.post(PATH, json=NEW, headers=SPEND)).status == 403
        assert (await c.post(PATH, json={}, headers=OWNER)).status == 404
    assert not case.called


async def test_resume_payment_without_exposing_proofs(setup, case):
    async with start(setup, case) as c:
        first = await post(c, NEW)
        assert first["qr"] == matrix(case.request) and first["status"] == "UNPAID"
        assert await post(c, NEW) == first
        assert (
            await c.post(PATH, json=dict(NEW, amount=99), headers=OWNER)
        ).status == 409
        assert (await c.post(CLOSE, headers=OWNER)).status == 409
        assert (await c.get("/v1/models", headers=SPEND)).status == 401
        case.status = "DETECTED"
        transit = await post(c)
        assert transit["status"] == "DETECTED" and "qr" not in transit
    async with start(setup, case) as c:
        case.status = "PAID"
        paid = await post(c)
        assert paid["status"] == "PAID" and "qr" not in paid
        active = await post(c)
        assert active["state"] == "active" and active["available"] == 100
        assert (await c.get("/v1/models", headers=SPEND)).status == 200
        assert await post(c, NEW) == active
        assert await (await c.get(BALANCE, headers=SPEND)).json() == active
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 100 and refund["token"] == pilot.mint.token(
            100, "fresh"
        )
        closed = await post(c)
        assert closed["state"] == "closed"
        for state in (first, transit, paid, active, closed):
            assert not {
                "token",
                "claim_hash",
                "auth",
                "request",
                "quote",
                "checkout",
                "api_key_hash",
            }.intersection(state)
    assert case.claims == 1 and case.called.count(f.QUOTE) == 1 and len(case.keys) == 1
    disk = Path(str(setup[2]) + ".funding").read_bytes()
    for secret in (
        case.claim_secret,
        case.quote_key,
        case.keys[0],
        pilot.mint.NEW,
        refund["token"],
        "a" * 64,
    ):
        assert secret.encode() not in disk


@pytest.mark.parametrize("path", [f.QUOTE, f.CLAIM, "/v1/token/refresh"])
async def test_retry_original_after_interruption(setup, case, path):
    async with start(setup, case) as c:
        case.fail = path
        if path != f.QUOTE:
            await post(c, NEW)
            case.status = "PAID"
            await post(c)
        r = await c.post(PATH, json=NEW, headers=OWNER)
        assert r.status == 503
    async with start(setup, case) as c:
        case.fail = ""
        if path == f.QUOTE:
            assert (await post(c))["status"] == "UNPAID"
            case.status = "PAID"
            await post(c)
        assert (await post(c))["available"] == 100
        assert len(set(case.keys)) == 1
        assert case.claims == (2 if path == f.CLAIM else 1)


async def test_no_duplicate_claim(setup, case):
    async with start(setup, case) as c:
        await post(c, NEW)
        case.status = "PAID"
        await post(c)
        case.gate = asyncio.Event()
        first = asyncio.create_task(post(c))
        try:
            async with asyncio.timeout(3):
                while not case.claims:
                    await asyncio.sleep(0.01)
            assert (await c.post(PATH, headers=OWNER, json={})).status == 409
        finally:
            case.gate.set()
        assert (await first)["available"] == 100 and case.claims == 1


async def test_expiry_no_replacement(setup, case):
    async with start(setup, case) as c:
        await post(c, NEW)
        case.status = "EXPIRED"
        expired = await post(c)
        assert expired["status"] == "EXPIRED" and "qr" not in expired
        assert await post(c, NEW) == expired
        assert case.called.count(f.QUOTE) == 1 and case.claims == 0


TOPUP = "/v1/session/topup"
ORDER = {**SPEND, "Idempotency-Key": "d" * 64}
ADD = {"amount": 100}


async def direct(c, case):
    case.refresh_amount = 75
    await pilot.fund(c)
    case.merge_inputs = [pilot.mint.NEW, pilot.mint.token(75, "fresh")]


async def add(c, data=None, headers=SPEND):
    r = await c.post(TOPUP, headers=headers, json=data or {})
    assert r.status == 200, await r.text()
    obj = await r.json()
    assert not {"token", "auth", "quote", "request", "api_key_hash"} & obj.keys()
    return obj


async def test_active_topup_restart_and_spend(setup, case, monkeypatch):
    async with start(setup, case) as c:
        await direct(c, case)
        first = await add(c, ADD, ORDER)
        assert first["qr"] == matrix(case.request)
        assert first["available"] == 0 and first["reserved"] == 75
        assert await add(c, ADD, ORDER) == first
        assert (await c.post(TOPUP, json={"amount": 99}, headers=ORDER)).status == 409
        assert (
            await c.post(
                TOPUP, json=ADD, headers={**ORDER, "Idempotency-Key": "e" * 64}
            )
        ).status == 409
        assert (await c.post(pilot.CHAT, json=pilot.TEXT, headers=SPEND)).status == 409
        case.status = "PAID"
        assert (await add(c))["status"] == "PAID"
        case.fail = f.MERGE
        assert (await c.post(TOPUP, json={}, headers=OWNER)).status == 503
    async with start(setup, case) as c:
        case.fail = ""
        done = await add(c, headers=OWNER)
        assert done["available"] == 175 and done["reserved"] == 0
        assert done["session_id"] == first["session_id"]
        assert await add(c, ADD, ORDER) == done
        assert case.claims == 1 and case.keys[-1] == case.keys[-2]
        assert (await c.post(CLOSE, headers=SPEND)).status == 403
        monkeypatch.setattr(
            pilot.metered.Pilot,
            "generate",
            pilot.AsyncMock(return_value=pilot.output()),
        )
        setup[1].accept_clear_payment_with_change.return_value = pilot.change(175)
        assert (await c.post(pilot.CHAT, json=pilot.TEXT, headers=SPEND)).status == 200
        assert await pilot.balance(c) == (170, 0)
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 170
        assert (await c.post(TOPUP, json=ADD, headers=ORDER)).status == 401
        assert (await c.post(TOPUP, json={}, headers=OWNER)).status == 409


async def test_depleted_topup(setup, case, monkeypatch):
    async with start(setup, case) as c:
        await direct(c, case)
        monkeypatch.setattr(
            pilot.metered.Pilot,
            "generate",
            pilot.AsyncMock(return_value=pilot.output(75)),
        )
        setup[1].accept_pending_clear_receipt.return_value.update(
            amount=75, mint=f.CREDIT.mint, unit=f.CREDIT.unit
        )
        assert (
            await c.post(pilot.CHAT, json=pilot.TEXT, headers=pilot.KEY)
        ).status == 200
        assert (await (await c.get(BALANCE, headers=SPEND)).json())[
            "state"
        ] == "depleted"
        assert (await c.post(pilot.CHAT, json=pilot.TEXT, headers=SPEND)).status == 402
        del case.inputs
        case.refresh_amount = 100
        case.exchange_credit = f.CREDIT
        case.bad = {"token": pilot.mint.token(100, "new-output")}
        await add(c, ADD, ORDER)
        case.status = "PAID"
        await add(c)
        case.fail = "/v1/token/refresh"
        assert (await c.post(TOPUP, json={}, headers=SPEND)).status == 503
        case.fail = ""
        active = await add(c)
        assert active["state"] == "active" and active["available"] == 100
        assert case.keys[-1] == case.keys[-2] and case.claims == 1
        assert (
            await c.post(pilot.CHAT, json=pilot.TEXT, headers=pilot.KEY)
        ).status == 200
        assert await pilot.balance(c) == (100, 0)


@pytest.mark.parametrize("paid", [True, False])
async def test_topup_closure_and_expiry(setup, case, paid):
    async with start(setup, case) as c:
        await direct(c, case)
        await add(c, ADD, ORDER)
        assert (await c.post(CLOSE, headers=OWNER)).status == 202
        assert (await c.get(BALANCE, headers=SPEND)).status == 401
        case.status = "PAID" if paid else "EXPIRED"
        if paid:
            await add(c, headers=OWNER)
        done = await add(c, headers=OWNER)
        assert done["state"] == "closed" and "qr" not in done
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == (
            175 if paid else 75
        )


async def test_invalid_and_expired_topups(setup, case):
    async with pilot.start(setup, case) as c:
        assert (await c.post(TOPUP, json=ADD, headers=ORDER)).status == 404
    async with start(setup, case, limit="1000") as c:
        await direct(c, case)
        for amount in (0, True, 1.5, 926):
            assert (
                await c.post(TOPUP, json={"amount": amount}, headers=ORDER)
            ).status == 400
        assert (await c.post(TOPUP, json=ADD, headers=SPEND)).status == 400
        assert f.QUOTE not in case.called
        await add(c, ADD, ORDER)
        case.status = "EXPIRED"
        expired = await add(c)
        assert expired["status"] == "EXPIRED" and expired["available"] == 75
        assert await add(c, ADD, ORDER) == expired and case.called.count(f.QUOTE) == 1


async def test_disabled_consolidation_keeps_balance_free(setup, case):
    async with start(setup, case) as c:
        await direct(c, case)
        case.mode = "off"
        response = await c.post(TOPUP, json=ADD, headers=ORDER)
        assert response.status == 409
        assert f.QUOTE not in case.called and await pilot.balance(c) == (75, 0)


async def test_topup_above_public_combined_limit(setup, case):
    async with start(setup, case) as c:
        await direct(c, case)
        case.amount = 1000
        case.request = pilot.mint.qr(amount=1000)
        case.incoming = pilot.mint.token(1000, "incoming")
        case.merge_inputs[0] = case.incoming
        case.combined = 1075
        case.replacement = pilot.mint.token(1075, "consolidated")
        assert (await add(c, {"amount": 1000}, ORDER))["status"] == "UNPAID"
        case.status = "PAID"
        await add(c)
        assert (await add(c))["available"] == 1075


async def test_standalone_credit_key_and_retrieval(setup, case):
    order = {"credit_only": True, "amount": 100}
    async with start(setup, case) as c:
        qr = await post(c, order)
        assert qr["credit_only"] and qr == await post(c, order)
        assert (await c.post(PATH, headers=OWNER, json=NEW)).status == 409
        case.status = "PAID"
        await post(c)
    async with start(setup, case) as c:
        done = await post(c)
        assert done["state"] == "closed" and "token" not in done
        assert (await c.post(CLOSE, headers=SPEND)).status == 403
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 100
        fmt = dict(OWNER, **{"X-Clear-Token-Format": "bech32m"})
        shared = await (await c.post(CLOSE, headers=fmt)).json()
        assert shared["token"].startswith("cashub1")
        assert await (await c.post(CLOSE, headers=fmt)).json() == shared
        assert case.claims == 1


async def test_credit_preview_and_recover_direct_session(setup, case):
    from acorn.token_codec import cashub_to_bech32m

    path = "/v1/session/inspect"
    shared = cashub_to_bech32m(pilot.mint.OLD)
    async with start(setup, case) as c:
        for token in (pilot.mint.OLD, shared):
            assert await (await c.post(path, json={"token": token})).json() == dict(
                f.TERMS, amount=75
            )
        for token in ("bad", None, pilot.mint.token(100, "bad", "sat")):
            assert (await c.post(path, json={"token": token})).status == 400
        assert not case.called
        case.fail = "/v1/token/refresh"
        case.refresh_amount = 75
        r = await c.post(
            pilot.CREATE, headers=pilot.HEADERS, json=dict(pilot.BODY, token=shared)
        )
        assert r.status == 503
        case.fail = ""
        assert (await post(c))["available"] == 75
        assert len(set(case.keys)) == 1


async def test_pasted_topup_retry_and_replay(setup, case):
    from acorn.token_codec import cashub_to_bech32m

    body = dict(ADD, token=cashub_to_bech32m(pilot.mint.NEW))
    async with start(setup, case) as c:
        await direct(c, case)
        del case.inputs
        case.refresh_amount = 175
        case.bad = {"token": pilot.mint.BOTH}
        case.fail = "/v1/token/refresh"
        assert (await c.post(TOPUP, json=body, headers=ORDER)).status == 503
        assert await pilot.balance(c) == (0, 75)
        assert f.inspect(case.inputs[0]["token"], f.CREDIT)[0] == 175
        for wrong in (ADD, dict(ADD, token=pilot.mint.token(100, "other"))):
            assert (await c.post(TOPUP, json=wrong, headers=ORDER)).status == 409
    async with start(setup, case) as c:
        case.refresh_amount = 175
        case.fail = ""
        result = await add(c, headers=OWNER)
        assert result["available"] == 175 and result["status"] == "CLAIMED"
        assert await add(c, dict(ADD, token=pilot.mint.NEW), ORDER) == result
        assert len(case.keys) == 3 and case.keys[1] == case.keys[2]
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 175
        assert f.QUOTE not in case.called


async def test_pasted_topup_rejection_keeps_balance(setup, case, monkeypatch):
    async with start(setup, case) as c:
        await direct(c, case)
        body = dict(ADD, token=pilot.mint.NEW)
        for invalid in (
            dict(body, amount=99),
            dict(body, token=pilot.mint.token(100, "bad", "sat")),
        ):
            assert (await c.post(TOPUP, json=invalid, headers=ORDER)).status == 400
        case.proof_state = "SPENT"
        assert (await c.post(TOPUP, json=body, headers=ORDER)).status == 409
        case.proof_state = "UNSPENT"
        monkeypatch.setattr(
            f.Backend,
            "exchange",
            pilot.AsyncMock(side_effect=f.Failure(400, "mint_rejected")),
        )
        result = await add(c, body, ORDER)
        assert result["status"] == "REJECTED" and result["available"] == 75
        assert await pilot.balance(c) == (75, 0)
        assert await add(c, body, ORDER) == result


@pytest.mark.parametrize("paste", [False, True])
async def test_full_topup_over_existing_balance(setup, case, monkeypatch, paste):
    async with start(setup, case) as c:
        await direct(c, case)
        assert (
            await c.post(TOPUP, json={"amount": 100001}, headers=ORDER)
        ).status == 400
        order = {"amount": 100000}
        case.incoming = pilot.mint.token(100000, "incoming")
        if paste:
            del case.inputs
            case.refresh_amount = 100075
            case.bad = {"token": pilot.mint.token(100075, "replacement")}
            order["token"] = case.incoming
        else:
            case.amount = 100000
            case.request = pilot.mint.qr(amount=100000)
            case.merge_inputs[0] = case.incoming
            case.combined = 100075
            case.replacement = pilot.mint.token(100075, "consolidated")
            assert (await add(c, order, ORDER))["status"] == "UNPAID"
            case.status = "PAID"
            await add(c)
        assert (await add(c, order, ORDER))["available"] == 100075
    async with start(setup, case) as c:
        assert (await add(c, order, ORDER))["available"] == 100075
        # A separate top-up can also use the full allowance after a restart.
        if hasattr(case, "inputs"):
            del case.inputs
        case.refresh_amount = 200075
        case.bad = {"token": pilot.mint.token(200075, "second")}
        second = {"amount": 100000, "token": pilot.mint.token(100000, "more")}
        headers = {**ORDER, "Idempotency-Key": "e" * 64}
        assert (await add(c, second, headers))["available"] == 200075
        monkeypatch.setattr(
            pilot.metered.Pilot,
            "generate",
            pilot.AsyncMock(return_value=pilot.output()),
        )
        setup[1].accept_clear_payment_with_change.return_value = pilot.change(200075)
        r = await c.post(pilot.CHAT, json=pilot.TEXT, headers=SPEND)
        assert r.status == 200, await r.text()
        assert await pilot.balance(c) == (200070, 0)
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 200070
