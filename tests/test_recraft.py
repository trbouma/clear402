"""Local-only Recraft tests with synthetic SVGs, wallet and provider."""

import base64
from unittest.mock import AsyncMock

import pytest
import test_session_images as png
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_sessions import OWNER, SPEND

from clear402 import hosted, qwen3, recraft

case = png.case
setup = png.setup
chat = png.chat
pytestmark = pytest.mark.asyncio
CAT = png.CAT + "?format=svg"
RAW = b'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 2048 2048"><path fill="rgb(22,33,44)" transform="translate(0,0)" d="M 0 0 L 4 4 L 8 1 Z"/></svg>'


def start(setup, case, cap="75", rate="100000", price=""):
    return setup[0](
        [chat.ROW],
        {chat.discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        svg_cap=cap,
        svg_rate=rate,
        image_price=price,
        inference_refresh_max="100000",
    )


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("CLEAR402_CHEAPERINFERENCE_API_KEY", "synthetic")


async def order(c):
    r = await c.get(CAT, headers=SPEND)
    assert r.status == 200, await r.text()
    (offer,) = (await r.json())["data"]
    assert (
        offer["model"] == recraft.MODEL
        and offer["tokenizer_sha256"] == qwen3.TOKENIZER_SHA256
    )
    return {
        "model": offer["model"],
        "rate_version": offer["rate_version"],
        "prompt": "An emblem",
    }


async def test_settings_and_price(setup, case, monkeypatch):
    for cap, rate in [
        ("", "100000"),
        ("5", ""),
        ("10001", "1"),
        ("20", "0"),
        ("20", "0.1"),
    ]:
        with pytest.raises(ValueError):
            start(setup, case, cap, rate)
    async with start(setup, case, "1000") as c:
        await chat.fund(c)
        terms = (await (await c.get("/info")).json())["services"]["vectors"]["offer"]
        for n, cost in [(1, 1), (10, 1), (11, 2), (7611, 762), (10001, 1000)]:
            assert recraft.charge(terms, {"svg_tokens": n}) == cost
        assert (
            await c.post(png.POST, headers=png.KEY, json=await order(c))
        ).status == 402
        assert await chat.balance(c) == (75, 0)
    monkeypatch.delenv("CLEAR402_CHEAPERINFERENCE_API_KEY")
    with pytest.raises(ValueError, match="CHEAPERINFERENCE_API_KEY"):
        start(setup, case)


async def test_discovery_billing_and_replay(setup, case, monkeypatch):
    calls = []

    async def upstream(r):
        assert r.headers["Authorization"] == "Bearer synthetic"
        assert "X-Cashu" not in r.headers and "Idempotency-Key" not in r.headers
        calls.append(await r.json())
        return web.json_response(
            {
                "data": [{"b64_json": base64.b64encode(RAW).decode()}],
                "usage": {"completion_tokens": 0},
            }
        )

    app = web.Application()
    app.router.add_post("/images/generations", upstream)
    n = len(qwen3.tokenizer().encode(RAW.decode(), add_special_tokens=False).ids)
    price = (n + 9) // 10
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = chat.change(75, price)
    async with TestServer(app) as server, start(setup, case, price="5") as c:
        monkeypatch.setattr(
            hosted, "CHEAPER_ENDPOINT", str(server.make_url("/")).rstrip("/")
        )
        assert (await c.get(CAT)).status == 401
        await chat.fund(c)
        assert (await png.order(c))["model"] == png.images.MODEL
        body = await order(c)
        services = (await (await c.get("/info")).json())["services"]
        assert services["vectors"]["catalogue"] == CAT
        assert services["vectors"]["offer"]["rate_version"] == body["rate_version"]
        assert services["images"]["offer"]["model"] == png.images.MODEL
        assert "Recraft V4" in await (await c.get("/services")).text()
        assert (
            recraft.MODEL not in await (await c.get("/v1/models", headers=SPEND)).text()
        )
        assert (
            await c.post(
                png.POST,
                headers=png.KEY,
                json=dict(body, rate_version=(await png.order(c))["rate_version"]),
            )
        ).status == 409
        assert (
            await c.post(png.POST, headers=png.KEY, json=dict(body, style="photo"))
        ).status == 400
        r = await c.post(png.POST, headers=png.KEY, json=body)
        assert r.status == 200, await r.text()
        result = await r.json()
        assert result["receipt"]["charged"] == price
        assert result["receipt"]["usage"] == {"svg_tokens": n}
        assert result["data"] == [
            {"b64_json": base64.b64encode(RAW).decode(), "media_type": "image/svg+xml"}
        ]
        assert await chat.balance(c) == (75 - price, 0)
        assert (
            await c.post(png.POST, headers=png.KEY, json=await png.order(c))
        ).status == 409
    async with png.start(setup, case) as c:
        assert (await (await c.get(CAT, headers=SPEND)).json())["data"] == []
        assert (
            await (await c.post(png.POST, headers=png.KEY, json=body)).json() == result
        )
    assert calls == [
        {
            "model": "recraft-v4",
            "prompt": "An emblem",
            "style": "vector_illustration",
            "n": 1,
            "response_format": "b64_json",
        }
    ]
    pay.assert_awaited_once()


async def test_recover_after_repricing(setup, case, monkeypatch):
    gen = AsyncMock(return_value=(RAW, recraft.validate(RAW)))
    monkeypatch.setattr(recraft, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), chat.change()]
    async with start(setup, case, "5") as c:
        await chat.fund(c)
        body = await order(c)
        assert (await c.post(png.POST, headers=png.KEY, json=body)).status == 503
        assert await chat.balance(c) == (0, 75)
    async with start(setup, case, "55", "500000") as c:
        assert (await c.post(chat.RECOVER, headers=OWNER)).status == 200
        result = await (await c.post(png.POST, headers=png.KEY, json=body)).json()
        assert result["receipt"]["charged"] == 5
        assert result["receipt"]["terms"]["rate_version"] == body["rate_version"]
        assert await chat.balance(c) == (70, 0)
    gen.assert_awaited_once()


