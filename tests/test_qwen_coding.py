"""Offline OpenRouter coding, payment and replay using synthetic Inference Credits."""

from copy import deepcopy
from unittest.mock import AsyncMock

import pytest
import test_metered
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_coding import ASSISTANT, FOLLOW, reply
from test_funding import token
from test_metered import KEY
from test_metered_coding import DISCOVERY, FIRST, PASS_HEADERS, response, split

from clear402 import coding, hosted
from clear402 import metered as m

case = test_metered.case
pytestmark = pytest.mark.asyncio
PATH = "/v1/chat/completions?route=" + m.QWEN_ROUTE
CANCEL = "/v1/payments/cancel?route=" + m.QWEN_ROUTE
ROW = {
    "source": m.SOURCE,
    "route_id": m.QWEN_ROUTE,
    "model": m.QWEN_MODEL,
    "operation": "coding",
    "input_per_token": 1,
    "output_per_token": 1,
    "prompt_overhead": 256,
    "output_limit": 16384,
    "max_tender": 100000,
    "pass_through": True,
}
BODY = dict(FIRST, model=m.QWEN_MODEL, max_charge=10000, max_tokens=16384)


async def headers(client, body):
    r = await client.post(PATH, json=body, headers=PASS_HEADERS)
    assert r.status == 402
    q = await r.json()
    assert q["terms"]["max_charge_limit"] == 10000
    return {
        **PASS_HEADERS,
        m.QUOTE: q["quote"],
        KEY: "a" * 64,
        "X-Cashu": token(62294, "initial"),
    }


async def test_qwen_tool_charge_and_paused_replay(case, monkeypatch):
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "fake")
    seen = []

    async def upstream(request):
        data = await request.json()
        seen.append(data)
        assert request.headers["Authorization"] == "Bearer fake"
        assert not {KEY, "X-Cashu", m.QUOTE, m.MODE_HEADER}.intersection(
            request.headers
        )
        assert data["model"] == "qwen/qwen3-coder" and data["stream"] is False
        assert data["max_tokens"] == 16384 and "max_charge" not in data
        return web.json_response(
            dict(response(i=3578, o=4256), model="qwen/qwen3-coder")
        )

    app = web.Application()
    app.router.add_post("/chat/completions", upstream)
    case.split.return_value = split(62294, 7834, "qwen")
    case.split.return_value.change_token = token(54460, "qwen")
    async with case.start(coding_overhead="256") as c:
        old = await (await c.get(DISCOVERY)).json()
        fixed = await (await c.get("/v1/models")).json()
    async with (
        TestServer(app) as srv,
        case.start(coding_overhead="256", metered_sheet=[ROW]) as c,
    ):
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(srv.make_url("/")).rstrip("/")
        )
        deep, qwen = (await (await c.get(DISCOVERY)).json())["data"]
        directory = await (await c.get("/info")).json()
        coding = directory["services"]["metered-coding"]
        assert coding["catalogue"] == DISCOVERY and coding["offers"] == 2
        page = await (await c.get("/services")).text()
        assert qwen["model"] in page and "1,000,000 input" in page
        assert deep == old["data"][0]
        assert fixed == await (await c.get("/v1/models")).json()
        assert qwen["provider"] == "openrouter" and qwen["model"] == m.QWEN_MODEL
        assert qwen["coding"]["sealed_tool_context"] is False
        assert qwen["input_per_million"] == qwen["output_per_million"] == 1000000
        assert (await c.post(PATH, json=BODY)).status == 402
        for bad in [
            FIRST,
            dict(BODY, max_charge=10001),
            dict(BODY, clear402_context=True),
        ]:
            assert (await c.post(PATH, json=bad, headers=PASS_HEADERS)).status == 400
        h = await headers(c, BODY)
        assert (
            await c.post(PATH, json=dict(BODY, max_tokens=8192), headers=h)
        ).status == 409
        result = await (await c.post(PATH, json=BODY, headers=h)).json()
        assert (
            result["payment"]["charged"] == 7834
            and result["payment"]["change"] == 54460
        )
        assert result["choices"][0]["message"] == ASSISTANT
        assert (await c.post(CANCEL, headers=h)).status == 409
    async with case.start(metered_sheet=[dict(ROW, paused=True)]) as c:
        assert (await c.post(PATH, json=BODY, headers=PASS_HEADERS)).status == 400
        assert await (await c.post(PATH, json=BODY, headers=h)).json() == result
    assert len(seen) == 1
    original, replay = case.split.await_args_list
    assert original.args[1:] == replay.args[1:]
    assert original.kwargs == replay.kwargs
    assert original.kwargs["request_digest"] == original.args[1]


