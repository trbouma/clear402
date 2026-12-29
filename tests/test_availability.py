"""Private Ollama inventory and offline payment handling with synthetic proofs."""

import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_coding import BODY
from test_funding import token
from test_metered_coding import response, split
from test_metered_sheet import (
    CANCEL,
    LOCAL_CODING,
    MISTRAL,
    MISTRAL_BODY,
    MISTRAL_ROW,
    PATH,
    boumster_row,
    receipt,
)
from test_metered_sheet import setup as sheet_setup

from clear402 import availability, hosted, metered

setup = sheet_setup
pytestmark = pytest.mark.asyncio
CHAT = boumster_row("7b")
CODING = LOCAL_CODING
ROUTES = {MISTRAL: hosted.MISTRAL_SMALL}


@asynccontextmanager
async def monitored(start, monkeypatch):
    state = {"models": [], "mode": "ok"}

    async def tags(request):
        assert not request.query and not request.headers.get("X-Cashu")
        if state["mode"] == "stalled":
            await asyncio.sleep(0.3)
        if state["mode"] == "redirect":
            raise web.HTTPFound("/healthy")
        if state["mode"] == "invalid":
            return web.Response(text="{")
        return web.json_response(
            {"models": [{"name": r["model"]} for r in state["models"]]}
        )

    app = web.Application()
    app.router.add_get("/api/tags", tags)
    app.router.add_get("/healthy", tags)
    monkeypatch.setattr(availability, "INTERVAL", 0.02)
    monkeypatch.setattr(availability, "TIMEOUT", 0.12)
    monkeypatch.delenv("CLEAR402_BOUMSTER_MONITOR")
    async with TestServer(app) as server:
        monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", str(server.make_url("/")))
        async with start([MISTRAL_ROW, CHAT, CODING], ROUTES) as c:
            yield c, state


async def wait_for(c, text):
    async with asyncio.timeout(4):
        while True:
            page = await (await c.get("/services")).text()
            if text in page:
                return page
            await asyncio.sleep(0.01)


async def test_inventory_per_model_and_restore(setup, monkeypatch):
    start, w, _ = setup
    async with monitored(start, monkeypatch) as (c, state):
        await wait_for(c, "Offline")
        fixed = await (await c.get("/v1/models")).json()
        state["models"] = [CHAT]
        page = await wait_for(c, "Online")
        assert "Offline" in page and CODING["model"] in page
        assert "127.0.0.1" not in page
        assert (await (await c.get("/info")).json())["services"]["metered"][
            "offers"
        ] == 2
        state["models"] = [CHAT, CODING]
        await wait_for(c, 'href="#metered-coding"')
        live = await (await c.get("/info")).json()
        assert live["services"]["metered-coding"]["offers"] == 1
        for mode in ("stalled", "redirect", "invalid"):
            state["mode"] = mode
            await wait_for(c, "Offline")
            services = (await (await c.get("/info")).json())["services"]
            assert (
                "metered-coding" not in services and services["metered"]["offers"] == 1
            )
            assert (await (await c.get("/v1/models?operation=metered-coding")).json())[
                "data"
            ] == []
            assert CHAT["model"] not in await (await c.get("/rates")).text()
            assert await (await c.get("/v1/models")).json() == fixed
            assert (await c.get("/health")).status == 200
            assert (
                await c.post(PATH + MISTRAL_ROW["route_id"], json=MISTRAL_BODY)
            ).status == 402
            state["mode"] = "ok"
            await wait_for(c, 'href="#metered-coding"')
            assert await (await c.get("/info")).json() == live
    w.accept_clear_payment_with_change.assert_not_awaited()


async def test_offline_blocks_new_work_preserves_replay_and_cancel(setup, monkeypatch):
    start, w, _ = setup
    generate = AsyncMock(return_value=dict(response(), model=CODING["model"]))
    monkeypatch.setattr(metered.coding, "generate", generate)
    w.accept_clear_payment_with_change.return_value = split(100000, 49, "settled")
    async with monitored(start, monkeypatch) as (c, state):
        state["models"] = [CHAT, CODING]
        await wait_for(c, 'href="#metered-coding"')
        path = PATH + CODING["route_id"]
        body = dict(BODY, model=CODING["model"], max_charge=761)
        q = await (await c.post(path, json=body)).json()
        h = receipt(q)
        h["X-Cashu"] = token(100000, "first")
        paid = await c.post(path, json=body, headers=h)
        assert paid.status == 200
        saved = await paid.json()
        chat_path = PATH + CHAT["route_id"]
        chat = dict(MISTRAL_BODY, model=CHAT["model"])
        other = receipt(await (await c.post(chat_path, json=chat)).json())
        other["Idempotency-Key"] = "b" * 64
        other["X-Cashu"] = token(1024, "second")
        state["models"] = []
        await wait_for(c, "Offline")
        for url, data, headers in [
            (path, body, {}),
            (chat_path, chat, {}),
            (chat_path, chat, other),
        ]:
            r = await c.post(url, json=data, headers=headers)
            assert (
                r.status == 502
                and r.headers["X-Clear402-Failure"] == "provider_unavailable"
            )
            assert "X-Cashu" not in r.headers
        assert await (await c.post(path, json=body, headers=h)).json() == saved
        assert (await c.post(CANCEL + CHAT["route_id"], headers=other)).status == 200
        state["models"] = [CHAT, CODING]
        await wait_for(c, 'href="#metered-coding"')
        assert (await c.post(chat_path, json=chat, headers=other)).status == 409
        assert (await (await c.post(path, json=body)).json())["terms"][
            "rate_version"
        ] == q["terms"]["rate_version"]
    generate.assert_awaited_once()
    assert (
        len(
            {
                call.args[1]
                for call in w.accept_clear_payment_with_change.await_args_list
            }
        )
        == 1
    )
