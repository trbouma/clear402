"""Synthetic trusted mint discovery through a private Unix socket."""

import json

import pytest
import test_funding as mint
import test_session_inference as pilot
from acorn.token_codec import cashub_to_bech32m
from test_session_independent import CARE, NAME, ORDER, TERMS, TOP
from test_sessions import BODY, CLOSE, CREATE, HEADERS, OWNER, SPEND

from clear402 import funding as f
from clear402.session_credits import trusted

case = mint.case
setup = pilot.setup
pytestmark = pytest.mark.asyncio
ROW = {
    "id": CARE.keyset,
    "unit": CARE.unit,
    "friendly_name": NAME,
    "active": True,
    "final_expiry": None,
    "input_fee_ppk": 0,
    "public_listing": True,
}
TOKEN = mint.token(75, "initial", credit=CARE)
DATA = dict(BODY, token=cashub_to_bech32m(TOKEN))


def start(setup, case, rows=None, *, standalone=False):
    case.exchange_credit = CARE
    case.keysets = [ROW] if rows is None else rows
    return setup[0](
        [] if standalone else [pilot.ROW],
        {pilot.discovery.sheet.MISTRAL: pilot.hosted.MISTRAL_SMALL},
        funding_socket="" if standalone else case.path + ".brazil",
        session_mints=json.dumps([{"mint": CARE.mint, "socket": case.path}]),
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
    )


async def test_discovered_lifecycle(setup, case):
    async with start(setup, case) as c:
        info = await (await c.get("/info")).json()
        (offer,) = (o for o in info["funding_credits"] if o["unit"] == CARE.unit)
        assert info["services"]["funding"]["offers"] == 2
        assert offer["session_funding"] == {"name": NAME, "allow_without_models": True}
        assert (
            "quote" not in offer
            and "split" not in offer
            and offer["refresh"] == f.TOKEN_PATHS["refresh"]
        )
        assert case.path not in json.dumps(info)
        assert NAME in await (await c.get("/sessions")).text()
        assert NAME in await (await c.get("/services")).text()
        assert await (
            await c.post("/v1/session/inspect", json={"token": TOKEN})
        ).json() == dict(TERMS, amount=75)
        assert case.called == ["/v1/info", "/v1/keysets"]
        created = await c.post(CREATE, headers=HEADERS, json=DATA)
        assert created.status == 200, await created.text()
        assert (await created.json())["available"] == 75
        assert (await (await c.get("/v1/models", headers=SPEND)).json())["data"] == []
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 400
        case.inputs = []
        case.refresh_amount = 85
        case.bad = {"token": mint.token(85, "updated", credit=CARE)}
        extra = {"token": mint.token(10, "extra", credit=CARE), "amount": 10}
        assert (await (await c.post(TOP, headers=ORDER, json=extra)).json())[
            "available"
        ] == 85
    case.fail = "/v1/keysets"
    async with start(setup, case) as c:
        assert len((await (await c.get("/info")).json())["funding_credits"]) == 1
        before = case.called.copy()
        assert (await (await c.post(TOP, headers=ORDER, json=extra)).json())[
            "available"
        ] == 85
        assert await pilot.balance(c) == (85, 0)
        reply = await (await c.post(CLOSE, headers=OWNER)).json()
        assert reply["refund"] == 85 and f.inspect(reply["token"], CARE)[0] == 85
        assert case.called == before


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [ROW, ROW],
        [dict(ROW, active=False)],
        [dict(ROW, input_fee_ppk=1)],
        [dict(ROW, id=mint.OTHER.keyset)],
        [dict(ROW, unit="sat")],
        [dict(ROW, active=1)],
    ],
)
async def test_unverified_never_submitted(setup, case, rows):
    async with start(setup, case, rows) as c:
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 400
        assert (
            await c.post("/v1/session/inspect", json={"token": TOKEN})
        ).status == 400
        assert case.called == ["/v1/info", "/v1/keysets"]


async def test_mint_only_and_untrusted_token(setup, case):
    async with start(setup, case, standalone=True) as c:
        untrusted = f.Policy("https://not-allowed.example", CARE.unit, CARE.keyset)
        bad = dict(BODY, token=mint.token(75, "other", credit=untrusted))
        assert (await c.post(CREATE, headers=HEADERS, json=bad)).status == 400
        assert case.called == ["/v1/info", "/v1/keysets"]
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 200
        assert await pilot.balance(c) == (75, 0)


