"""World Brief through the real gateway with synthetic reports and payments."""

import json
import time
from email.utils import formatdate
from unittest.mock import AsyncMock

import pytest
from acorn.acorn import Acorn, Keys
from acorn.clear_split import ClearSplitResult
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from test_agent_sdk import CHANGE, START, P
from test_completions import INFERENCE, MODEL
from test_qr import payment, relay, status, ticket
from test_service import headers, wallet

from clear402 import briefings as b
from clear402 import change, create_app, gdelt, hosted
from clear402.qr import Checkout
from clear402.settlement import receiver_cipher

pytestmark = pytest.mark.asyncio
PATH = "/v1/briefings?route=world-brief"
QR = "/api/briefings/qr?route=world-brief"
FEED = "https://news.example/rss"
STORY = {
    "region": "Baltic",
    "development": "Ferries resumed service.",
    "analysis": "Travel may be easier.",
    "source_ids": ["s1"],
}
ANSWER = {"items": [STORY]}


def rss(now):
    items = "".join(
        f"<item><title>Ferry news</title><description>&lt;p&gt;Service resumed&lt;/p&gt;</description><link>https://news.example/{age}</link><pubDate>{formatdate(now - age, usegmt=True)}</pubDate></item>"
        for age in (30, 86400, -50)
    )
    return f"<rss><channel>{items}</channel></rss>".encode()


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "test")
    monkeypatch.setattr("clear402.unspent", AsyncMock(return_value=True))
    monkeypatch.setattr(change, "eligible", AsyncMock(return_value=True))
    monkeypatch.setattr(Checkout, "run", AsyncMock())
    now = int(time.time())
    monkeypatch.setattr(
        b, "fetch", AsyncMock(return_value=b.parse_feed(rss(now), FEED, now))
    )
    w = wallet()
    w.pubkey_hex = "a" * 64
    w.accept_clear_payment_with_change.return_value = ClearSplitResult(
        P.mint, P.unit, P.keyset, 2, 1, 1, "proof", "history", CHANGE
    )

    def start(
        source=INFERENCE.route_id,
        feeds=FEED,
        price="",
        receiver=None,
        daily_mix=False,
        gdelt=False,
    ):
        app = create_app(
            INFERENCE,
            receiver or w,
            tmp_path / "db",
            routes={INFERENCE: MODEL},
            names={INFERENCE: "Inference Credits"},
            cipher=receiver_cipher("test"),
            early=True,
            change_limits="" if receiver else "inference-mistral=10",
            change_secret="test",
            daily_mix=daily_mix,
            briefing_gdelt=gdelt,
            briefing_source=source,
            briefing_feeds=feeds,
            briefing_price=price,
            qr=bool(receiver),
        )
        return TestClient(TestServer(app))

    return start, w


async def offer(c):
    response = await c.post(PATH, json={})
    assert response.status == 402 and response.headers["X-Cashu"]
    data = await response.json()
    assert data["reports"] == 1 and data["model"] == MODEL
    return data


async def test_isolation_and_rss(pilot):
    start, w = pilot
    async with start("") as c:
        assert (await c.get("/briefings")).status == 404
        assert (await c.post(PATH, json={})).status == 404
        original = await (await c.get("/v1/models")).json()
    for args in (
        {"source": "unknown"},
        {"feeds": "http://example.org"},
        {"price": "0"},
    ):
        with pytest.raises(ValueError):
            start(**args)
    async with start(feeds=FEED + ",https://two.example/feed", price="2") as c:
        assert await (await c.get("/v1/models")).json() == original
        assert "briefings" in await (await c.get("/")).text()
        assert "World Brief" in await (await c.get("/briefings")).text()
        assert (await c.post(QR, json={})).status == 404
        assert (
            await c.post("/api/chat?route=world-brief", json={"message": "hi"})
        ).status == 400
        assert (await c.post(PATH, json={"url": FEED})).status == 400
        assert (await offer(c))["price"] == 2
        await offer(c)
        assert b.fetch.await_count == 2
        w.stage_pasted_clear_token.assert_not_called()


