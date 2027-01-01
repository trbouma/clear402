"""Local OpenRouter, Cheaper Inference, wallet and ClearCare mint doubles only."""

import base64
import io
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import test_funding as mint
import test_session_inference as pilot
import yaml
from aiohttp import web
from aiohttp.test_utils import TestServer
from PIL import Image
from test_coding import ASSISTANT, RESULT
from test_session_credits import create
from test_session_independent import CARE, OPTION
from test_sessions import CLOSE, OWNER, SPEND

from clear402 import hosted, metered
from clear402 import lingsante as ling

pytestmark = pytest.mark.asyncio
case = mint.case
setup = pilot.setup
EXAMPLE = (Path(__file__).resolve().parents[1] / "rates.example.yaml").read_text()
ROW = yaml.safe_load(
    EXAMPLE.split("#   - source: clearcare", 1)[1]
    .split("\n\n", 1)[0]
    .replace("\n#     ", "\n")
)
ROW["source"] = "clearcare"
MUSE = yaml.safe_load(
    EXAMPLE.rsplit("#   - source: clearcare", 1)[1].replace("\n#     ", "\n")
)
MUSE["source"] = "clearcare"
PATH = pilot.CHAT + "?route=" + ling.ROUTE


def start(setup, case, row=ROW, *extra):
    case.exchange_credit = case.qr_credit = CARE
    group = mint.group(case.path, CARE, None)
    group["credits"][0]["session_funding"] = OPTION
    return setup[0](
        [pilot.ROW, row, *extra],
        {pilot.discovery.sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path + ".brazil",
        funding_routes=json.dumps([group]),
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
    )


def picture(fmt="PNG", width=32):
    buf = io.BytesIO()
    Image.new("RGB", (width, 16), "green").save(buf, format=fmt)
    return (
        "data:image/"
        + fmt.lower()
        + ";base64,"
        + base64.b64encode(buf.getvalue()).decode()
    )


def request(url):
    parts = [
        {"type": "text", "text": "Describe the shape."},
        {"type": "image_url", "image_url": {"url": url}},
    ]
    return dict(
        pilot.TOOL_REQUEST,
        model=ling.MODEL,
        messages=[{"role": "user", "content": parts}],
    )


def change(amount, charge, label):
    result = pilot.change(amount, charge, label)
    result.mint, result.unit, result.keyset = CARE.mint, CARE.unit, CARE.keyset
    result.change_token = mint.token(amount - charge, label, credit=CARE)
    return result


@pytest.mark.parametrize("muse", [False, True])
async def test_session_vision_tools_followup_replay_and_refund(
    setup, case, monkeypatch, muse
):
    seen = []
    model = hosted.MUSE_MODEL if muse else ling.MODEL
    monkeypatch.setenv("CLEAR402_CHEAPERINFERENCE_API_KEY", "MUSE")
    rows = [dict(ROW, paused=True), MUSE] if muse else [ROW]

    async def upstream(r):
        data = await r.json()
        assert data["model"] == model.partition("://")[2]
        assert r.headers["Authorization"] == (
            "Bearer MUSE" if muse else "Bearer OPENROUTER"
        )
        if muse:
            assert data["zdr"] is True and data["reasoning"] == {"effort": "low"}
        else:
            assert "zdr" not in data and "reasoning" not in data
        assert data["max_tokens"] == 8192 and not data["stream"]
        seen.append(data)
        return web.json_response(
            dict(
                pilot.output(200 if len(seen) == 1 else 201, tool=len(seen) == 1),
                model=data["model"],
            )
        )

    provider = web.Application()
    provider.router.add_post("/chat/completions", upstream)
    setup[1].accept_clear_payment_with_change.side_effect = [
        change(75, 1, "first"),
        change(74, 2, "second"),
    ]
    async with TestServer(provider) as server, start(setup, case, *rows) as c:
        if muse:
            monkeypatch.setattr(
                hosted, "CHEAPER_ENDPOINT", str(server.make_url("/")).rstrip("/")
            )
            assert "Muse Spark 1.3" in await (await c.get("/sessions")).text()
            direct = dict(request(picture()), model=model, max_charge=41)
            url = pilot.CHAT + "?route=" + ling.MUSE_ROUTE
            r = await c.post(url, json=direct)
            assert r.status == 402, await r.text()
            assert (await r.json())["terms"]["max_tokens"] == 8192
            assert (await c.post(url, json=dict(direct, max_charge=42))).status == 400
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(server.make_url("/")).rstrip("/")
        )
        await create(c, CARE)
        (entry,) = (await (await c.get("/v1/models", headers=SPEND)).json())["data"]
        assert entry["id"] == model and entry["architecture"]["input_modalities"] == [
            "text",
            "image",
        ]
        (offer,) = entry["clear402"]
        assert offer["max_charge_limit"] == 41 and offer["unit"] == CARE.unit
        assert (
            offer["coding"]["tools"]
            and offer["coding"]["image_input"]["max_images"] == 1
        )
        assert (await c.post(pilot.CHAT, headers=SPEND, json=pilot.TEXT)).status == 400
        data = dict(request(picture()), model=model)
        r = await c.post(pilot.CHAT, headers=pilot.KEY, json=data)
        assert r.status == 200, await r.text()
        answer = await r.json()
        assert answer["choices"][0]["message"]["tool_calls"] == [pilot.CALL]
        assert seen[0]["messages"] == data["messages"]
        assert await pilot.balance(c) == (74, 0)
        assert (
            await (await c.post(pilot.CHAT, headers=pilot.KEY, json=data)).json()
            == answer
        )
        assert (
            await c.post(
                pilot.CHAT,
                headers=pilot.KEY,
                json=dict(request(picture("JPEG")), model=model),
            )
        ).status == 409
        follow = dict(data, messages=data["messages"] + [ASSISTANT, RESULT])
        r = await c.post(pilot.CHAT, headers=SPEND, json=follow)
        assert r.status == 200, await r.text()
        assert len(seen) == 2 and await pilot.balance(c) == (72, 0)
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 72