async def test_invalid_trust_bindings(case):
    pin = f.Destination(f.CREDIT, case.path)
    for entry in [
        {"mint": CARE.mint, "socket": case.path},
        {"mint": CARE.mint, "socket": "relative"},
        {"mint": f.CREDIT.mint, "socket": case.path + ".other"},
    ]:
        with pytest.raises(ValueError):
            trusted(json.dumps([entry]), {"static": pin})


async def test_refresh_catalogue_without_restart(setup, case, monkeypatch):
    import asyncio

    from clear402 import session_credits

    monkeypatch.setattr(session_credits, "INTERVAL", 0.02)
    async with start(setup, case, []) as c:

        async def wait_for_count(count):
            async with asyncio.timeout(3):
                while True:
                    info = await (await c.get("/info")).json()
                    if len(info["funding_credits"]) == count:
                        return
                    await asyncio.sleep(0.01)

        await wait_for_count(1)
        case.keysets = [ROW]
        await wait_for_count(2)
        case.keysets = [dict(ROW, active=False)]
        await wait_for_count(1)
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 400
        assert not case.keys


async def test_lost_exchange_replays_with_same_retry_after_delisting(setup, case):
    case.fail = "/v1/token/refresh"
    async with start(setup, case) as c:
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 503
    case.fail = ""
    case.mode = "drain"
    async with start(setup, case, []) as c:
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 200
        assert await pilot.balance(c) == (75, 0)
        assert len(case.keys) == 2 and case.keys[0] == case.keys[1]
        assert (
            await c.post(
                TOP,
                headers=ORDER,
                json={"amount": 1, "token": mint.token(1, "more", credit=CARE)},
            )
        ).status != 200
        assert len(case.keys) == 2
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 75


async def test_private_credit_does_not_leak_to_public_catalogue(setup, case):
    async with start(
        setup, case, [dict(ROW, public_listing=False)], standalone=True
    ) as c:
        for path in ("/info", "/services", "/sessions"):
            page = await (await c.get(path)).text()
            assert CARE.unit not in page and NAME not in page
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 200


async def test_mint_mismatch_blocks_new_funding(setup, case, monkeypatch):
    original = f.upstream

    async def wrong(socket, path, *args):
        reply = await original(socket, path, *args)
        if path == "/v1/info":
            reply["mint_url"] = f.CREDIT.mint
        return reply

    monkeypatch.setattr(f, "upstream", wrong)
    async with start(setup, case) as c:
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 400
        assert case.called == ["/v1/info"]


async def test_only_refresh_advertised_for_new_public_credit(setup, case):
    headers = {"Idempotency-Key": "d" * 64}
    async with start(setup, case) as c:
        assert (
            await c.post(
                f.TOKEN_PATHS["split"],
                headers=headers,
                json={"token": TOKEN, "amount": 1},
            )
        ).status == 400
        assert (
            await c.post(
                f.TOKEN_PATHS["checkstate"], json={**mint.selector(CARE), "Ys": []}
            )
        ).status == 400
        assert case.called == ["/v1/info", "/v1/keysets"]
        refreshed = await c.post(
            f.TOKEN_PATHS["refresh"], headers=headers, json={"token": TOKEN}
        )
        assert refreshed.status == 200
        assert f.inspect((await refreshed.json())["token"], CARE)[0] == 75


async def test_trust_does_not_replace_explicit_pins(setup, case):
    case.exchange_credit = CARE
    case.keysets = [ROW]
    group = mint.group(case.path, CARE)
    group["credits"][0]["session_funding"] = {
        "name": "Operator label",
        "allow_without_models": True,
    }
    async with setup[0](
        [],
        {pilot.discovery.sheet.MISTRAL: pilot.hosted.MISTRAL_SMALL},
        funding_routes=json.dumps([group]),
        funding_tokens=True,
        sessions=True,
        session_mints=json.dumps([{"mint": CARE.mint, "socket": case.path}]),
    ) as c:
        (offer,) = (await (await c.get("/info")).json())["funding_credits"]
        assert offer["session_funding"]["name"] == "Operator label"
        assert offer["split"] == f.TOKEN_PATHS["split"]
        assert (await c.post(CREATE, headers=HEADERS, json=DATA)).status == 200
