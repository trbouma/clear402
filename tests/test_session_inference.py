"""Exercise the session API with synthetic mint, Qwen and wallet responses."""

import asyncio
import json
import sqlite3
from contextlib import closing
from unittest.mock import AsyncMock

import pytest
import test_funding as mint
import test_session_discovery as discovery
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_coding import BODY as TOOL_REQUEST
from test_coding import CALL, FOLLOW, reply
from test_metered_coding import response, split
from test_sessions import BALANCE, BODY, CLOSE, CREATE, HEADERS, OWNER, SPEND

from clear402 import hosted, metered

case = mint.case
setup = discovery.setup
pytestmark = pytest.mark.asyncio
ROW = dict(discovery.QWEN, input_per_token=0, cached_input_per_token=0)
CHAT = discovery.CHAT
MODEL = metered.QWEN_MODEL
RECOVER = "/v1/session/recover"
TEXT = {"model": MODEL, "messages": [{"role": "user", "content": "Hi"}]}
KEY = {**SPEND, "Idempotency-Key": "goose-request-1"}


def start(setup, case, row=ROW):
    return setup[0](
        [row],
        {discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        inference_refresh_max="100000",
    )


def output(n=5, tool=False):
    msg = {"role": "assistant", "content": "Hi 🌍"}
    return dict(
        response(reply() if tool else reply(msg, "stop"), i=50, o=n),
        model="qwen/qwen3-coder",
    )


def change(amount=75, charge=5, label="remaining"):
    result = split(amount, charge, label)
    result.change_token = mint.token(amount - charge, label)
    return result


async def fund(c):
    r = await c.post(CREATE, headers=HEADERS, json=BODY)
    assert r.status == 200 and (await r.json())["available"] == 75


async def balance(c):
    r = await c.get(BALANCE, headers=OWNER)
    b = await r.json()
    return b["available"], b["reserved"]


async def test_tools_stream_replay_and_followup(setup, case, monkeypatch):
    seen = []

    async def upstream(request):
        data = await request.json()
        assert request.headers["Authorization"] == "Bearer OPENROUTER"
        assert (
            "X-Cashu" not in request.headers
            and "Idempotency-Key" not in request.headers
        )
        assert data["model"] == "qwen/qwen3-coder" and not data["stream"]
        seen.append(data)
        return web.json_response(output(tool=len(seen) == 1))

    provider = web.Application()
    provider.router.add_post("/chat/completions", upstream)
    w = setup[1]
    w.accept_clear_payment_with_change.side_effect = [change(), change(70, 5, "last")]
    async with TestServer(provider) as srv, start(setup, case) as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(srv.make_url("/")).rstrip("/")
        )
        await fund(c)
        models = await (await c.get("/v1/models", headers=SPEND)).json()
        assert [m["id"] for m in models["data"]] == [MODEL]
        data = dict(
            TOOL_REQUEST,
            model=MODEL,
            stream=True,
            stream_options={"include_usage": True},
        )
        r = await c.post(CHAT, json=data, headers=KEY)
        assert r.status == 200, await r.text()
        assert r.content_type == "text/event-stream"
        text = await r.text()
        assert text.endswith("data: [DONE]\n\n")
        assert not any(
            t in text for t in ("payment", "cashuB", "metering", "sk-", "rk-")
        )
        chunks = [json.loads(p[6:]) for p in text.split("\n\n")[:-2]]
        assert chunks[1]["choices"][0]["delta"]["tool_calls"] == [dict(CALL, index=0)]
        assert chunks[-2]["choices"][0]["finish_reason"] == "tool_calls"
        assert chunks[-1]["usage"]["completion_tokens"] == 5
        assert await balance(c) == (70, 0)
        assert await (await c.post(CHAT, json=data, headers=KEY)).text() == text
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 409
        r = await c.post(CHAT, json=dict(FOLLOW, model=MODEL), headers=SPEND)
        assert r.status == 200, await r.text()
        assert (await r.json())["choices"][0]["message"]["content"] == "Hi 🌍"
        assert await balance(c) == (65, 0)
        assert [d["max_tokens"] for d in seen] == [75, 70]
        assert (
            w.accept_clear_payment_with_change.await_args.args[2]
            == change().change_token
        )
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 65 and refund["token"] == mint.token(65, "last")
        assert (await c.post(CHAT, json=data, headers=KEY)).status == 401
    with closing(sqlite3.connect(setup[2])) as db:
        assert db.execute("SELECT sum(charged) FROM metered_receipts").fetchone() == (
            10,
        )


async def test_recover_after_restart(setup, case, monkeypatch):
    gen = AsyncMock(return_value=output())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), change()]
    async with start(setup, case) as c:
        await fund(c)
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 503
        assert await balance(c) == (0, 75)
        assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 409
        assert (await c.post(RECOVER, headers=SPEND)).status == 403
    async with start(setup, case, dict(ROW, paused=True)) as c:
        r = await c.post(RECOVER, headers=OWNER)
        assert r.status == 200, await r.text()
        assert await balance(c) == (70, 0)
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 200
        assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 503
        first, second = pay.await_args_list
        assert first.args[1:] == second.args[1:] and first.kwargs == second.kwargs
        gen.assert_awaited_once()