async def test_quotes_and_untrusted_images(setup, case):
    async with start(setup, case) as c:
        await create(c, CARE)
        for url in [
            "https://example.com/x",
            "file:///tmp/test",
            "data:image/png;base64,AA==",
            picture(width=1025),
            picture().replace("png", "jpeg"),
            picture() + "%",
            "data:image/png;base64," + "A" * 180000,
        ]:
            assert (
                await c.post(pilot.CHAT, headers=SPEND, json=request(url))
            ).status == 400
        data = request(picture())
        repeated = dict(data, messages=data["messages"] * 2)
        assert (await c.post(pilot.CHAT, headers=SPEND, json=repeated)).status == 400
        assert await pilot.balance(c) == (75, 0)
        terms = []
        for url in [picture(), picture("JPEG")]:
            r = await c.post(PATH, json=dict(request(url), max_charge=41))
            assert r.status == 402, await r.text()
            terms.append((await r.json())["terms"])
        assert terms[0]["request_digest"] != terms[1]["request_digest"]
        assert terms[0]["max_tokens"] == 8192
        assert (await c.post(PATH, json=dict(data, max_charge=42))).status == 400
        assert (await c.post(PATH, json=dict(data, max_charge=1))).status == 402
        assert (
            await c.post(PATH, json=dict(pilot.TEXT, model=ling.MODEL, max_charge=1))
        ).status == 402
        setup[1].accept_clear_payment_with_change.assert_not_called()


@pytest.mark.parametrize(
    "fields",
    [
        {"source": "inference-mistral"},
        {"session": False},
        {"operation": "chat"},
        {"max_tender": 1001},
        {"output_per_million": 5001},
        {"input_per_million": 1},
        {"output_limit": 8193},
        {"route_id": "other"},
        {"pass_through": True},
    ],
)
async def test_profile_rejects_mismatch(setup, case, fields):
    with pytest.raises(ValueError):
        start(setup, case, dict(ROW, **fields))


async def test_full_output_charge_and_small_budget(setup, case, monkeypatch):
    gen = AsyncMock(
        return_value=dict(pilot.output(8192), model=ling.MODEL.split("://")[1])
    )
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = change(75, 41, "full")
    async with start(setup, case) as c:
        await create(c, CARE)
        data = request(picture())
        small = await c.post(PATH, json=dict(data, max_charge=2))
        assert (await small.json())["terms"]["max_tokens"] == 400
        r = await c.post(pilot.CHAT, json=data, headers=pilot.KEY)
        assert r.status == 200, await r.text()
        assert await pilot.balance(c) == (34, 0)
        assert (await c.post(pilot.CHAT, json=data, headers=pilot.KEY)).status == 200
        gen.assert_awaited_once()


async def test_truncated_answer_releases_full_balance(setup, case, monkeypatch):
    result = dict(pilot.output(8192), model=ling.MODEL.split("://")[1])
    result["choices"][0]["finish_reason"] = "length"
    gen = AsyncMock(return_value=result)
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    async with start(setup, case) as c:
        await create(c, CARE)
        r = await c.post(pilot.CHAT, json=request(picture()), headers=pilot.KEY)
        assert r.status == 502
        assert (await r.json())["error"]["code"] == "coding_output_limit"
        assert await pilot.balance(c) == (75, 0)
        setup[1].accept_clear_payment_with_change.assert_not_called()


