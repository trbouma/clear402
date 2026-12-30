"""No Google access or real credit keys."""

import json
import sqlite3
from contextlib import closing
from copy import deepcopy

import pytest
import test_session_inference as session
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_coding import BODY, FOLLOW
from test_sessions import CLOSE, OWNER, SPEND

from clear402 import gemini, hosted

setup = session.setup
case = session.case
pytestmark = pytest.mark.asyncio
PROFILE = {
    "source": "inference-mistral",
    "route_id": gemini.ROUTE,
    "model": gemini.MODEL,
    "operation": "coding",
    "input_per_million": 0,
    "cached_input_per_million": 0,
    "output_per_million": 1000000,
    "prompt_overhead": 256,
    "output_limit": 8192,
    "max_tender": 100000,
}
CHAT = session.CHAT
EXTRA = {"google": {"thought_signature": "opaque-test-signature"}}


def answer(tool=False):
    result = deepcopy(session.output(tool=tool))
    result["model"] = "gemini-3.1-flash-lite"
    if tool:
        result["choices"][0]["message"]["tool_calls"][0]["extra_content"] = EXTRA
    return result


async def test_gemini_tools(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("CLEAR402_GEMINI_API_KEY", "test-google")
    seen = []

    async def upstream(request):
        assert request.headers["Authorization"] == "Bearer test-google"
        assert "X-Cashu" not in request.headers
        data = await request.json()
        assert data["model"] == "gemini-3.1-flash-lite"
        assert data["reasoning_effort"] == "minimal"
        assert data["max_tokens"] == 75 - 5 * len(seen)
        if seen:
            call = data["messages"][-2]["tool_calls"][0]
            assert call["extra_content"] == EXTRA
            assert call["id"] == data["messages"][-1]["tool_call_id"] == "call_1"
        seen.append(data)
        return web.json_response(answer(len(seen) == 1))

    app = web.Application()
    app.router.add_post("/chat/completions", upstream)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [session.change(), session.change(70, 5, "last")]
    async with TestServer(app) as server:
        monkeypatch.setattr(
            hosted, "GEMINI_ENDPOINT", str(server.make_url("/")).rstrip("/")
        )
        async with session.multi(setup, case, PROFILE) as c:
            await session.fund(c)
            models = await (await c.get("/v1/models", headers=SPEND)).json()
            assert {m["id"] for m in models["data"]} == {gemini.MODEL, session.MODEL}
            page = await (await c.get("/sessions")).text()
            assert "Gemini 3.1 Flash-Lite" in page and "8,192 credits" in page
            assert gemini.MODEL in await (await c.get("/services")).text()
            body = dict(
                BODY,
                model=gemini.MODEL,
                stream=True,
                max_tokens=65536,
                reasoning_effort="low",
            )
            for overrides, hint in (
                ({"max_tokens": 65537}, "65536"),
                ({"max_completion_tokens": 50}, "only one"),
                ({"reasoning_effort": "private-test-string"}, "reasoning_effort"),
                ({"reasoning_effort": None}, "reasoning_effort"),
                ({"reasoning_effort": []}, "reasoning_effort"),
                ({"model": session.MODEL}, "Omit reasoning_effort"),
                ({"model": "unknown"}, "/v1/models"),
                ({"messages": []}, "messages"),
                (
                    {"messages": [{"role": "user", "content": [{"type": "image"}]}]},
                    "text content",
                ),
                ({"stream_options": {"include_usage": 1}}, "include_usage"),
                ({"tools": "private-test-string"}, "tool definitions"),
            ):
                r = await c.post(CHAT, json=dict(body, **overrides), headers=SPEND)
                assert r.status == 400
                detail = (await r.json())["error"]
                assert detail["code"] == "invalid_messages"
                assert hint in detail["message"]
                assert "private-test-string" not in detail["message"]
            assert not seen and pay.await_count == 0
            assert await session.balance(c) == (75, 0)
            r = await c.post(CHAT, json=body, headers=session.KEY)
            stream = await r.text()
            assert r.status == 200, stream
            assert "opaque-test-signature" not in stream and "call_1" not in stream
            chunks = [
                json.loads(line[6:])
                for line in stream.splitlines()
                if line.startswith("data: {")
            ]
            handle = next(
                x["choices"][0]["delta"]["tool_calls"][0]["id"]
                for x in chunks
                if x["choices"] and "tool_calls" in x["choices"][0]["delta"]
            )
            assert await session.balance(c) == (70, 0)
            # Different client preferences must replay the original paid turn.
            for effort in (
                "minimal",
                "low",
                "medium",
                "high",
                "xhigh",
                "max",
                "off",
                "none",
                "Low",
                None,
            ):
                replay = dict(body)
                if effort is None:
                    replay.pop("reasoning_effort")
                else:
                    replay["reasoning_effort"] = effort
                r = await c.post(CHAT, json=replay, headers=session.KEY)
                assert await r.text() == stream
            assert pay.await_count == len(seen) == 1
            assert await session.balance(c) == (70, 0)
            with closing(sqlite3.connect(setup[2])) as db:
                assert (
                    b"opaque-test-signature"
                    not in db.execute(
                        "SELECT sealed FROM gemini_tool_context"
                    ).fetchone()[0]
                )
            follow = deepcopy(dict(FOLLOW, model=gemini.MODEL))
            call = follow["messages"][-2]["tool_calls"][0]
            call["id"] = follow["messages"][-1]["tool_call_id"] = handle
            tampered = deepcopy(follow)
            tampered["messages"][-2]["tool_calls"][0]["function"]["arguments"] = "{}"
            assert (await c.post(CHAT, json=tampered, headers=SPEND)).status == 502
            assert await session.balance(c) == (70, 0)
            r = await c.post(CHAT, json=follow, headers=SPEND)
            assert r.status == 200, await r.text()
            assert await session.balance(c) == (65, 0)
            assert pay.await_count == len(seen) == 2
            assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 65


async def test_gemini_quotes(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.delenv("CLEAR402_GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        session.multi(setup, case, PROFILE)
    monkeypatch.setenv("CLEAR402_GEMINI_API_KEY", "synthetic")
    for bad in [
        {"output_limit": 8193},
        {"output_per_million": 0},
        {"route_id": "wrong"},
        {"operation": "chat"},
        {"pass_through": True},
    ]:
        with pytest.raises(ValueError):
            session.multi(setup, case, dict(PROFILE, **bad))
    async with session.multi(setup, case, PROFILE) as c:
        path = CHAT + "?route=" + gemini.ROUTE
        body = dict(BODY, model=gemini.MODEL, max_charge=8192)
        r = await c.post(path, json=body)
        assert r.status == 402, await r.text()
        terms = (await r.json())["terms"]
        assert terms["max_charge_limit"] == terms["max_tokens"] == 8192
        assert terms["coding"]["tools"] and terms["provider"] == "gemini"
        assert (await c.post(path, json=dict(body, max_charge=8193))).status == 400
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


async def test_gemini_recovery_after_restart(setup, case, monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setenv("CLEAR402_GEMINI_API_KEY", "synthetic")
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    gen = AsyncMock(return_value=answer(True))
    monkeypatch.setattr(session.metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), session.change()]
    body = dict(BODY, model=gemini.MODEL)
    async with session.multi(setup, case, PROFILE) as c:
        await session.fund(c)
        assert (await c.post(CHAT, json=body, headers=session.KEY)).status == 503
        assert await session.balance(c) == (0, 75)
    async with session.multi(setup, case, dict(PROFILE, paused=True)) as c:
        assert gemini.MODEL not in await (await c.get("/sessions")).text()
        assert (await c.post(session.RECOVER, headers=OWNER)).status == 200
        replay = await c.post(CHAT, json=body, headers=session.KEY)
        assert (
            replay.status == 200 and "opaque-test-signature" not in await replay.text()
        )
        assert await session.balance(c) == (70, 0)
        gen.assert_awaited_once()


async def test_gemini_failures_do_not_charge(setup, case, monkeypatch, caplog):
    monkeypatch.setenv("CLEAR402_GEMINI_API_KEY", "synthetic")
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    missing = answer(True)
    del missing["choices"][0]["message"]["tool_calls"][0]["extra_content"]
    invalid = answer()
    invalid["usage"]["total_tokens"] += 1
    results = iter(
        [
            web.Response(status=429, text="private quota data"),
            web.Response(status=503, text="private upstream data"),
            web.json_response(missing),
            web.json_response(invalid),
        ]
    )

    async def upstream(request):
        return next(results)

    app = web.Application()
    app.router.add_post("/chat/completions", upstream)
    async with TestServer(app) as server:
        monkeypatch.setattr(
            hosted, "GEMINI_ENDPOINT", str(server.make_url("/")).rstrip("/")
        )
        async with session.multi(setup, case, PROFILE) as c:
            await session.fund(c)
            for reason in ("rate_limited", "temporarily_unavailable", None, None):
                r = await c.post(
                    CHAT, json=dict(BODY, model=gemini.MODEL), headers=SPEND
                )
                assert r.status == 502
                assert r.headers.get("X-Clear402-Provider-Reason") == reason
                error = (await r.json())["error"]
                if reason:
                    assert error["code"] == "provider_unavailable"
                    phrase = {
                        "rate_limited": "rate limit reached",
                        "temporarily_unavailable": "temporarily unavailable",
                    }[reason]
                    assert phrase in error["message"]
                    assert "private" not in await r.text()
                else:
                    assert error["code"] == "coding_invalid_response"
                assert await session.balance(c) == (75, 0)
    assert "provider=gemini status=429 reason=rate_limited" in caplog.text
    assert "provider=gemini status=503 reason=temporarily_unavailable" in caplog.text
    assert "private quota data" not in caplog.text
    setup[1].accept_clear_payment_with_change.assert_not_awaited()
