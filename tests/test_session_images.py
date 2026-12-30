"""Session image pilot. No real credits or external providers."""

import asyncio
import base64
import io
import sqlite3
from contextlib import closing
from unittest.mock import AsyncMock

import pytest
import test_session_inference as chat
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image
from test_sessions import CLOSE, OWNER, SPEND

from clear402 import hosted, metered
from clear402 import session_images as images

case = chat.case
setup = chat.setup
pytestmark = pytest.mark.asyncio
POST = images.POST
CAT = images.CATALOGUE
KEY = chat.KEY


def start(setup, case, price="5", rate=""):
    return setup[0](
        [chat.ROW],
        {chat.discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=getattr(case, "session_page", False),
        image_price=price,
        image_output_per_million=rate,
        inference_refresh_max="100000",
    )


def png(size=1024):
    out = io.BytesIO()
    Image.new("RGB", (size, size), "orange").save(out, "PNG")
    return out.getvalue()


async def order(c):
    r = await c.get(CAT, headers=SPEND)
    assert r.status == 200, await r.text()
    (offer,) = (await r.json())["data"]
    return {
        "model": offer["model"],
        "rate_version": offer["rate_version"],
        "prompt": "A picnic table",
    }


async def test_off(setup, case):
    async with start(setup, case, "") as c:
        assert (await c.post(POST)).status == 404
        assert "images" not in (await (await c.get("/info")).json())["services"]
    with closing(sqlite3.connect(setup[2])) as db:
        assert not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='session_images'"
        ).fetchone()


async def test_purchase_and_replay(setup, case, monkeypatch):
    calls = []
    raw = png()

    async def upstream(r):
        calls.append(await r.json())
        assert r.headers["Authorization"] == "Bearer OPENROUTER"
        assert "Idempotency-Key" not in r.headers
        return web.json_response(
            {
                "data": [
                    {
                        "b64_json": base64.b64encode(raw).decode(),
                        "media_type": "image/png",
                    }
                ]
            }
        )

    app = web.Application()
    app.router.add_post("/images/generations", upstream)
    pay = setup[1].accept_clear_payment_with_change
    pay.return_value = chat.change()
    async with TestServer(app) as server, start(setup, case) as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(server.make_url("/")).rstrip("/")
        )
        await chat.fund(c)
        body = await order(c)
        offer = (await (await c.get("/info")).json())["services"]["images"]["offer"]
        assert offer["rate_version"] == body["rate_version"] and offer["price"] == 5
        assert "Image generation" in await (await c.get("/services")).text()
        assert (
            images.MODEL not in await (await c.get("/v1/models", headers=SPEND)).text()
        )
        r = await c.post(POST, json=body, headers=KEY)
        assert r.status == 200, await r.text()
        result = await r.json()
        assert (
            result["receipt"]["charged"] == 5 and result["receipt"]["remaining"] == 70
        )
        assert base64.b64decode(result["data"][0]["b64_json"]) == raw
        assert calls == [
            dict(model="openai/gpt-image-2", prompt=body["prompt"], **images.SETTINGS)
        ]
        assert await chat.balance(c) == (70, 0)
        assert (
            await c.post(POST, json=dict(body, prompt="Changed"), headers=KEY)
        ).status == 409
        assert (await c.post(chat.CHAT, json=chat.TEXT, headers=KEY)).status == 409
    with closing(sqlite3.connect(setup[2])) as db:
        (sealed,) = db.execute("SELECT sealed FROM session_images").fetchone()
        assert raw not in sealed
    async with start(setup, case, "") as c:
        assert await (await c.post(POST, json=body, headers=KEY)).json() == result
        assert (
            await c.post(POST, json=body, headers={**KEY, "Idempotency-Key": "new"})
        ).status == 409
        assert (await c.post(CLOSE, headers=OWNER)).status == 200
        assert (await c.post(POST, json=body, headers=KEY)).status == 401
    pay.assert_awaited_once()


async def test_rejections(setup, case, monkeypatch):
    gen = AsyncMock()
    monkeypatch.setattr(images, "generate", gen)
    async with start(setup, case, "76") as c:
        await chat.fund(c)
        body = await order(c)
        for headers, status in [
            ({}, 401),
            (OWNER, 401),
            (SPEND, 400),
            ({**KEY, "X-Cashu": "fake"}, 400),
            (KEY, 402),
        ]:
            assert (await c.post(POST, json=body, headers=headers)).status == status
        for field in [
            {"n": 2},
            {"size": "4K"},
            {"prompt": ""},
            {"prompt": "x" * 1501},
            {"model": "other"},
        ]:
            assert (
                await c.post(POST, json={**body, **field}, headers=KEY)
            ).status == 400
        assert (
            await c.post(POST, json=dict(body, rate_version="0" * 64), headers=KEY)
        ).status == 409
        assert await chat.balance(c) == (75, 0)
    gen.assert_not_awaited()