async def test_unsafe_or_raster_output(setup, case, monkeypatch):
    for raw in [
        png.png(),
        RAW.replace(b"M 0 0 L 4 4 L 8 1 Z", b"M L Z"),
        b"<!DOCTYPE svg>" + RAW,
        RAW.replace(b"<path", b'<path onclick="alert(1)"'),
        RAW.replace(b"</svg>", b"<script>alert(1)</script></svg>"),
        RAW.replace(b"</svg>", b'<image href="data:image/png;base64,AAA="/></svg>'),
        RAW.replace(b"rgb(22,33,44)", b"url(https://example.org/a)"),
        RAW.replace(b"<path", b"<foreignObject"),
        RAW[: RAW.index(b"<path")] + b"</svg>",
    ]:
        with pytest.raises(ValueError):
            recraft.validate(raw)
    calls = []

    async def upstream(r):
        calls.append(r.path)
        return web.json_response(
            {"data": [{"b64_json": base64.b64encode(png.png()).decode()}]}
        )

    app = web.Application()
    app.router.add_post("/images/generations", upstream)
    async with TestServer(app) as server, start(setup, case) as c:
        monkeypatch.setattr(
            hosted, "CHEAPER_ENDPOINT", str(server.make_url("/")).rstrip("/")
        )
        await chat.fund(c)
        body = await order(c)
        for _ in range(2):
            assert (await c.post(png.POST, headers=png.KEY, json=body)).status == 502
        assert await chat.balance(c) == (75, 0)
    assert len(calls) == 1
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


async def test_exact_capped_svg(setup, case, monkeypatch):
    gen = AsyncMock(return_value=(RAW, recraft.validate(RAW)))
    monkeypatch.setattr(recraft, "generate", gen)
    setup[1].accept_pending_clear_receipt.return_value.update(
        amount=75, mint=png.metered.MINT, unit=png.metered.UNIT
    )
    async with start(setup, case, "75", "2000000") as c:
        await chat.fund(c)
        body = await order(c)
        for _ in range(2):
            r = await c.post(png.POST, json=body, headers=png.KEY)
            assert r.status == 200, await r.text()
            assert (await r.json())["receipt"]["charged"] == 75
        assert await chat.balance(c) == (0, 0)
    gen.assert_awaited_once()
