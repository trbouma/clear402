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


@pytest.mark.parametrize("legacy", [False, True])
async def test_recover_after_restart(setup, case, monkeypatch, legacy):
    if legacy:
        from clear402.session_inference import SessionInference

        original = SessionInference.reserve

        def old_reservation(*args):
            saved, data = original(*args)
            del saved["route"], saved["model"]
            return saved, data

        monkeypatch.setattr(SessionInference, "reserve", old_reservation)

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


LOCAL = discovery.LOCAL["model"]
LOCAL_TEXT = dict(TEXT, model=LOCAL)


def multi(setup, case, local=discovery.LOCAL):
    return setup[0](
        [ROW, local, discovery.sheet.boumster_row("3b")],
        {discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
        inference_refresh_max="100000",
    )


async def test_switch_model_same_session_and_refund(setup, case, monkeypatch):
    calls = []

    async def local(request):
        assert (
            "Authorization" not in request.headers and "X-Cashu" not in request.headers
        )
        body = await request.json()
        assert body["model"] == LOCAL and body["reasoning_effort"] == "none"
        assert body["max_tokens"] == 150 and not body["stream"]
        calls.append(body)
        return web.json_response(dict(output(tool=True), model=LOCAL))

    async def cloud(request):
        body = await request.json()
        assert body["model"] == "qwen/qwen3-coder"
        assert body["max_tokens"] == 72
        calls.append(body)
        return web.json_response(output())

    app = web.Application()
    app.router.add_post("/v1/chat/completions", local)
    app.router.add_post("/chat/completions", cloud)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [change(75, 3, "local"), change(72, 5, "cloud")]
    async with TestServer(app) as server:
        url = str(server.make_url("/")).rstrip("/")
        monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", url)
        monkeypatch.setitem(hosted.APIS, "openrouter", url)
        async with multi(setup, case) as c:
            await fund(c)
            models = await (await c.get("/v1/models", headers=SPEND)).json()
            offers = {x["id"]: x for x in models["data"]}
            assert set(offers) == {LOCAL, MODEL}
            assert offers[LOCAL]["session"]["stream"]
            assert offers[LOCAL]["clear402"][0]["output_per_million"] == 500000
            page = await (await c.get("/sessions")).text()
            assert all(
                x in page
                for x in (
                    MODEL,
                    LOCAL,
                    "500,000 output",
                    "1,024 credits",
                    "10,000 credits",
                )
            )
            assert url not in page
            unsupported = dict(TEXT, model="qwen2.5-coder:3b")
            assert (await c.post(CHAT, json=unsupported, headers=SPEND)).status == 400
            req = dict(TOOL_REQUEST, model=LOCAL, stream=True)
            r = await c.post(CHAT, json=req, headers=KEY)
            assert r.status == 200, await r.text()
            stream = await r.text()
            assert LOCAL in stream and "tool_calls" in stream and "cashu" not in stream
            assert await balance(c) == (72, 0)
            assert (
                await c.post(CHAT, json=dict(req, model=MODEL), headers=KEY)
            ).status == 409
            r = await c.post(CHAT, json=dict(FOLLOW, model=MODEL), headers=SPEND)
            assert r.status == 200, await r.text()
            assert (await r.json())["model"] == MODEL
            assert await balance(c) == (67, 0)
            assert await (await c.post(CHAT, json=req, headers=KEY)).text() == stream
            assert len(calls) == pay.await_count == 2
            assert pay.await_args.args[2] == mint.token(72, "local")
            refund = await (await c.post(CLOSE, headers=OWNER)).json()
            assert refund["refund"] == 67 and refund["token"] == mint.token(67, "cloud")


async def test_local_recovery_never_redirects_to_cloud(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    gen = AsyncMock(return_value=dict(output(), model=LOCAL))
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), change(75, 3)]
    async with multi(setup, case) as c:
        await fund(c)
        assert (await c.post(CHAT, json=LOCAL_TEXT, headers=KEY)).status == 503
        assert await balance(c) == (0, 75)
        assert (await c.post(CHAT, json=TEXT, headers=KEY)).status == 409
    async with start(setup, case) as c:
        assert (await c.post(RECOVER, headers=OWNER)).status == 503
        assert await balance(c) == (0, 75)
    async with multi(setup, case, dict(discovery.LOCAL, paused=True)) as c:
        assert LOCAL not in await (await c.get("/sessions")).text()
        assert LOCAL not in await (await c.get("/v1/models", headers=SPEND)).text()
        assert (await c.post(RECOVER, headers=OWNER)).status == 200
        assert (await c.post(CHAT, json=LOCAL_TEXT, headers=KEY)).status == 200
        assert (await c.post(CHAT, json=LOCAL_TEXT, headers=SPEND)).status == 503
        assert await balance(c) == (72, 0)
        gen.assert_awaited_once()
        assert pay.await_count == 2


