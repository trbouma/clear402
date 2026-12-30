"""Claude Sonnet via a local OpenRouter stand-in and disposable Clear proofs."""

from unittest.mock import AsyncMock

import pytest
import test_session_inference as session
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_coding import BODY, FOLLOW
from test_metered_coding import DISCOVERY
from test_sessions import CLOSE, OWNER, SPEND

from clear402 import hosted, metered

case = session.case
setup = session.setup
pytestmark = pytest.mark.asyncio
MODEL = metered.CLAUDE_MODEL
PROFILE = {
    "source": "inference-mistral",
    "route_id": metered.CLAUDE_ROUTE,
    "model": MODEL,
    "operation": "coding",
    "input_per_million": 300000,
    "cached_input_per_million": 30000,
    "output_per_million": 1500000,
    "prompt_overhead": 256,
    "output_limit": 16384,
    "max_tender": 100000,
}
PATH = session.CHAT + "?route=" + metered.CLAUDE_ROUTE


def start(setup, case, profile=PROFILE):
    return setup[0](
        [session.ROW, profile],
        {session.discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
        inference_refresh_max="100000",
    )


async def fund(client, case):
    case.refresh_amount = 20000
    body = dict(session.BODY, token=session.mint.token(20000, "old"))
    r = await client.post(session.CREATE, json=body, headers=session.HEADERS)
    assert r.status == 200, await r.text()
    assert await session.balance(client) == (20000, 0)


def result(tool=False):
    # 30 uncached + 20 cached + 5 output cost 9 + 0.6 + 7.5 = 17.1.
    data = session.output(tool=tool)
    data["model"] = "anthropic/claude-sonnet-4.6"
    data["usage"]["prompt_tokens_details"] = {"cached_tokens": 20}
    return data


async def test_discovery_and_standard_quote(setup, case):
    payload = dict(BODY, model=MODEL, max_charge=10000, max_tokens=16384)
    async with session.start(setup, case) as c:
        previous = await (await c.get(DISCOVERY)).json()
        assert MODEL not in str(previous)
    async with start(setup, case) as c:
        rows = (await (await c.get(DISCOVERY)).json())["data"]
        assert [row for row in rows if row["model"] != MODEL] == previous["data"]
        (offer,) = [row for row in rows if row["model"] == MODEL]
        assert offer["model"] == MODEL and offer["coding"]["tools"]
        assert offer["max_charge_limit"] == 10000
        assert offer["coding"]["timeout_seconds"] == 600
        assert offer["max_tender"] == 100000
        for field in (
            "input_per_million",
            "cached_input_per_million",
            "output_per_million",
        ):
            assert offer[field] == PROFILE[field]
        r = await c.post(PATH, json=payload)
        assert r.status == 402, await r.text()
        t = (await r.json())["terms"]
        assert t["max_tokens"] == (10000 * 10 - 3 * t["input_bound"]) // 15
        assert (await c.post(PATH, json=dict(payload, max_charge=10001))).status == 400
        assert (
            await c.post(
                PATH, json=payload, headers={metered.MODE_HEADER: metered.PASS}
            )
        ).status == 400
        assert (
            await c.post(PATH, json=dict(payload, clear402_context=True))
        ).status == 400


async def test_session_tools_and_change(setup, case, monkeypatch):
    seen = []
    from clear402 import coding

    original = coding.ClientTimeout

    def check_timeout(**kwargs):
        assert kwargs["total"] == 600
        return original(**kwargs)

    monkeypatch.setattr(coding, "ClientTimeout", check_timeout)

    async def upstream(request):
        assert request.headers["Authorization"] == "Bearer OPENROUTER"
        assert (
            "X-Cashu" not in request.headers
            and "Idempotency-Key" not in request.headers
        )
        data = await request.json()
        assert data["model"] == "anthropic/claude-sonnet-4.6"
        assert data["reasoning"] == {"effort": "none"}
        assert not data["stream"] and "reasoning_effort" not in data
        assert 0 < data["max_tokens"] < 6667
        assert data["tools"] == BODY["tools"]
        if seen:
            assert data["messages"][-2:] == FOLLOW["messages"][-2:]
        seen.append(data)
        return web.json_response(result(tool=len(seen) == 1))

    server = web.Application()
    server.router.add_post("/chat/completions", upstream)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [session.change(20000, 18), session.change(19982, 18, "last")]
    async with TestServer(server) as srv, start(setup, case) as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(srv.make_url("/")).rstrip("/")
        )
        await fund(c, case)
        models = await (await c.get("/v1/models", headers=SPEND)).json()
        assert {m["id"] for m in models["data"]} == {session.MODEL, MODEL}
        assert "Claude Sonnet 4.6" in await (await c.get("/sessions")).text()
        body = dict(
            BODY, model=MODEL, stream=True, max_tokens=128000, reasoning_effort="medium"
        )
        r = await c.post(session.CHAT, json=body, headers=session.KEY)
        assert r.status == 200, await r.text()
        text = await r.text()
        assert "developer__read" in text and "data: [DONE]" in text
        assert await session.balance(c) == (19982, 0)
        for effort in (
            None,
            "off",
            "none",
            "minimal",
            "low",
            "Medium",
            "high",
            "xhigh",
            "max",
        ):
            retry = dict(body, reasoning_effort=effort)
            if effort is None:
                retry.pop("reasoning_effort")
            replay = await c.post(session.CHAT, json=retry, headers=session.KEY)
            assert await replay.text() == text
        assert len(seen) == pay.await_count == 1
        assert await session.balance(c) == (19982, 0)
        r = await c.post(session.CHAT, json=dict(FOLLOW, model=MODEL), headers=SPEND)
        assert r.status == 200, await r.text()
        assert await session.balance(c) == (19964, 0)
        assert len(seen) == pay.await_count == 2
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 19964


