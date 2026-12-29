"""Bounded session admission with local HTTP, fake providers and synthetic notes."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import test_session_inference as pilot
from test_sessions import OWNER, SPEND

from clear402 import metered, session_inference
from clear402.funding import Failure
from clear402.session_inference import SessionInference

case = pilot.case
setup = pilot.setup
pytestmark = pytest.mark.asyncio


def prompt(index):
    return {
        "model": pilot.LOCAL if index % 2 else pilot.MODEL,
        "messages": [{"role": "user", "content": str(index)}],
    }


@pytest.fixture
def burst(monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    arrived = asyncio.Queue()
    release = asyncio.Event()
    calls = []
    original = SessionInference.run

    async def observe(self, *args):
        arrived.put_nowait(self)
        return await original(self, *args)

    async def generate(self, data, limit):
        calls.append((data["messages"][0]["content"], limit))
        await release.wait()
        answer = pilot.output()
        if self.boumster:
            answer["model"] = pilot.LOCAL
        return answer

    async def submit(c, i):
        task = asyncio.create_task(c.post(pilot.CHAT, json=prompt(i), headers=SPEND))
        service = await asyncio.wait_for(arrived.get(), 2)
        return task, service

    monkeypatch.setattr(SessionInference, "run", observe)
    monkeypatch.setattr(metered.Pilot, "generate", generate)
    return submit, release, calls


async def test_mixed_model_burst_and_overflow(setup, case, burst):
    submit, release, calls = burst
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [
        pilot.change(amount, price, f"note-{i}")
        for i, (amount, price) in enumerate(
            [(75, 5), (70, 3), (67, 5), (62, 3), (59, 5)]
        )
    ]
    async with pilot.multi(setup, case) as c:
        await pilot.fund(c)
        try:
            tasks = []
            for i in range(5):
                task, service = await submit(c, i)
                tasks.append(task)
            assert calls == [("0", 75)]
            assert await pilot.balance(c) == (0, 75)
            overflow = await c.post(pilot.CHAT, json=prompt(5), headers=SPEND)
            assert overflow.status == 429 and overflow.headers["Retry-After"] == "5"
            assert (await overflow.json())["error"]["code"] == "session_queue_full"
            duplicate = await c.post(pilot.CHAT, json=prompt(2), headers=SPEND)
            assert duplicate.status == 409
            assert not pay.await_count
        finally:
            release.set()
        replies = await asyncio.gather(*tasks)
        assert [r.status for r in replies] == [200] * 5
        assert calls == [("0", 75), ("1", 140), ("2", 67), ("3", 124), ("4", 59)]
        assert pay.await_count == 5 and await pilot.balance(c) == (54, 0)
        assert not service.turns


async def test_expired_wait_does_not_cancel_purchase(setup, case, burst, monkeypatch):
    submit, release, calls = burst
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = pilot.change()
    monkeypatch.setattr(session_inference, "QUEUE_WAIT_SECONDS", 0.05)
    async with pilot.multi(setup, case) as c:
        await pilot.fund(c)
        first, service = await submit(c, 0)
        try:
            r = await c.post(pilot.CHAT, json=prompt(1), headers=SPEND)
            assert r.status == 429
            assert (await r.json())["error"]["code"] == "session_queue_timeout"
            assert not first.done() and await pilot.balance(c) == (0, 75)
        finally:
            release.set()
        assert (await first).status == 200
        assert calls == [("0", 75)] and await pilot.balance(c) == (70, 0)
        assert not service.turns


async def test_pending_purchase_blocks_entire_queue(setup, case, burst):
    submit, release, calls = burst
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), pilot.change()]
    async with pilot.multi(setup, case) as c:
        await pilot.fund(c)
        try:
            tasks = [(await submit(c, i))[0] for i in range(4)]
        finally:
            release.set()
        responses = await asyncio.gather(*tasks)
        assert [r.status for r in responses] == [503, 409, 409, 409]
        assert all(
            code == "purchase_pending"
            for code in [(await r.json())["error"]["code"] for r in responses[1:]]
        )
        assert await pilot.balance(c) == (0, 75)
        assert (await c.post(pilot.RECOVER, headers=OWNER)).status == 200
        assert calls == [("0", 75)] and await pilot.balance(c) == (70, 0)


async def test_cancel_disconnect_and_independent_keys():
    service = object.__new__(SessionInference)
    service.turns = {}
    started, release = asyncio.Event(), asyncio.Event()

    async def purchase(spend, data, key, binding):
        if key == "first":
            started.set()
            await release.wait()
        return key

    service.purchase = AsyncMock(side_effect=purchase)
    connected = SimpleNamespace(transport=SimpleNamespace(is_closing=lambda: False))
    gone = SimpleNamespace(transport=None)
    first = asyncio.create_task(service.run("a", prompt(0), "first", connected))
    await started.wait()
    try:
        cancelled = asyncio.create_task(
            service.run("a", prompt(1), "cancel", connected)
        )
        disconnected = asyncio.create_task(service.run("a", prompt(2), "gone", gone))
        await asyncio.sleep(0)
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        assert "cancel" not in service.turns["a"][1]
        assert (
            await service.run("b", prompt(0), "independent", connected) == "independent"
        )
    finally:
        release.set()
    assert await first == "first"
    with pytest.raises(Failure, match="client_disconnected"):
        await disconnected
    assert not service.turns and service.purchase.await_count == 2