async def test_exact(setup, case, monkeypatch):
    gen = AsyncMock(return_value=png())
    monkeypatch.setattr(images, "generate", gen)
    setup[1].accept_pending_clear_receipt.return_value.update(
        amount=75, mint=metered.MINT, unit=metered.UNIT
    )
    async with start(setup, case, "75") as c:
        await chat.fund(c)
        body = await order(c)
        for _ in range(2):
            assert (await c.post(POST, json=body, headers=KEY)).status == 200
        assert await chat.balance(c) == (0, 0)
        assert (
            await c.post(POST, json=body, headers={**KEY, "Idempotency-Key": "new"})
        ).status == 402
    gen.assert_awaited_once()


async def test_recovery(setup, case, monkeypatch):
    gen = AsyncMock(return_value=png())
    monkeypatch.setattr(images, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), chat.change()]
    async with start(setup, case) as c:
        await chat.fund(c)
        body = await order(c)
        assert (await c.post(POST, json=body, headers=KEY)).status == 503
        assert await chat.balance(c) == (0, 75)
    async with start(setup, case, "9") as c:
        assert (await c.post(chat.RECOVER, headers=OWNER)).status == 200
        assert await chat.balance(c) == (70, 0)
        result = await (await c.post(POST, json=body, headers=KEY)).json()
        assert result["receipt"]["charged"] == 5
    assert pay.await_args_list[0].args[1:] == pay.await_args_list[1].args[1:]
    gen.assert_awaited_once()


async def test_failure_and_concurrency(setup, case, monkeypatch):
    began, release = asyncio.Event(), asyncio.Event()

    async def fail(prompt):
        began.set()
        await release.wait()
        raise TimeoutError()

    gen = AsyncMock(side_effect=fail)
    monkeypatch.setattr(images, "generate", gen)
    async with start(setup, case) as c:
        await chat.fund(c)
        body = await order(c)
        first = asyncio.create_task(c.post(POST, json=body, headers=KEY))
        try:
            await asyncio.wait_for(began.wait(), 2)
            assert await chat.balance(c) == (0, 75)
            assert (await c.post(chat.CHAT, json=chat.TEXT, headers=KEY)).status == 409
            assert (await c.post(POST, json=body, headers=KEY)).status == 409
        finally:
            release.set()
        assert (await first).status == 504
        assert (await c.post(POST, json=body, headers=KEY)).status == 504
        assert await chat.balance(c) == (75, 0)
    gen.assert_awaited_once()
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


async def test_png_validation():
    assert (
        images.validate_image(
            {"data": [{"b64_json": base64.b64encode(png()).decode()}]}
        )
        == png()
    )
    for raw in [png(16), b"fake", png()[:-15], png() + b"junk"]:
        with pytest.raises(ValueError):
            images.validate_image(
                {"data": [{"b64_json": base64.b64encode(raw).decode()}]}
            )


async def test_other_session_credit_is_ineligible(setup, case):
    import json

    import test_session_independent as independent
    from test_sessions import BODY, CREATE, HEADERS

    credit = independent.CARE
    case.exchange_credit = credit
    group = chat.mint.group(case.path, credit, None)
    group["credits"][0]["session_funding"] = independent.OPTION
    async with setup[0](
        [chat.ROW],
        {chat.discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path + ".brazil",
        funding_routes=json.dumps([group]),
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        image_price="5",
    ) as c:
        body = dict(BODY, token=chat.mint.token(75, "old", credit=credit))
        assert (await c.post(CREATE, headers=HEADERS, json=body)).status == 200
        assert (await (await c.get(CAT, headers=SPEND)).json())["data"] == []
        assert (await c.post(POST, headers=KEY, json={})).status == 403
        assert await chat.balance(c) == (75, 0)


async def test_expiry_keeps_receipt_and_prevents_regeneration(setup, case, monkeypatch):
    from types import SimpleNamespace

    gen = AsyncMock(return_value=png())
    monkeypatch.setattr(images, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = chat.change()
    async with start(setup, case) as c:
        await chat.fund(c)
        body = await order(c)
        receipt = (await (await c.post(POST, headers=KEY, json=body)).json())["receipt"]
        monkeypatch.setattr(
            images, "time", SimpleNamespace(time=lambda: receipt["expires_at"] + 1)
        )
        r = await c.post(POST, headers=KEY, json=body)
        assert r.status == 410 and (await r.json())["receipt"] == receipt
        assert await chat.balance(c) == (70, 0)
    gen.assert_awaited_once()
    with closing(sqlite3.connect(setup[2])) as db, db:
        db.execute("UPDATE session_images SET expires=NULL")
    async with start(setup, case, ""):
        for _ in range(100):
            with closing(sqlite3.connect(setup[2])) as db:
                if not db.execute("SELECT 1 FROM session_images").fetchone():
                    break
            await asyncio.sleep(0.01)
        else:
            pytest.fail("expired image still stored")


async def test_provider_refusal_no_charge_and_no_redirect(setup, case, monkeypatch):
    paths = []

    async def upstream(request):
        paths.append(request.path)
        raise web.HTTPFound("/must-not-follow")

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", upstream)
    async with TestServer(app) as server, start(setup, case) as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(server.make_url("/")).rstrip("/")
        )
        await chat.fund(c)
        data = await order(c)
        for _ in range(2):
            assert (await c.post(POST, headers=KEY, json=data)).status == 502
        assert paths == ["/images/generations"]
        assert await chat.balance(c) == (75, 0)
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


async def test_pending_split_can_close_and_recover_after_pause(
    setup, case, monkeypatch
):
    gen = AsyncMock(return_value=png())
    monkeypatch.setattr(images, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), chat.change()]
    async with start(setup, case) as c:
        await chat.fund(c)
        body = await order(c)
        assert (await c.post(POST, json=body, headers=KEY)).status == 503
        assert (await c.post(CLOSE, headers=OWNER)).status == 202
        assert (await c.post(POST, json=body, headers=KEY)).status == 401
    async with start(setup, case, "") as c:
        assert (await c.post(chat.RECOVER, headers=OWNER)).status == 200
        r = await c.post(CLOSE, headers=OWNER)
        assert (await r.json())["refund"] == 70
    gen.assert_awaited_once()