async def test_no_reports(pilot):
    start, w = pilot
    b.fetch.return_value = []
    async with start() as c:
        assert (await c.post(PATH, json={})).status == 503
        assert (
            await c.post(PATH, json={"edition_id": "e" * 64}, headers=headers())
        ).status == 410
        w.stage_pasted_clear_token.assert_not_called()


async def test_exact_openrouter_and_replay(pilot, monkeypatch):
    start, w = pilot
    calls = []

    async def handler(request):
        body = await request.json()
        calls.append(body)
        assert body["model"] == MODEL.split("://")[1]
        reports = json.loads(body["messages"][1]["content"])
        assert reports[0]["excerpt"] == "Service resumed"
        assert "url" not in reports[0] and "cashuB" not in str(body)
        result = (
            ANSWER if len(calls) > 1 else {"items": [dict(STORY, source_ids=["s2"])]}
        )
        return web.json_response(
            {
                "model": body["model"],
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(result)},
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
        async with start() as c:
            body = {"edition_id": (await offer(c))["edition_id"]}
            assert (await c.post(PATH, json=body, headers=headers())).status == 502
            w.stage_pasted_clear_token.assert_not_called()
            result = await (await c.post(PATH, json=body, headers=headers())).json()
            assert result["settlement"] == "settled" and result["items"] == [STORY]
            assert set(result["sources"][0]) == {"id", "publisher", "published_at"}
            assert "news.example" not in json.dumps(result)
    async with start() as c:
        assert await (await c.post(PATH, json=body, headers=headers())).json() == result
        assert len(calls) == 2
        w.accept_pending_clear_receipt.assert_awaited_once()


async def test_change(pilot, monkeypatch):
    start, _ = pilot
    monkeypatch.setattr(b, "summarize", AsyncMock(return_value=ANSWER))
    async with start() as c:
        data = await offer(c)
        body = {"edition_id": data["edition_id"]}
        h = {
            "X-Cashu": START,
            "Idempotency-Key": "a" * 64,
            "X-Clear402-Change": data["change"]["quote"],
        }
        result = await (await c.post(PATH, json=body, headers=h)).json()
        assert result["payment"]["change_token"] == CHANGE
        assert result["payment"]["charged"] == 1
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        assert await (await c.post(PATH, json=body, headers=h)).json() == result
        b.summarize.assert_awaited_once()


@pytest.mark.parametrize("valid", [True, False])
@pytest.mark.parametrize("wire", [False, True])
async def test_paid_qr_restart(pilot, monkeypatch, valid, wire):
    if wire:
        monkeypatch.setattr(
            gdelt,
            "collect",
            AsyncMock(
                return_value=[
                    {
                        "publisher": "bbc.com",
                        "observed_at": b.utc(time.time()),
                        "title": "Peace talks resume in the Baltic",
                        "id": "s1",
                    }
                ]
            ),
        )
    start, _ = pilot
    w = Acorn(
        nsec=Keys().private_key_bech32(),
        home_relay=relay,
        relays=[relay],
        mints=[INFERENCE.mint],
    )
    for name in (
        "sweep_clear_transfers",
        "get_clear_receipts",
        "accept_pending_clear_receipt",
        "get_clear_transaction_history",
    ):
        setattr(w, name, AsyncMock())
    monkeypatch.setattr(
        b, "summarize", AsyncMock(return_value=ANSWER if valid else {"items": []})
    )
    async with start(receiver=w, gdelt=wire) as c:
        q = c.app.cleanup_ctx[-1].__self__
        data = (
            await (await c.post(PATH + "-gdelt", json={})).json()
            if wire
            else await offer(c)
        )
        assert data["qr"]
        body = {"edition_id": data["edition_id"]}
        order = await (
            await c.post(QR + "-gdelt" if wire else QR, json=body, headers=ticket)
        ).json()
        assert order["matrix"] and order["edition_id"] == body["edition_id"]
        assert not await q.dispatch()
        b.summarize.assert_not_called()
        payment(w, order["reference"])
        await q.collect()
        await q.collect()
        assert (await status(c))["state"] == "paid"
    async with start(receiver=w, gdelt=wire) as c:
        q = c.app.cleanup_ctx[-1].__self__
        if wire and valid:
            b.summarize.side_effect = [gdelt.RateLimited(), ANSWER]
            await q.dispatch()
            assert (await status(c))["state"] == "retry"
            await c.post("/api/qr/retry", headers=ticket, json={})
        await q.dispatch()
        result = await status(c)
        if valid:
            assert json.loads(result["detail"])["items"] == [STORY]
        else:
            assert result["state"] == "review"
        assert not await q.dispatch()
        assert b.summarize.await_count == (2 if wire and valid else 1)
        if wire:
            assert b.summarize.call_args.kwargs["wire"]


async def test_bounded_rss_download():
    now = int(time.time())

    async def serve(request):
        match request.path:
            case "/redirect":
                raise web.HTTPFound("/ok")
            case "/xml":
                return web.Response(
                    body=b'<!DOCTYPE rss [<!ENTITY x "story">]><rss><channel>&x;</channel></rss>'
                )
            case "/oversize":
                return web.Response(body=rss(now) + b" " * b.MAX_BYTES)
            case "/bad":
                return web.Response(body=b"<rss>")
            case _:
                return web.Response(body=rss(now))

    app = web.Application()
    app.router.add_get("/{path}", serve)
    async with TestServer(app) as server, b.ClientSession() as client:
        for path in ("/redirect", "/xml", "/oversize", "/bad"):
            assert await b.fetch(client, str(server.make_url(path)), now) == []
        reports = await b.fetch(client, str(server.make_url("/ok")), now)
        assert len(reports) == 1 and reports[0]["url"].endswith("/30")


async def test_offer_expiry_and_invalid_tender(pilot, monkeypatch):
    start, w = pilot
    monkeypatch.setattr(b, "summarize", AsyncMock())
    async with start() as c:
        data = await offer(c)
        body = {"edition_id": data["edition_id"]}
        assert (await c.post(PATH, json=body, headers=headers(u="sat"))).status == 400
        monkeypatch.setattr(
            b, "time", type("Clock", (), {"time": lambda: time.time() + 301})
        )
        assert (await c.post(PATH, json=body, headers=headers())).status == 410
        b.summarize.assert_not_called()
        w.stage_pasted_clear_token.assert_not_called()


@pytest.mark.parametrize(
    "link", ["https://example.org", "example.org/news", "www.example.org"]
)
async def test_no_links_in_brief(link):
    with pytest.raises(ValueError):
        b.validate({"items": [dict(STORY, analysis=link)]}, [{"id": "s1"}])


async def test_compact_generation_and_retry(pilot, monkeypatch):
    start, w = pilot
    long = {"items": [dict(STORY, analysis="x" * 57)]}
    with pytest.raises(b.TooLong):
        b.validate(
            {"items": [dict(STORY, development="a " * 23 + "b")] * 3}, [{"id": "s1"}]
        )
    monkeypatch.setattr(
        b, "summarize", AsyncMock(side_effect=[long, long, long, ANSWER])
    )
    async with start() as c:
        data = await offer(c)
        assert (data["max_words"], data["max_line_chars"]) == (60, 64)
        body = {"edition_id": data["edition_id"]}
        assert (await c.post(PATH, json=body, headers=headers())).status == 502
        w.stage_pasted_clear_token.assert_not_called()
        result = await (await c.post(PATH, json=body, headers=headers())).json()
        assert result["items"] == [STORY]
        assert b.summarize.call_args.kwargs == {"shorten": True}
        w.accept_pending_clear_receipt.assert_awaited_once()