@pytest.mark.parametrize("limit", [2048, 4096])
async def test_local_context_and_spending_limits(setup, case, monkeypatch, limit):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    gen = AsyncMock(return_value=dict(output(), model=LOCAL))
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [change(100000, 3), change(99997, 3, "next")]
    case.refresh_amount = 100000
    async with multi(setup, case, dict(discovery.LOCAL, output_limit=limit)) as c:
        r = await c.post(
            CREATE, headers=HEADERS, json=dict(BODY, token=mint.token(100000, "large"))
        )
        assert r.status == 200

        def prompt(n):
            return dict(
                LOCAL_TEXT,
                max_completion_tokens=16384,
                messages=[{"role": "user", "content": "7" * n}],
            )

        assert (await c.post(CHAT, json=prompt(8200), headers=SPEND)).status == 400
        assert await balance(c) == (100000, 0)
        gen.assert_not_awaited()
        for n in (10, 6700):
            r = await c.post(CHAT, json=prompt(n), headers=SPEND)
            assert r.status == 200, await r.text()
        assert gen.await_args_list[0].args[-1] == limit
        assert 0 < gen.await_args_list[1].args[-1] < 1500
        assert await balance(c) == (99994, 0)
    with closing(sqlite3.connect(setup[2])) as db:
        terms = [
            json.loads(r[0]) for r in db.execute("select terms from metered_receipts")
        ]
        assert len(terms) == 2
        assert all(
            t["max_charge"] == limit // 2 and t["max_tokens"] + t["input_bound"] <= 8192
            for t in terms
        )


async def test_session_inventory_changes_without_rerouting(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("CLEAR402_BOUMSTER_MONITOR", "1")

    async def no_network(self, app):
        yield

    monkeypatch.setattr(discovery.Boumster, "lifecycle", no_network)
    gen = AsyncMock(return_value=output())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = change()
    async with multi(setup, case) as c:
        await fund(c)
        for status in ("Checking", "Online", "Offline"):
            monkeypatch.setattr(
                discovery.Boumster, "status", lambda self, model, state=status: state
            )
            ids = {
                m["id"]
                for m in (await (await c.get("/v1/models", headers=SPEND)).json())[
                    "data"
                ]
            }
            assert ids == ({MODEL, LOCAL} if status == "Online" else {MODEL})
            if status != "Online":
                assert (
                    await c.post(CHAT, json=LOCAL_TEXT, headers=SPEND)
                ).status == 503
                assert await balance(c) == (75, 0)
        gen.assert_not_awaited()
        assert (await c.post(CHAT, json=TEXT, headers=SPEND)).status == 200
        assert await balance(c) == (70, 0)


async def test_completed_lookup_cannot_purchase_or_settle(setup, case, monkeypatch, caplog):
    from clear402 import change as journal

    generate = AsyncMock(return_value=output())
    monkeypatch.setattr(metered.Pilot, "generate", generate)
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = change()
    data = dict(TEXT, stream=False, max_tokens=100)
    binding = journal.digest(data)
    lookup = {"clear402_lookup": binding}
    async with start(setup, case) as c:
        await fund(c)
        assert (await c.post(CHAT, headers=KEY, json=lookup)).status == 404
        assert (await c.post(CHAT, headers=SPEND, json=lookup)).status == 400
        assert (await c.post(CHAT, headers=KEY, json={**data, **lookup})).status == 400
        assert (
            await c.post(CHAT, headers=KEY, json={"clear402_lookup": True})
        ).status == 400
        generate.assert_not_awaited()
        pay.assert_not_called()
        original = await c.post(CHAT, headers=KEY, json=data)
        assert original.status == 200, await original.text()
        assert original.headers["X-Clear402-Delivery"] == "completion"
        assert "X-Clear402-Lookup-ID" not in original.headers
        other = {**KEY, "Idempotency-Key": "different"}
        assert (await c.post(CHAT, headers=other, json=lookup)).status == 404
        wrong = {"clear402_lookup": "0" * 64}
        assert (await c.post(CHAT, headers=KEY, json=wrong)).status == 409
        references = []
        for _ in range(2):
            found = await c.post(CHAT, headers=KEY, json=lookup)
            assert found.headers["X-Clear402-Delivery"] == "lookup"
            reference = found.headers["X-Clear402-Lookup-ID"]
            assert len(reference) == 24 and bytes.fromhex(reference)
            references.append(reference)
            assert found.status == 200
            assert "no-store" in found.headers["Cache-Control"]
            assert await found.json() == {
                "binding": binding,
                "answer": await original.json(),
            }
        assert await balance(c) == (70, 0)
        assert (await c.post(CLOSE, headers=OWNER)).status == 200
        assert (await c.post(CHAT, headers=KEY, json=lookup)).status == 401
        assert len(set(references)) == 2
        assert [r.message for r in caplog.records if r.name.endswith(".lookup")] == [
            f"clear402 completed_answer_found lookup_id={ref}" for ref in references
        ]
        generate.assert_awaited_once()
        pay.assert_called_once()
