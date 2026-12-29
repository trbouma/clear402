"""A Recovery Key can stop spending while a single purchase is settling."""

import asyncio
from unittest.mock import AsyncMock

import pytest
import test_session_inference as pilot
from acorn.token_codec import bech32m_to_cashub
from test_sessions import BALANCE, BODY, CLOSE, CREATE, FRESH, HEADERS, OWNER, SPEND

from clear402 import metered
from clear402.session_inference import SessionInference

case = pilot.case
setup = pilot.setup
pytestmark = pytest.mark.asyncio
SHARE = {**OWNER, "X-Clear-Token-Format": "bech32m"}


async def closing(c):
    for auth in (OWNER, SHARE):
        r = await c.post(CLOSE, headers=auth)
        assert r.status == 202
        data = await r.json()
        assert data["state"] == "closing"
        assert data["available"] == 0 and data["reserved"] == 75
        assert "token" not in data and "refund" not in data
    for path in (BALANCE, "/v1/models"):
        assert (await c.get(path, headers=SPEND)).status == 401
    assert (await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)).status == 401
    assert (await c.post(CLOSE, headers=SPEND)).status == 403
    assert (await c.post(pilot.RECOVER, headers=SPEND)).status == 403
    assert (await (await c.post(CREATE, headers=HEADERS, json=BODY)).json()) == data


async def test_close_stops_queued_turn_and_returns_only_settled_change(
    setup, case, monkeypatch
):
    started, queued, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def generate(*args):
        started.set()
        await release.wait()
        return pilot.output()

    original = SessionInference.run

    async def observe(self, spend, data, key, request):
        if self.turns:
            queued.set()
        return await original(self, spend, data, key, request)

    monkeypatch.setattr(SessionInference, "run", observe)
    monkeypatch.setattr(metered.Pilot, "generate", generate)
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = pilot.change()
    async with pilot.start(setup, case) as c:
        await pilot.fund(c)
        first = asyncio.create_task(
            c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        )
        try:
            await asyncio.wait_for(started.wait(), 2)
            second = asyncio.create_task(
                c.post(pilot.CHAT, headers=SPEND, json=dict(pilot.TEXT, max_tokens=12))
            )
            await asyncio.wait_for(queued.wait(), 2)
            await closing(c)
        finally:
            release.set()
        assert (await first).status == 200
        assert (await second).status == 401
        assert (await (await c.get(BALANCE, headers=OWNER)).json())["state"] == "closed"
        # Simulate losing the first refund response.
        assert (await c.post(CLOSE, headers=SHARE)).status == 200
    async with pilot.start(setup, case) as c:
        responses = await asyncio.gather(
            *(c.post(CLOSE, headers=h) for h in (SHARE, OWNER, OWNER))
        )
        shared, refund, again = [await r.json() for r in responses]
        assert refund == again and refund["refund"] == 70
        assert (
            refund["token"]
            == bech32m_to_cashub(shared["token"])
            == pilot.change().change_token
        )
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 401
        pay.assert_awaited_once()


async def test_close_survives_interrupted_settlement_and_paused_restart(
    setup, case, monkeypatch
):
    gen = AsyncMock(return_value=pilot.output())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), TimeoutError(), pilot.change()]
    async with pilot.start(setup, case) as c:
        await pilot.fund(c)
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 503
        await closing(c)
    async with pilot.start(setup, case, dict(pilot.ROW, paused=True)) as c:
        await closing(c)
        assert (await c.post(pilot.RECOVER, headers=OWNER)).status == 503
        await closing(c)
        for _ in range(2):
            r = await c.post(pilot.RECOVER, headers=OWNER)
            assert r.status == 200
            summary = await r.json()
            assert summary["state"] == "closed" and "token" not in summary
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 70
        assert len({call.args[1] for call in pay.await_args_list}) == 1
        gen.assert_awaited_once()


async def test_close_without_receipt_requires_verified_unspent_proofs(
    setup, case, monkeypatch
):
    prepare = AsyncMock(side_effect=RuntimeError("interrupted"))
    monkeypatch.setattr(metered.Pilot, "prepare", prepare)
    async with pilot.start(setup, case) as c:
        await pilot.fund(c)
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 503
        await closing(c)
        check = AsyncMock(return_value=False)
        monkeypatch.setattr("clear402.unspent", check)
        assert (await c.post(pilot.RECOVER, headers=OWNER)).status == 503
        await closing(c)
        check.return_value = True
        assert (await c.post(pilot.RECOVER, headers=OWNER)).status == 200
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 75 and refund["token"] == FRESH
        prepare.assert_awaited_once()
        assert not setup[1].method_calls


async def test_close_while_exact_payment_is_reserved(setup, case, monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()

    async def generate(*args):
        started.set()
        await release.wait()
        return pilot.output(75)

    monkeypatch.setattr(metered.Pilot, "generate", generate)
    wallet = setup[1]
    wallet.accept_pending_clear_receipt.return_value.update(
        amount=75, mint=metered.MINT, unit=metered.UNIT
    )
    async with pilot.start(setup, case) as c:
        await pilot.fund(c)
        first = asyncio.create_task(
            c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        )
        try:
            await asyncio.wait_for(started.wait(), 2)
            await closing(c)
        finally:
            release.set()
        assert (await first).status == 200
        for headers in (SHARE, OWNER):
            r = await c.post(CLOSE, headers=headers)
            assert r.status == 200
            refund = await r.json()
            assert (
                refund["state"] == "closed"
                and refund["refund"] == 0
                and "token" not in refund
            )
        wallet.accept_pending_clear_receipt.assert_awaited_once()
