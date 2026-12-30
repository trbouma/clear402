"""Funding without a model. Public asset identifiers, synthetic proofs and local sockets only."""

import json

import pytest
import test_funding as mint
import test_session_inference as pilot
from acorn.token_codec import cashub_to_bech32m
from test_sessions import BALANCE, BODY, CLOSE, CREATE, HEADERS, OWNER, SPEND

from clear402 import funding as f

case = mint.case
setup = pilot.setup
pytestmark = pytest.mark.asyncio
CARE = f.Policy(
    "https://clear.safebox.dev",
    "cmu-000f9493cb4bc7f6",
    "0158adaf66b8f8e007cf4056ec66c02ef1acfba8676fb87c274bc545ed95367ba2",
)
TERMS = {"mint": CARE.mint, **mint.selector(CARE)}
NAME = "ClearCare - for Healthcare"
OPTION = {"name": NAME, "allow_without_models": True}
TOP = "/v1/session/topup"
ORDER = {**SPEND, "Idempotency-Key": "5" * 64}


def start(setup, case, option=OPTION, *, qr=True, standalone=False):
    case.exchange_credit = case.qr_credit = CARE
    group = mint.group(case.path, CARE, f.RECEIVER if qr else None)
    if option is not None:
        group["credits"][0]["session_funding"] = option
    return setup[0](
        [] if standalone else [pilot.ROW],
        {pilot.discovery.sheet.MISTRAL: pilot.hosted.MISTRAL_SMALL},
        funding_socket="" if standalone else case.path + ".brazil",
        funding_routes=json.dumps([group]),
        funding_tokens=True,
        sessions=True,
        session_inference=True,
        session_page=True,
    )


@pytest.mark.parametrize(
    "option",
    [
        None,
        {},
        False,
        dict(OPTION, name=" "),
        dict(OPTION, allow_without_models=1),
        dict(OPTION, extra=True),
    ],
)
async def test_pin_requires_explicit_permission(setup, case, option):
    with pytest.raises(ValueError):
        start(setup, case, option)
    assert not case.called


async def test_clearcare_without_meter(setup, case):
    token = cashub_to_bech32m(mint.token(75, "old", credit=CARE))
    body = dict(BODY, token=token)
    async with start(setup, case, qr=False) as c:
        info = await (await c.get("/info")).json()
        assert any(x["unit"] == CARE.unit for x in info["funding_credits"])
        assert all(x["unit"] != CARE.unit for x in info["routes"])
        html = await (await c.get("/sessions")).text()
        assert NAME in html and 'data-models="0" data-limit="1000" data-qr="0"' in html
        assert "No compatible models are available" in html
        assert case.path not in html
        inspected = await c.post("/v1/session/inspect", json={"token": token})
        assert await inspected.json() == dict(TERMS, amount=75)
        for bad in [
            mint.token(1001, "large", credit=CARE),
            mint.token(75, "wrong", credit=mint.OTHER),
        ]:
            assert (
                await c.post(CREATE, headers=HEADERS, json=dict(BODY, token=bad))
            ).status == 400
        assert not case.called
        created = await c.post(CREATE, headers=HEADERS, json=body)
        assert created.status == 200, await created.text()
        session = await created.json()
        assert session["available"] == 75 and session["unit"] == CARE.unit
        before = list(case.called)
        models = await c.get("/v1/models", headers=SPEND)
        assert models.status == 200 and await models.json() == {
            "object": "list",
            "data": [],
        }
        assert (
            await c.post(pilot.CHAT, headers=pilot.KEY, json=pilot.TEXT)
        ).status == 400
        assert (await c.post(CLOSE, headers=SPEND)).status == 403
        assert await pilot.balance(c) == (75, 0)
        for bad in [mint.OLD, mint.token(950, "large", credit=CARE)]:
            amount = 75 if bad == mint.OLD else 950
            assert (
                await c.post(TOP, headers=ORDER, json={"token": bad, "amount": amount})
            ).status == 400
        assert before == case.called
        case.inputs = []
        case.refresh_amount = 85
        case.bad = {"token": mint.token(85, "combined", credit=CARE)}
        order = {"token": mint.token(10, "more", credit=CARE), "amount": 10}
        receipt = await (await c.post(TOP, headers=ORDER, json=order)).json()
        assert (
            receipt["available"] == 85
            and receipt["session_id"] == session["session_id"]
        )
    before = list(case.called)
    async with start(setup, case, qr=False) as c:
        assert await (await c.post(TOP, headers=ORDER, json=order)).json() == receipt
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 85 and f.inspect(refund["token"], CARE)[0] == 85
        assert (await c.get(BALANCE, headers=SPEND)).status == 401
    async with start(setup, case, qr=False) as c:
        assert await (await c.post(CLOSE, headers=OWNER)).json() == refund
        assert case.called == before


