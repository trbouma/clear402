"""Exercise the optional provider with a local server and synthetic notes."""

import pytest
import test_session_inference as session
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_coding import BODY
from test_sessions import SPEND

from clear402 import hosted, metered

setup = session.setup
case = session.case
pytestmark = pytest.mark.asyncio
KEY = "CLEAR402_CHEAPERINFERENCE_API_KEY"
PROFILE = {
    "source": "inference-mistral",
    "route_id": metered.CHEAPER_ROUTE,
    "model": hosted.CHEAPER_MODEL,
    "operation": "coding",
    "input_per_million": 0,
    "cached_input_per_million": 0,
    "output_per_million": 1000000,
    "prompt_overhead": 256,
    "output_limit": 8192,
    "max_tender": 100000,
}


async def test_profile_and_quote(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.delenv(KEY, raising=False)
    with pytest.raises(ValueError, match=KEY):
        session.multi(setup, case, PROFILE)
    monkeypatch.setenv(KEY, "synthetic")
    for bad in [
        {"model": "cheaperinference://other"},
        {"operation": "chat"},
        {"route_id": "wrong"},
        {"output_limit": 16384},
        {"pass_through": True},
    ]:
        with pytest.raises(ValueError):
            session.multi(setup, case, dict(PROFILE, **bad))
    async with session.multi(setup, case, PROFILE) as c:
        r = await c.post(
            session.CHAT + "?route=" + metered.CHEAPER_ROUTE,
            json=dict(BODY, model=hosted.CHEAPER_MODEL, max_charge=10000),
        )
        assert r.status == 402, await r.text()
        terms = (await r.json())["terms"]
        assert terms["provider"] == "cheaperinference" and terms["coding"]["tools"]
        assert terms["max_tokens"] == 8192
        assert terms["max_charge_limit"] == 10000
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


async def test_tools_and_replay(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv(KEY, "synthetic")
    seen = []

    async def upstream(request):
        assert request.headers["Authorization"] == "Bearer synthetic"
        assert "X-Cashu" not in request.headers
        body = await request.json()
        assert body["model"] == "qwen4-35b-a3b" and body["tools"]
        assert body["max_tokens"] == 75 and not body["stream"]
        assert "reasoning_effort" not in body
        seen.append(body)
        return web.json_response(dict(session.output(tool=True), model=body["model"]))

    app = web.Application()
    app.router.add_post("/v1/chat/completions", upstream)
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = session.change()
    async with TestServer(app) as server:
        monkeypatch.setattr(hosted, "CHEAPER_ENDPOINT", str(server.make_url("/v1")))
        async with session.multi(setup, case, PROFILE) as c:
            await session.fund(c)
            models = await (await c.get("/v1/models", headers=SPEND)).json()
            assert {m["id"] for m in models["data"]} == {
                session.MODEL,
                hosted.CHEAPER_MODEL,
            }
            assert "Cheaper Inference" in await (await c.get("/sessions")).text()
            for effort in ("low", "medium"):
                r = await c.post(
                    session.CHAT,
                    json=dict(
                        BODY,
                        model=hosted.CHEAPER_MODEL,
                        stream=True,
                        reasoning_effort=effort,
                        max_tokens=32768,
                    ),
                    headers=session.KEY,
                )
                text = await r.text()
                assert r.status == 200, text
                assert "tool_calls" in text and "[DONE]" in text
                assert await session.balance(c) == (70, 0)
            assert len(seen) == pay.await_count == 1


async def test_unavailable_and_invalid_usage_release_reservation(
    setup, case, monkeypatch
):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv(KEY, "synthetic")
    invalid = dict(session.output(), model="qwen4-35b-a3b")
    invalid["usage"]["total_tokens"] += 1
    results = iter(
        [web.Response(status=429), web.Response(status=503), web.json_response(invalid)]
    )

    async def upstream(request):
        return next(results)

    app = web.Application()
    app.router.add_post("/v1/chat/completions", upstream)
    async with TestServer(app) as server:
        monkeypatch.setattr(hosted, "CHEAPER_ENDPOINT", str(server.make_url("/v1")))
        async with session.multi(setup, case, PROFILE) as c:
            await session.fund(c)
            for reason in ("rate_limited", "temporarily_unavailable", None):
                r = await c.post(
                    session.CHAT,
                    json=dict(BODY, model=hosted.CHEAPER_MODEL),
                    headers=SPEND,
                )
                assert r.status == 502, await r.text()
                assert r.headers.get("X-Clear402-Provider-Reason") == reason
                assert await session.balance(c) == (75, 0)
    setup[1].accept_clear_payment_with_change.assert_not_awaited()