async def test_recovery_after_pause(setup, case, monkeypatch):
    gen = AsyncMock(return_value=result())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), session.change(20000, 18)]
    body = dict(session.TEXT, model=MODEL)
    async with start(setup, case) as c:
        await fund(c, case)
        assert (
            await c.post(session.CHAT, json=body, headers=session.KEY)
        ).status == 503
        assert await session.balance(c) == (0, 20000)
    async with start(setup, case, dict(PROFILE, paused=True)) as c:
        assert (await c.post(session.RECOVER, headers=OWNER)).status == 200
        assert await session.balance(c) == (19982, 0)
        body["reasoning_effort"] = "medium"
        assert (
            await c.post(session.CHAT, json=body, headers=session.KEY)
        ).status == 200
    gen.assert_awaited_once()


async def test_invalid_usage_and_provider_outage_release_balance(
    setup, case, monkeypatch
):
    invalid = result()
    invalid["usage"]["prompt_tokens_details"]["cached_tokens"] = 51
    oversized = result()
    oversized["usage"].update(prompt_tokens=80000, total_tokens=80005)
    gen = AsyncMock(side_effect=[invalid, oversized, hosted.ProviderRateLimited()])
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    body = dict(session.TEXT, model=MODEL)
    async with start(setup, case) as c:
        await fund(c, case)
        for effort in ("private-invalid-effort", None, [], True, 1):
            bad = await c.post(
                session.CHAT, json=dict(body, reasoning_effort=effort), headers=SPEND
            )
            assert bad.status == 400
            message = (await bad.json())["error"]["message"]
            assert (
                "reasoning_effort" in message
                and "private-invalid-effort" not in message
            )
        assert await session.balance(c) == (20000, 0)
        gen.assert_not_awaited()
        for expected in (
            "coding_invalid_response",
            "coding_invalid_response",
            "provider_unavailable",
        ):
            response = await c.post(session.CHAT, json=body, headers=SPEND)
            assert response.status == 502
            assert (await response.json())["error"]["code"] == expected
            assert await session.balance(c) == (20000, 0)
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


@pytest.mark.parametrize(
    "overrides",
    [
        {"operation": "chat"},
        {"route_id": "unreviewed"},
        {"response_model": "unreviewed"},
        {"pass_through": True},
        {"cached_input_per_million": 300001},
    ],
)
async def test_reject_invalid_profile(setup, case, overrides):
    with pytest.raises(ValueError):
        start(setup, case, dict(PROFILE, **overrides))


@pytest.mark.parametrize("limit", [0, True, 100001, "25000"])
async def test_invalid_call_ceiling(setup, case, limit):
    with pytest.raises(ValueError):
        async with start(setup, case, dict(PROFILE, max_charge_limit=limit)):
            pytest.fail("Accepted invalid Claude ceiling")


async def test_configured_ceiling(setup, case):
    async with start(setup, case, dict(PROFILE, max_charge_limit=25000)) as c:
        payload = dict(BODY, model=MODEL, max_charge=25000, max_tokens=16384)
        r = await c.post(PATH, json=payload)
        assert r.status == 402, await r.text()
        assert (await r.json())["terms"]["max_charge_limit"] == 25000
        assert (await c.post(PATH, json=dict(payload, max_charge=25001))).status == 400


@pytest.mark.parametrize(
    "fallback,limit,success",
    [(False, 10000, True), (True, 10000, False), (True, 25000, True)],
)
async def test_document_budget(setup, case, monkeypatch, fallback, limit, success):
    from clear402 import qwen3

    if fallback:

        def unavailable():
            raise RuntimeError

        monkeypatch.setattr(qwen3, "tokenizer", unavailable)
    gen = AsyncMock(return_value=result())
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = session.change(20000, 18)
    async with start(setup, case, dict(PROFILE, max_charge_limit=limit)) as c:
        await fund(c, case)
        data = {
            "model": MODEL,
            "messages": [{"role": "user", "content": "Report from the pilot. " * 1800}],
        }
        r = await c.post(session.CHAT, json=data, headers=SPEND)
        if success:
            assert r.status == 200, await r.text()
            assert await session.balance(c) == (19982, 0)
        else:
            assert r.status == 400 and "call_limit_exceeded" in await r.text()
            gen.assert_not_awaited()
            assert await session.balance(c) == (20000, 0)


@pytest.mark.parametrize("old_limit", [10000, 30000])
async def test_replay_pre_upgrade_quote(setup, case, monkeypatch, old_limit):
    from dataclasses import replace

    original = metered.Pilot.describe
    payload = dict(BODY, model=MODEL, max_charge=old_limit)
    async with start(setup, case, dict(PROFILE, max_charge_limit=30000)) as c:
        with monkeypatch.context() as legacy:
            legacy.setattr(
                metered.Pilot,
                "describe",
                lambda self: original(
                    replace(self, claude_timeout=180, call_ceiling=old_limit)
                ),
            )
            response = await c.post(PATH, json=payload)
            assert response.status == 402
            old = await response.json()
            assert old["terms"]["coding"]["timeout_seconds"] == 180
        gen = AsyncMock(return_value=result())
        monkeypatch.setattr(metered.Pilot, "generate", gen)
        setup[1].accept_clear_payment_with_change.return_value = session.change(
            30000, 18
        )
        headers = {
            "Idempotency-Key": "b" * 64,
            "X-Cashu": session.mint.token(30000, "old"),
            metered.QUOTE: old["quote"],
        }
        for _ in range(2):
            r = await c.post(PATH, json=payload, headers=headers)
            assert r.status == 200, await r.text()
        gen.assert_awaited_once()