async def test_clearcare_qr_survives_restart(setup, case):
    case.session_page = True
    case.refresh_amount = 100
    case.request = mint.qr(credit=CARE)
    case.incoming = mint.token(100, "qr", credit=CARE)
    path = "/v1/session/fund"
    data = {"amount": 100, "credit": TERMS, "api_key_hash": BODY["api_key_hash"]}
    async with start(setup, case) as c:
        qr = await (await c.post(path, headers=OWNER, json=data)).json()
        assert qr["unit"] == CARE.unit and qr["status"] == "UNPAID" and qr["qr"]
    async with start(setup, case) as c:
        case.status = "PAID"
        assert (await (await c.post(path, headers=OWNER, json={})).json())[
            "status"
        ] == "PAID"
        ready = await (await c.post(path, headers=OWNER, json={})).json()
        assert ready["available"] == 100 and ready["unit"] == CARE.unit
        assert await pilot.balance(c) == (100, 0)
        refund = await (await c.post(CLOSE, headers=OWNER)).json()
        assert refund["refund"] == 100 and f.inspect(refund["token"], CARE)[0] == 100


async def test_only_independent_sessions_configured(setup, case):
    async with start(setup, case, standalone=True, qr=False) as c:
        info = await (await c.get("/info")).json()
        (credit,) = info["funding_credits"]
        assert credit["session_funding"] == OPTION
        assert NAME in await (await c.get("/services")).text()
        html = await (await c.get("/sessions")).text()
        assert NAME in html and "No compatible models" in html
        body = dict(BODY, token=mint.token(75, "only", credit=CARE))
        assert (await c.post(CREATE, headers=HEADERS, json=body)).status == 200
        assert await pilot.balance(c) == (75, 0)
        assert (await (await c.get("/v1/models", headers=SPEND)).json())["data"] == []
        assert (await (await c.post(CLOSE, headers=OWNER)).json())["refund"] == 75


async def test_same_key_can_discover_a_later_offer_and_withdraw_after_removal(
    setup, case
):
    import test_session_credits as credits

    pin = credits.SECOND
    case.exchange_credit = pin
    case.extra = [mint.group(case.path, pin, f.RECEIVER)]
    case.extra[0]["credits"][0]["session_funding"] = dict(OPTION, name="Future credit")
    async with credits.start(setup, case, []) as c:
        original = await credits.create(c, pin)
        assert (await (await c.get("/v1/models", headers=SPEND)).json())["data"] == []
    async with credits.start(setup, case, [credits.SECOND_ROW]) as c:
        (model,) = (await (await c.get("/v1/models", headers=SPEND)).json())["data"]
        assert model["clear402"][0]["unit"] == pin.unit
        assert await (await c.get(BALANCE, headers=SPEND)).json() == original
    async with credits.start(setup, case, []) as c:
        assert (await (await c.get("/v1/models", headers=SPEND)).json())["data"] == []
        result = await (await c.post(CLOSE, headers=OWNER)).json()
        assert f.inspect(result["token"], pin)[0] == 75