async def test_qwen_large_context_cap_and_cancel(case, monkeypatch):
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "fake")
    generate = AsyncMock(
        return_value=dict(
            response(reply(ASSISTANT, "length")), model="qwen/qwen3-coder"
        )
    )
    monkeypatch.setattr(coding, "generate", generate)
    follow = deepcopy(dict(FOLLOW, model=m.QWEN_MODEL, max_charge=10000))
    follow["messages"][-1]["content"] = "x" * 130000
    async with case.start(rates="", metered_sheet=[ROW]) as c:
        h = await headers(c, follow)
        r = await c.post(PATH, json=follow, headers=h)
        assert (
            r.status == 502 and r.headers["X-Clear402-Failure"] == "coding_output_limit"
        )
        assert (await (await c.post(CANCEL, headers=h)).json())["charged"] == 0
        assert (await c.post(PATH, json=follow, headers=h)).status == 409
    case.split.assert_not_awaited()
    for bad in [
        dict(ROW, output_per_token=2),
        dict(ROW, model="openrouter://wrong"),
        dict(ROW, pass_through=1),
        dict(ROW, max_tender=100001),
    ]:
        with pytest.raises(ValueError):
            case.start(metered_sheet=[bad])


@pytest.mark.parametrize("output, charge", [(100, 1400), (3000, 10000)])
async def test_cached_qwen_cap_and_replay(case, monkeypatch, output, charge):
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "fake")
    body = dict(response(i=11000, o=output), model="qwen/qwen3-coder")
    body["usage"]["prompt_tokens_details"] = {
        "cached_tokens": 10000,
        "extra": "private",
    }
    generate = AsyncMock(return_value=body)
    monkeypatch.setattr(coding, "generate", generate)
    row = dict(ROW, cached_input_per_token=0, output_per_token=4)
    case.split.return_value = split(62294, charge, "discount")
    case.split.return_value.change_token = token(62294 - charge, "discount")
    async with case.start(rates="", metered_sheet=[row]) as c:
        page = await (await c.get("/services")).text()
        assert "0 cached input" in page and "4,000,000 output" in page
        h = await headers(c, BODY)
        result = await (await c.post(PATH, json=BODY, headers=h)).json()
        assert result["metering"]["pricing"] == "metered-v2"
        assert result["payment"]["charged"] == charge
        assert result["payment"]["change"] == 62294 - charge
        assert result["usage"]["prompt_tokens_details"] == {"cached_tokens": 10000}
    async with case.start(rates="", metered_sheet=[ROW]) as c:
        assert await (await c.post(PATH, json=BODY, headers=h)).json() == result
    generate.assert_awaited_once()


@pytest.mark.parametrize(
    "mode,output,charge",
    [
        ({}, 267, 1068),
        ({}, 2500, 10000),
        (PASS_HEADERS, 267, 1068),
        (PASS_HEADERS, 16384, 10000),
    ],
)
async def test_output_only_qwen(case, monkeypatch, mode, output, charge):
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "fake")
    row = dict(
        ROW, input_per_million=0, cached_input_per_million=0, output_per_million=4000000
    )
    del row["input_per_token"], row["output_per_token"]
    for bad in [dict(row, output_per_million=0), dict(row, cached_input_per_million=1)]:
        with pytest.raises(ValueError):
            case.start(rates="", metered_sheet=[bad])
    body = dict(response(i=320, o=output), model="qwen/qwen3-coder")
    body["usage"]["prompt_tokens_details"] = {"cached_tokens": 100}
    generate = AsyncMock(return_value=body)
    monkeypatch.setattr(coding, "generate", generate)
    case.split.return_value = split(62294, charge, "output")
    case.split.return_value.change_token = token(62294 - charge, "output")
    async with case.start(rates="", metered_sheet=[row]) as c:
        q = await (await c.post(PATH, json=BODY, headers=mode)).json()
        assert q["terms"]["max_tokens"] == (16384 if mode else 2500)
        assert q["terms"]["max_charge"] == 10000
        h = {
            **mode,
            m.QUOTE: q["quote"],
            KEY: "a" * 64,
            "X-Cashu": token(62294, "initial"),
        }
        result = await (await c.post(PATH, json=BODY, headers=h)).json()
        assert result["payment"]["charged"] == charge
        assert result["payment"]["change"] == 62294 - charge
        assert await (await c.post(PATH, json=BODY, headers=h)).json() == result
    generate.assert_awaited_once()