async def test_concurrent_and_failed_generation(setup, case, monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()

    async def generate(*args):
        started.set()
        await release.wait()
        raise hosted.ProviderUnavailable()

    monkeypatch.setattr(metered.Pilot, "generate", generate)
    async with start(setup, case) as c:
        await fund(c)
        first = asyncio.create_task(c.post(CHAT, json=TEXT, headers=KEY))
        try:
            await asyncio.wait_for(started.wait(), 2)
            assert await balance(c) == (0, 75)
            assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 409
            assert (await c.post(RECOVER, headers=OWNER)).status == 409
            assert (await c.post(CLOSE, headers=OWNER)).status == 202
        finally:
            release.set()
        assert (await first).status == 502
        assert await balance(c) == (0, 0)
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 75 and refund["token"] == mint.token(75, "fresh")
        assert not setup[1].method_calls


async def test_exact_depletion(setup, case, monkeypatch):
    gen = AsyncMock(return_value=output(75))
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    w = setup[1]
    w.accept_pending_clear_receipt.return_value.update(
        amount=75, mint=metered.MINT, unit=metered.UNIT
    )
    async with start(setup, case) as c:
        await fund(c)
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 200
        assert await balance(c) == (0, 0)
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 200
        assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 402
        for fmt in ("bech32m", "cashuB"):
            headers = {**OWNER, "X-Clear-Token-Format": fmt}
            refund = await (await c.post(CLOSE, headers=headers)).json()
            assert refund["refund"] == 0 and "token" not in refund
        gen.assert_awaited_once()


async def test_reject_before_dispatch(setup, case, monkeypatch):
    gen = AsyncMock()
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    async with start(setup, case, discovery.QWEN) as c:
        await fund(c)
        for data in [
            dict(TEXT, stream="true"),
            dict(TEXT, max_charge=1),
            dict(TEXT, model="other"),
            dict(TEXT, stream_options={"include_usage": True}),
        ]:
            assert (await c.post(CHAT, json=data, headers=SPEND)).status == 400
        assert (await c.post(CHAT, json=TEXT, headers=OWNER)).status == 401
        assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 402
        assert await balance(c) == (75, 0)
        gen.assert_not_awaited()


async def test_overlapping_goose_requests_use_new_change(setup, case, monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()
    limits = []

    async def generate(self, data, limit):
        limits.append(limit)
        started.set()
        await release.wait()
        return output()

    monkeypatch.setattr(metered.Pilot, "generate", generate)
    setup[1].accept_clear_payment_with_change.side_effect = [
        change(),
        change(70, 5, "next"),
    ]
    async with start(setup, case) as c:
        await fund(c)
        first = asyncio.create_task(c.post(CHAT, json=TEXT, headers=SPEND))
        await asyncio.wait_for(started.wait(), 2)
        second = asyncio.create_task(
            c.post(CHAT, json=dict(TOOL_REQUEST, model=MODEL), headers=SPEND)
        )
        try:
            assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 409
        finally:
            release.set()
        assert (await first).status == (await second).status == 200
        assert limits == [75, 70]
        assert await balance(c) == (65, 0)


async def test_interruption_before_receipt_requires_unspent_check(
    setup, case, monkeypatch
):
    gen = AsyncMock(side_effect=RuntimeError("interrupted"))
    monkeypatch.setattr(metered.Pilot, "prepare", gen)
    async with start(setup, case) as c:
        await fund(c)
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 503
        assert await balance(c) == (0, 75)
    async with start(setup, case) as c:
        check = AsyncMock(return_value=False)
        monkeypatch.setattr("clear402.unspent", check)
        assert (await c.post(RECOVER, headers=OWNER)).status == 503
        assert await balance(c) == (0, 75)
        check.return_value = True
        assert (await c.post(RECOVER, headers=OWNER)).status == 200
        assert await balance(c) == (75, 0)
        gen.assert_awaited_once()


async def test_lost_reply_replays_at_original_rate(setup, case, monkeypatch):
    from clear402.session_inference import SessionInference

    gen = AsyncMock(return_value=output())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = change()
    async with start(setup, case) as c:
        await fund(c)
        with monkeypatch.context() as mp:

            def interrupted(*args):
                raise OSError("session write interrupted")

            mp.setattr(SessionInference, "update", interrupted)
            assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 503
        assert await balance(c) == (0, 75)
    async with start(setup, case, dict(ROW, output_per_token=3)) as c:
        r = await c.post(CHAT, json=TEXT, headers=KEY)
        assert r.status == 200, await r.text()
        assert await balance(c) == (70, 0)
        assert pay.await_args.kwargs["price"] == 5
        gen.assert_awaited_once()


async def test_ceiling_and_output_cutoff(setup, case, monkeypatch):
    gen = AsyncMock(return_value=output(10001))
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    case.refresh_amount = 100000
    async with start(setup, case) as c:
        r = await c.post(
            CREATE, headers=HEADERS, json=dict(BODY, token=mint.token(100000, "big"))
        )
        assert r.status == 200
        assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 502
        assert gen.await_args.args[-1] == 10000
        assert await balance(c) == (100000, 0)
        assert not setup[1].method_calls