async def test_paused_recovery_no_redispatch(setup, case, monkeypatch):
    gen = AsyncMock(
        return_value=dict(pilot.output(4096), model=ling.MODEL.split("://")[1])
    )
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), change(75, 21, "final")]
    data = request(picture("JPEG"))
    async with start(setup, case, dict(ROW, output_limit=4096)) as c:
        await create(c, CARE)
        assert (await c.post(pilot.CHAT, json=data, headers=pilot.KEY)).status == 503
        assert await pilot.balance(c) == (0, 75)
    monkeypatch.setenv("CLEAR402_CHEAPERINFERENCE_API_KEY", "MUSE")
    async with start(setup, case, dict(ROW, paused=True), MUSE) as c:
        assert (await c.post(pilot.RECOVER, headers=OWNER)).status == 200
        assert await pilot.balance(c) == (54, 0)
        assert (await c.post(pilot.CHAT, json=data, headers=pilot.KEY)).status == 200
        assert (await c.post(pilot.CHAT, json=data, headers=SPEND)).status == 503
        gen.assert_awaited_once()


async def test_vision_does_not_extend_other_models(setup, case):
    async with start(setup, case) as c:
        r = await c.post(
            pilot.CHAT + "?route=" + pilot.ROW["route_id"],
            json=dict(request(picture()), model=pilot.MODEL, max_charge=21),
        )
        assert r.status == 400
        assert "Image input" in await (await c.get("/services")).text()
        assert "LingSante 3.1 Air VL" in await (await c.get("/sessions")).text()


def sized_png(size):
    # Valid private ancillary chunk to hit the byte boundary exactly.
    import zlib

    buf = io.BytesIO()
    Image.new("RGB", (32, 32), "green").save(buf, format="PNG")
    png = buf.getvalue()
    n = size - len(png) - 12
    payload = b"paDd" + bytes(n)
    chunk = n.to_bytes(4, "big") + payload + zlib.crc32(payload).to_bytes(4, "big")
    return (
        "data:image/png;base64,"
        + base64.b64encode(png[:-12] + chunk + png[-12:]).decode()
    )


async def test_image_boundary_direct_and_session(setup, case, monkeypatch):
    gen = AsyncMock(
        return_value=dict(pilot.output(200), model=ling.MODEL.split("://")[1])
    )
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = change(75, 1, "first")
    async with start(setup, case) as c:
        await create(c, CARE)
        over = request(sized_png(2097153))
        assert (await c.post(PATH, json=dict(over, max_charge=21))).status == 400
        assert (await c.post(pilot.CHAT, headers=SPEND, json=over)).status == 400
        gen.assert_not_awaited()
        data = request(sized_png(2097152))
        quote = await c.post(PATH, json=dict(data, max_charge=21))
        assert quote.status == 402
        terms = (await quote.json())["terms"]
        assert terms["coding"]["image_input"]["max_bytes"] == 2097152
        assert terms["coding"]["max_bytes"] == 3145728
        assert terms["input_bound"] < 12000
        r = await c.post(pilot.CHAT, headers=pilot.KEY, json=data)
        assert r.status == 200, await r.text()
        assert await pilot.balance(c) == (74, 0)
        gen.assert_awaited_once()


@pytest.mark.parametrize("legacy_images", [False, True])
async def test_legacy_image_quote_still_settles(
    setup, case, monkeypatch, legacy_images
):
    from dataclasses import replace

    from clear402.session_inference import SessionInference

    reserve = SessionInference.reserve

    def old_reserve(*args):
        with monkeypatch.context() as patch:
            group = SessionInference.group
            patch.setattr(
                SessionInference,
                "group",
                lambda self, credit: {
                    ling.MODEL: replace(
                        group(self, credit)[ling.MODEL],
                        limit=4096,
                        legacy_image_limits=legacy_images,
                    )
                },
            )
            return reserve(*args)

    monkeypatch.setattr(SessionInference, "reserve", old_reserve)
    gen = AsyncMock(
        return_value=dict(pilot.output(200), model=ling.MODEL.split("://")[1])
    )
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    setup[1].accept_clear_payment_with_change.return_value = change(75, 1, "first")
    async with start(setup, case) as c:
        await create(c, CARE)
        r = await c.post(pilot.CHAT, headers=pilot.KEY, json=request(picture()))
        assert r.status == 200, await r.text()
        assert await pilot.balance(c) == (74, 0)
        gen.assert_awaited_once()
        assert gen.await_args.args[-1] == 4096


@pytest.mark.parametrize("finish", ["length", "stop"])
async def test_muse_overrun_is_never_charged(setup, case, monkeypatch, finish):
    monkeypatch.setenv("CLEAR402_CHEAPERINFERENCE_API_KEY", "MUSE")
    result = dict(pilot.output(8258), model="muse-spark-1.3")
    result["choices"][0]["finish_reason"] = finish
    result["usage"]["completion_tokens_details"] = {"reasoning_tokens": 545}
    monkeypatch.setattr(metered.Pilot, "generate", AsyncMock(return_value=result))
    async with start(setup, case, MUSE) as c:
        await create(c, CARE)
        r = await c.post(
            pilot.CHAT,
            json=dict(request(picture()), model=hosted.MUSE_MODEL),
            headers=pilot.KEY,
        )
        assert r.status == 502, await r.text()
        assert await pilot.balance(c) == (75, 0)
        setup[1].accept_clear_payment_with_change.assert_not_called()
