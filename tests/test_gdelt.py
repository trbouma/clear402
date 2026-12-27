"""Isolated headline feed, real gateway routes and synthetic wallet settlement."""

import json
from email.utils import formatdate
from unittest.mock import AsyncMock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_agent_sdk import CHANGE, START
from test_briefings import ANSWER, PATH
from test_briefings import pilot as gateway_fixture  # noqa: F401
from test_service import headers

from clear402 import briefings, change, gdelt, hosted

WIRE = PATH + "-gdelt"


def feed():
    now = 1800000000

    def item(title, host="www.bbc.com", age=60):
        return (
            f"<item><title>{title}</title><link>https://{host}/{age}</link>"
            f"<pubDate>{formatdate(now - age, usegmt=True)}</pubDate></item>"
        )

    xml = (
        item("Baltic peace talks resume on Friday")
        + item("Baltic peace talks resume on Friday!", age=5)
        + item("Government proposes new budget", age=1801)
        + item("Government proposes another budget", age=-1)
        + item("Election scheduled for next week", "bbc.com.attacker.example")
        + item("President speaks about football", "dw.com")
        + item("Summit on tariffs begins Monday", "reuters.com")
    )
    return gdelt.parse(f"<rss><channel>{xml}</channel></rss>".encode(), now)


def test_filter_and_input_bounds():
    rows = feed()
    assert [r["publisher"] for r in rows] == ["bbc.com", "reuters.com"]
    assert rows[0]["title"].endswith("!")
    with pytest.raises(ValueError):
        gdelt.parse(b" " * (gdelt.MAX_BYTES + 1), 0)
    with pytest.raises(ValueError):
        gdelt.parse(b"<!DOCTYPE rss><rss/>", 0)
    repeated = [dict(rows[0], title=f"War talks {i}", url=str(i)) for i in range(40)]
    assert len(gdelt.select(repeated)) == 2


@pytest.mark.asyncio
async def test_isolation_and_freshness(request, monkeypatch):
    start, _ = request.getfixturevalue("gateway_fixture")
    fetch = AsyncMock(return_value=[])
    monkeypatch.setattr(gdelt, "collect", fetch)
    async with start() as c:
        assert (await c.get("/briefings/gdelt")).status == 404
        assert (await c.post(WIRE, json={})).status == 400
        original = await (await c.post(PATH, json={})).json()
        fetch.assert_not_called()
    async with start(gdelt=True, daily_mix=True) as c:
        assert (await c.post(WIRE, json={})).status == 503
        assert (await c.post(WIRE, json={})).status == 503
        fetch.assert_awaited_once()
        standard = await (await c.post(PATH, json={})).json()
        assert standard["model"] == briefings.MODEL
        assert standard["change"] == original["change"]
        assert (await c.get("/api/terms?route=daily-mix")).status == 200
        assert "/briefings/gdelt" in await (await c.get("/briefings")).text()
        html = await (await c.get("/briefings/gdelt")).text()
        assert gdelt.CREDIT in html and "clear402.world-brief-gdelt" in html
        assert "Mistral" not in html and "Nemotron" in html
        assert "/api/briefings/qr?route=world-brief-gdelt" in html
        assert "/v1/briefings?route=world-brief-gdelt" in html
        assert "__BRIEF_ROUTE__" not in html
        assert "/briefings/gdelt" in await (await c.get("/rates")).text()
        info = await (await c.get("/info")).json()
        assert info["links"]["gdelt"] == "/briefings/gdelt"
        assert info["services"]["briefings"]["offers"] == 2
        assert gdelt.MODEL in await (await c.get("/services")).text()
        models = await (await c.get("/v1/models?operation=briefings")).json()
        assert [r["id"] for r in models["data"]] == [briefings.MODEL, gdelt.MODEL]