async def test_output_metered_recovery_and_fixed_switch(setup, case, monkeypatch):
    raw = png()
    calls = []

    async def upstream(request):
        calls.append(await request.json())
        return web.json_response(
            {
                "data": [{"b64_json": base64.b64encode(raw).decode()}],
                "usage": {
                    "prompt_tokens": 99,
                    "completion_tokens": 2,
                    "total_tokens": 101,
                    "cost": 0.001,
                },
            }
        )

    app = web.Application()
    app.router.add_post("/images/generations", upstream)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), chat.change(charge=50)]
    async with TestServer(app) as server, start(setup, case, "75", "25000000") as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(server.make_url("/")).rstrip("/")
        )
        await chat.fund(c)
        body = await order(c)
        terms = (await (await c.get("/info")).json())["services"]["images"]["offer"]
        assert "price" not in terms and terms["max_charge"] == 75
        assert terms["rate_version"] == body["rate_version"]
        assert "25,000,000" in await (await c.get("/services")).text()
        assert (await c.post(POST, json=body, headers=KEY)).status == 503
        assert await chat.balance(c) == (0, 75)
    async with start(setup, case, "5") as c:
        assert (await c.post(chat.RECOVER, headers=OWNER)).status == 200
        assert await chat.balance(c) == (25, 0)
        result = await (await c.post(POST, json=body, headers=KEY)).json()
        assert base64.b64decode(result["data"][0]["b64_json"]) == raw
        receipt = result["receipt"]
        assert receipt["charged"] == 50 and receipt["remaining"] == 25
        assert receipt["terms"] == terms
        assert receipt["usage"] == {
            "prompt_tokens": 99,
            "completion_tokens": 2,
            "total_tokens": 101,
        }
        assert (
            await c.post(POST, json=body, headers={**KEY, "Idempotency-Key": "another"})
        ).status == 409
    assert len(calls) == 1
    assert pay.await_args_list[0].args[1:] == pay.await_args_list[1].args[1:]


async def test_missing_usage_no_charge(setup, case, monkeypatch):
    calls = []

    async def upstream(request):
        calls.append(await request.json())
        return web.json_response(
            {"data": [{"b64_json": base64.b64encode(png()).decode()}]}
        )

    app = web.Application()
    app.router.add_post("/images/generations", upstream)
    async with TestServer(app) as server, start(setup, case, "75", "25000000") as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(server.make_url("/")).rstrip("/")
        )
        await chat.fund(c)
        body = await order(c)
        for _ in range(2):
            r = await c.post(POST, json=body, headers=KEY)
            assert (
                r.status == 502
                and (await r.json())["error"]["code"] == "image_invalid_usage"
            )
        assert await chat.balance(c) == (75, 0)
    assert len(calls) == 1
    setup[1].accept_clear_payment_with_change.assert_not_awaited()


async def test_output_pricing():
    terms = {"output_per_million": 25000000, "max_charge": 5000}
    usage = {"prompt_tokens": 99, "completion_tokens": 196}
    assert images.charge(terms, usage) == 4900
    assert images.charge(terms, dict(usage, completion_tokens=201)) == 5000
    assert images.charge(dict(terms, output_per_million=500001), usage) == 99
    for bad in (
        None,
        {},
        dict(usage, total_tokens=2),
        dict(usage, prompt_tokens=-1),
        dict(usage, completion_tokens=True),
        dict(usage, completion_tokens=0),
    ):
        with pytest.raises(images.InvalidUsage):
            images.charge(terms, bad)


async def test_large_balance_image_replay(setup, case, monkeypatch):
    import test_session_page as page

    case.session_page = True
    gen = AsyncMock(return_value=png())
    monkeypatch.setattr(images, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = chat.change(100075)
    async with start(setup, case) as c:
        await page.direct(c, case)
        del case.inputs
        case.refresh_amount = 100075
        case.bad = {"token": chat.mint.token(100075, "replacement")}
        await page.add(
            c,
            {"amount": 100000, "token": chat.mint.token(100000, "incoming")},
            page.ORDER,
        )
        body = await order(c)
        for _ in range(2):
            r = await c.post(POST, json=body, headers=KEY)
            assert r.status == 200, await r.text()
        assert await chat.balance(c) == (100070, 0)
    gen.assert_awaited_once()