@pytest.mark.asyncio
async def test_free_request_and_replay(request, monkeypatch):
    start, w = request.getfixturevalue("gateway_fixture")
    fetch = AsyncMock(return_value=feed())
    monkeypatch.setattr(gdelt, "collect", fetch)
    calls = []

    async def handler(req):
        body = await req.json()
        calls.append(body)
        assert body["model"] == gdelt.MODEL.split("://")[1]
        assert body["provider"]["max_price"] == {"prompt": 0, "completion": 0}
        assert (
            "cashuB" not in str(body)
            and "https://" not in body["messages"][1]["content"]
        )
        if len(calls) == 1:
            return web.Response(status=429)
        return web.json_response(
            {
                "model": body["model"],
                "usage": {"cost": 0},
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(ANSWER)},
                    }
                ],
            }
        )

    app = web.Application()
    app.router.add_post("/chat/completions", handler)
    async with TestServer(app) as server:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(server.make_url("/")).rstrip("/")
        )
        async with start(gdelt=True, price="2") as c:
            res = await c.post(WIRE, json={})
            assert res.status == 402
            terms = await res.json()
            assert (
                terms["price"] == 1
                and terms["model"] == gdelt.MODEL
                and terms["period"] == "30m"
            )
            assert (
                terms["change"]
                == (await (await c.get("/api/terms?route=world-brief-gdelt")).json())[
                    "change"
                ]
            )
            assert (
                terms["change"]["quote"]
                != (await (await c.post(PATH, json={})).json())["change"]["quote"]
            )
            body = {"edition_id": terms["edition_id"]}
            assert (await c.post(WIRE, json=body, headers=headers())).status == 502
            w.accept_pending_clear_receipt.assert_not_called()
            result = await (await c.post(WIRE, json=body, headers=headers())).json()
            assert result["settlement"] == "settled" and result["model"] == gdelt.MODEL
            assert result["attribution"] == gdelt.CREDIT
            assert "observed_at" in result["sources"][0]
    async with start(gdelt=True, price="2") as c:
        assert await (await c.post(WIRE, json=body, headers=headers())).json() == result
        w.accept_pending_clear_receipt.assert_awaited_once()
        assert len(calls) == 2


@pytest.mark.asyncio
async def test_change_with_recovery(request, monkeypatch):
    start, _ = request.getfixturevalue("gateway_fixture")
    monkeypatch.setattr(gdelt, "collect", AsyncMock(return_value=feed()))
    summarize = AsyncMock(return_value=ANSWER)
    monkeypatch.setattr(briefings, "summarize", summarize)
    async with start(gdelt=True) as c:
        offer = await (await c.post(WIRE, json={})).json()
        h = {
            "X-Cashu": START,
            "Idempotency-Key": "b" * 64,
            "X-Clear402-Change": offer["change"]["quote"],
        }
        body = {"edition_id": offer["edition_id"]}
        assert (await c.post(PATH, json=body, headers=h)).status == 409
        result = await (await c.post(WIRE, json=body, headers=h)).json()
        assert (
            result["payment"]["change_token"] == CHANGE
            and result["payment"]["charged"] == 1
        )
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        assert await (await c.post(WIRE, json=body, headers=h)).json() == result
        summarize.assert_awaited_once()


@pytest.mark.asyncio
async def test_bounded_public_feed(monkeypatch):
    async def serve(request):
        if request.path == "/redirect":
            raise web.HTTPFound("/ok")
        if request.path == "/large":
            return web.Response(body=b"x" * 2049)
        if request.path == "/broken":
            return web.Response(body=b"<foo>")
        return web.Response(
            text=f"<rss><channel><item><title>Government begins new peace talks</title><link>https://bbc.com/item</link><pubDate>{formatdate(1800000000, usegmt=True)}</pubDate></item></channel></rss>"
        )

    app = web.Application()
    app.router.add_get("/{path}", serve)
    monkeypatch.setattr(gdelt, "MAX_BYTES", 2048)
    async with TestServer(app) as server:
        for path in ("/redirect", "/large", "/broken", "/ok"):
            monkeypatch.setattr(gdelt, "FEED", str(server.make_url(path)))
            rows = await gdelt.collect(1800000000)
            assert bool(rows) == (path == "/ok")
