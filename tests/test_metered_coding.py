"""Exercise metered tool turns with a local BTC provider and disposable proofs."""

import json
import sqlite3
from contextlib import closing
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import test_metered
from aiohttp import ClientConnectionError, web
from aiohttp.test_utils import TestServer
from test_coding import ASSISTANT, BODY, FOLLOW, RESULT, reply
from test_metered import KEY, MODEL, token
from test_metered import PATH as TEXT

from clear402 import coding, hosted
from clear402 import metered as m

case = test_metered.case
pytestmark = pytest.mark.asyncio
PATH = "/v1/chat/completions?route=" + m.CODING_ROUTE
CANCEL = "/v1/payments/cancel?route=" + m.CODING_ROUTE
DISCOVERY = "/v1/models?operation=metered-coding"
FIRST = dict(BODY, model=m.MODEL, max_charge=10)
NEXT = dict(FOLLOW, model=m.MODEL, max_charge=7)


def response(choice=None, i=320, o=97):
    return {
        "model": MODEL,
        **deepcopy(choice or reply()),
        "usage": {"prompt_tokens": i, "completion_tokens": o, "total_tokens": i + o},
    }


async def quote(c, body=FIRST, payment=None, key="a"):
    r = await c.post(PATH, json=body)
    assert r.status == 402 and r.headers["Cache-Control"] == "no-store"
    q = await r.json()
    return {KEY: key * 64, "X-Cashu": payment or token(10), m.QUOTE: q["quote"]}, q[
        "terms"
    ]


def split(received, charged, secret):
    return SimpleNamespace(
        mint=m.MINT,
        unit=m.UNIT,
        keyset=m.KEYSET,
        received=received,
        charged=charged,
        change=received - charged,
        proof_event_id=secret,
        change_token=token(received - charged, secret),
    )


async def test_discovery_and_fixed_text_isolation(case):
    async with case.start() as c:
        assert (await (await c.get(DISCOVERY)).json())["data"] == []
        assert (await c.post(PATH, json=FIRST)).status == 400
        text = await (await c.get("/v1/models?operation=metered")).json()
        fixed = await (await c.get("/v1/models")).json()
    async with case.start(coding_overhead="512") as c:
        assert await (await c.get("/v1/models?operation=metered")).json() == text
        assert await (await c.get("/v1/models")).json() == fixed
        (offer,) = (await (await c.get(DISCOVERY)).json())["data"]
        assert offer["route_id"] == m.CODING_ROUTE and offer["coding"]["tools"]
        assert offer["prompt_overhead"] == 512 and offer["coding"]["max_tokens"] == 2048
        assert (await c.post(TEXT, json=FIRST)).status == 400
        h, t = await quote(c)
        assert t["rate_version"] == offer["rate_version"]
        assert t["input_bound"] == 512 + len(
            coding.canonical(dict(BODY, model=m.MODEL)).encode()
        )
        assert t["max_tokens"] == min(
            2048, (10000000 - 1000 * t["input_bound"]) // 4000
        )
        assert (await c.post(PATH, json=dict(FIRST, max_charge=1))).status == 400
        assert (
            await c.post(PATH, json=FIRST, headers={**h, "X-Clear402-Change": "bad"})
        ).status == 400
        for body in [
            dict(FIRST, temperature=0),
            dict(FIRST, max_tokens=16),
            dict(FIRST, tool_choice="none"),
            dict(FIRST, tools=[], tool_choice=None),
            dict(FIRST, max_charge=9),
        ]:
            assert (await c.post(PATH, json=body, headers=h)).status in (400, 409)
        changed = deepcopy(FIRST)
        changed["tools"][0]["function"]["description"] = "Read a different file"
        assert (await c.post(PATH, json=changed, headers=h)).status == 409
        for invalid in [
            dict(FIRST, stream=True),
            dict(FIRST, model="openrouter://test"),
            dict(NEXT, messages=NEXT["messages"][:-1]),
            dict(
                NEXT,
                messages=NEXT["messages"][:-1] + [dict(RESULT, tool_call_id="wrong")],
            ),
        ]:
            assert (await c.post(PATH, json=invalid)).status == 400
    case.unspent.assert_not_awaited()
    with pytest.raises(ValueError):
        case.start(coding_overhead="0")
    with pytest.raises(ValueError):
        case.start("", coding_overhead="512")


@pytest.mark.parametrize("extended", [None, 4096, 8192, 16384])
async def test_two_paid_turns_through_btc_adapter(case, monkeypatch, extended):
    if extended:
        monkeypatch.setenv("CLEAR402_METERED_CODING_MAX_TOKENS", str(extended))
    requests = []

    async def key(request):
        assert request.headers["Authorization"] == "Bearer test-only"
        return web.json_response(
            {
                "data": {
                    "billing_currency": "BTC",
                    "disabled": False,
                    "is_management_key": False,
                }
            }
        )

    async def chat(request):
        assert request.headers["Authorization"] == "Bearer test-only"
        assert not {KEY, m.QUOTE, "X-Cashu"}.intersection(request.headers)
        payload = await request.json()
        requests.append(payload)
        assert "max_charge" not in payload and "max_completion_tokens" not in payload
        assert payload["model"] == MODEL and payload["tools"] == BODY["tools"]
        assert payload["tool_choice"] == "auto" and payload["stream"] is False
        if len(requests) == 1:
            assert (
                payload["messages"] == FIRST["messages"]
                and payload["max_tokens"] == 512
            )
            data = response()
            data["choices"][0]["message"]["reasoning"] = "private"
            data["choices"][0]["message"]["tool_calls"][0]["index"] = 0
            return web.json_response(data)
        assert payload["messages"] == NEXT["messages"]
        assert payload["max_tokens"] == t2["max_tokens"]
        if extended:
            assert payload["max_tokens"] == extended
        return web.json_response(
            response(
                reply({"role": "assistant", "content": "One point."}, "stop"), 1001, 100
            )
        )

    server_app = web.Application()
    server_app.router.add_get("/key", key)
    server_app.router.add_post("/chat/completions", chat)
    case.split.side_effect = [split(10, 1, "first"), split(9, 2, "second")]
    # Keep the legacy budget-limited reply and give the extended case
    # enough output budget to exercise the full upstream limit.
    rates = "1000,250,1000" if extended else ""
    async with (
        TestServer(server_app) as server,
        case.start(coding_overhead="512", coding_rates=rates) as c,
    ):
        monkeypatch.setitem(
            hosted.APIS, "numes-btc", str(server.make_url("/")).rstrip("/")
        )
        body = dict(FIRST, max_completion_tokens=512)
        h, t = await quote(c, body)
        r = await c.post(PATH, json=body, headers=h)
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        data = await r.json()
        assert data["choices"][0]["message"] == ASSISTANT
        assert (
            data["choices"][0]["finish_reason"] == "tool_calls"
            and data["metering"] == t
        )
        assert data["usage"]["total_tokens"] == 417 and data["payment"]["change"] == 9
        h2, t2 = await quote(c, NEXT, data["payment"]["change_token"], "b")
        altered = deepcopy(NEXT)
        altered["messages"][-1]["content"] = "different"
        assert (await c.post(PATH, json=altered, headers=h2)).status == 409
        r = await c.post(PATH, json=NEXT, headers=h2)
        assert r.status == 200
        final = await r.json()
        assert (
            final["choices"][0]["finish_reason"] == "stop" and final["metering"] == t2
        )
        assert final["payment"]["charged"] == 2 and final["payment"]["change"] == 7
    assert len(requests) == 2
    case.infer.assert_not_awaited()


async def test_tool_call_recovery_even_if_coding_paused(case, monkeypatch):
    generate = AsyncMock(
        return_value=response(reply(dict(ASSISTANT, reasoning_details=["private"])))
    )
    monkeypatch.setattr(coding, "generate", generate)
    case.split.side_effect = TimeoutError
    async with case.start(coding_overhead="512") as c:
        h, t = await quote(c)
        assert (await c.post(PATH, json=FIRST, headers=h)).status == 503
        assert (await c.post(CANCEL, headers=h)).status == 409
        with closing(sqlite3.connect(case.db)) as db:
            saved = db.execute("select answer from pending_answers").fetchone()[0]
            assert "private" not in saved and json.loads(saved)["message"] == ASSISTANT
    case.split.side_effect = None
    case.split.return_value = split(10, 1, "first")
    async with case.start("2000,8000,300") as c:
        assert (await c.post(PATH, json=FIRST)).status == 400
        results = []
        for _ in range(2):
            r = await c.post(PATH, json=FIRST, headers=h)
            assert r.status == 200
            results.append(await r.json())
        assert results[0] == results[1]
        assert (
            results[0]["metering"] == t
            and results[0]["choices"][0]["message"] == ASSISTANT
        )
        assert (await c.post(PATH, json=NEXT, headers=h)).status == 409
    generate.assert_awaited_once()


@pytest.mark.parametrize(
    "reason",
    [
        "unknown",
        "malformed",
        "duplicate",
        "disabled",
        "usage",
        "model",
        "length",
        "length_without_message",
        "timeout",
        "busy",
        "disconnect",
    ],
)
async def test_fail_closed_and_cancel(case, monkeypatch, reason):
    body = deepcopy(FIRST)
    d = response()
    call = d["choices"][0]["message"]["tool_calls"][0]
    generate = AsyncMock(return_value=d)
    if reason == "unknown":
        call["function"]["name"] = "unlisted"
    if reason == "malformed":
        call["function"]["arguments"] = "[]"
    if reason == "duplicate":
        body = NEXT
    if reason == "disabled":
        body["tool_choice"] = "none"
    if reason == "usage":
        d["usage"]["total_tokens"] = 0
    if reason == "model":
        d["model"] = "other"
    if reason == "length_without_message":
        d["choices"][0] = {"finish_reason": "length"}
    if reason == "length":
        d["choices"][0]["finish_reason"] = "length"
    if reason == "timeout":
        generate.side_effect = TimeoutError
    if reason == "disconnect":
        generate.side_effect = ClientConnectionError("private upstream detail")
    if reason == "busy":
        generate.side_effect = hosted.ProviderUnavailable
    monkeypatch.setattr(coding, "generate", generate)
    async with case.start(coding_overhead="512") as c:
        h, _ = await quote(c, body)
        r = await c.post(PATH, json=body, headers=h)
        assert r.status == (504 if reason == "timeout" else 502)
        expected = {
            "timeout": "coding_timeout",
            "length": "coding_output_limit",
            "length_without_message": "coding_output_limit",
            "busy": "provider_unavailable",
            "disconnect": "provider_unavailable",
        }.get(reason, "coding_invalid_response")
        assert r.headers["X-Clear402-Failure"] == expected
        assert r.headers["Cache-Control"] == "no-store"
        assert (await r.json())["error"]["code"] == expected
        assert "private" not in await r.text()
        assert (await (await c.post(CANCEL, headers=h)).json())["charged"] == 0
        cancelled = await c.post(PATH, json=body, headers=h)
        assert cancelled.status == 409
        assert cancelled.headers["X-Clear402-Failure"] == "purchase_cancelled"
    case.split.assert_not_awaited()
    case.w.stage_pasted_clear_token.assert_not_awaited()


async def test_exact_tool_turn_replay(case, monkeypatch):
    generate = AsyncMock(return_value=response(i=1500, o=1400))
    monkeypatch.setattr(coding, "generate", generate)
    body = dict(FIRST, max_charge=8)
    async with case.start(coding_overhead="512") as c:
        h, _ = await quote(c, body, token(8))
        for _ in range(2):
            r = await c.post(PATH, json=body, headers=h)
            assert r.status == 200
            d = await r.json()
            assert (
                d["payment"]["change"] == 0 and d["choices"][0]["message"] == ASSISTANT
            )
    case.w.stage_pasted_clear_token.assert_awaited_once()
    generate.assert_awaited_once()


async def test_overbound_usage_never_settles(case, monkeypatch):
    generate = AsyncMock(return_value=response(i=2000, o=1400))
    monkeypatch.setattr(coding, "generate", generate)
    body = dict(FIRST, max_charge=8)
    async with case.start(coding_overhead="512") as c:
        h, terms = await quote(c, body, token(8))
        assert terms["input_bound"] < 2000
        r = await c.post(PATH, json=body, headers=h)
        assert r.status == 502
        assert (await (await c.post(CANCEL, headers=h)).json())["charged"] == 0
    case.w.stage_pasted_clear_token.assert_not_awaited()
    case.split.assert_not_awaited()


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
async def test_metered_provider_failure_headers(case, monkeypatch, status):
    async def unavailable(request):
        return web.Response(status=status, text="private provider error")

    app = web.Application()
    app.router.add_post("/chat/completions", unavailable)
    monkeypatch.setattr(hosted, "verify_btc_key", AsyncMock())
    async with TestServer(app) as server, case.start(coding_overhead="512") as c:
        monkeypatch.setitem(
            hosted.APIS, "numes-btc", str(server.make_url("/")).rstrip("/")
        )
        h, _ = await quote(c)
        r = await c.post(PATH, json=FIRST, headers=h)
        expected = "coding_timeout" if status == 504 else "provider_unavailable"
        reason = {429: "rate_limited", 504: None}.get(status, "temporarily_unavailable")
        assert r.headers.get("X-Clear402-Provider-Reason") == reason
        assert r.status == (504 if status == 504 else 502)
        assert r.headers["X-Clear402-Failure"] == expected
        assert (await r.json())["error"]["code"] == expected
        assert "private provider error" not in await r.text()
    case.split.assert_not_awaited()
    case.w.stage_pasted_clear_token.assert_not_awaited()


async def test_wrong_btc_key_stops_before_dispatch(case, monkeypatch):
    async def key(request):
        return web.json_response(
            {
                "data": {
                    "billing_currency": "USD",
                    "disabled": False,
                    "is_management_key": False,
                }
            }
        )

    app = web.Application()
    app.router.add_get("/key", key)
    chat = AsyncMock()
    app.router.add_post("/chat/completions", chat)
    async with TestServer(app) as server, case.start(coding_overhead="512") as c:
        monkeypatch.setitem(
            hosted.APIS, "numes-btc", str(server.make_url("/")).rstrip("/")
        )
        h, _ = await quote(c)
        assert (await c.post(PATH, json=FIRST, headers=h)).status == 502
    chat.assert_not_called()
    case.split.assert_not_awaited()


async def test_coding_and_text_quotes_cannot_cross(case):
    body = test_metered.BODY
    async with case.start(coding_overhead="512") as c:
        text, _ = await test_metered.tender(c)
        structured, _ = await quote(c, body, token(100))
        assert (await c.post(TEXT, json=body, headers=structured)).status == 409
        assert (await c.post(PATH, json=body, headers=text)).status == 409
    case.unspent.assert_not_awaited()


async def test_coding_100x_recovery_and_isolation(case, monkeypatch):
    from test_funding import token as notes

    config = {"coding_overhead": "256", "coding_rates": "100000,400000,10000"}
    body = dict(FIRST, max_charge=1000)
    generate = AsyncMock(return_value=response(i=842, o=53))
    monkeypatch.setattr(coding, "generate", generate)
    async with case.start(coding_overhead="256") as c:
        catalogs = [
            await (await c.get(path)).json()
            for path in ["/v1/models", "/v1/models?operation=metered"]
        ]
        old, _ = await quote(c, body, notes(1000, "old"))
    case.split.side_effect = TimeoutError
    async with case.start(**config) as c:
        assert catalogs == [
            await (await c.get(path)).json()
            for path in ["/v1/models", "/v1/models?operation=metered"]
        ]
        assert (await c.post(PATH, json=body, headers=old)).status == 409
        assert (await c.post(PATH, json=dict(body, max_charge=10001))).status == 400
        assert (await c.post(PATH, json=dict(body, max_charge=1))).status == 400
        h, t = await quote(c, body, notes(10000, "full"), "b")
        assert (
            t["max_tender"] == 10000
            and t["input_per_million"] == 100000
            and t["output_per_million"] == 400000
        )
        assert (
            await c.post(PATH, json=body, headers={**h, "X-Cashu": notes(10001, "bad")})
        ).status == 409
        assert (await c.post(PATH, json=body, headers=h)).status == 503
        assert (await c.post(CANCEL, headers=h)).status == 409
    case.split.side_effect = None
    case.split.return_value = split(10000, 106, "fresh")
    case.split.return_value.change_token = notes(9894, "fresh")
    async with case.start(coding_overhead="256") as c:
        for _ in range(2):
            r = await c.post(PATH, json=body, headers=h)
            assert r.status == 200
            result = await r.json()
            assert result["metering"] == t
            assert (
                result["payment"]["charged"] == 106
                and result["payment"]["change"] == 9894
            )
            assert case.split.await_args.kwargs["max_tender"] == 10000
    generate.assert_awaited_once()
    async with case.start(**config) as c:
        h, _ = await quote(c, dict(NEXT, max_charge=1000), notes(9894, "fresh"), "c")
        generate.return_value = response(
            reply({"role": "assistant", "content": "Fixed."}, "stop"), i=909, o=43
        )
        case.split.return_value = split(9894, 109, "final")
        case.split.return_value.change_token = notes(9785, "final")
        r = await c.post(PATH, json=dict(NEXT, max_charge=1000), headers=h)
        assert r.status == 200
        assert (await r.json())["payment"]["change"] == 9785
    for bad in ("0,1,10000", "1,2,100001", "100000,400000"):
        with pytest.raises(ValueError):
            case.start(coding_overhead="256", coding_rates=bad)


@pytest.mark.parametrize("amount", [10000, 80000, 100000])
async def test_coding_one_credit_per_token_and_replay(case, monkeypatch, amount):
    from test_funding import token as notes

    body = dict(FIRST, max_charge=4000)
    generate = AsyncMock(return_value=response(i=842, o=53))
    monkeypatch.setattr(coding, "generate", generate)
    case.split.return_value = split(amount, 895, "fresh")
    case.split.return_value.change_token = notes(amount - 895, "fresh")
    async with case.start(
        coding_overhead="256", coding_rates=f"1000000,1000000,{amount}"
    ) as c:
        h, terms = await quote(c, body, notes(amount, "full"))
        assert terms["max_tender"] == amount and terms["max_charge"] == 4000
        if amount > 10000:
            assert terms["max_charge_limit"] == 10000
        else:
            assert "max_charge_limit" not in terms
        assert (await c.post(PATH, json=dict(body, max_charge=10000))).status == 402
        assert (await c.post(PATH, json=dict(body, max_charge=10001))).status == 400
        oversized = {**h, "X-Cashu": notes(amount + 1, "over")}
        assert (await c.post(PATH, json=body, headers=oversized)).status == 409
        generate.assert_not_awaited()
        case.split.assert_not_awaited()
        assert terms["input_per_million"] == terms["output_per_million"] == 1_000_000
        assert (await c.post(PATH, json=dict(body, max_charge=256))).status == 400
        result = await (await c.post(PATH, json=body, headers=h)).json()
        assert result["payment"]["charged"] == 895
        assert result["payment"]["change"] == amount - 895
    async with case.start(coding_overhead="256") as c:
        assert await (await c.post(PATH, json=body, headers=h)).json() == result
    generate.assert_awaited_once()
    # Replaying a receipt reopens the same idempotent wallet operation.
    assert len({call.args[1] for call in case.split.await_args_list}) == 1


async def test_extended_coding_budget_and_recovery(case, monkeypatch):
    from test_funding import token as notes

    monkeypatch.setenv("CLEAR402_NUMES_BTC_MAX_TOKENS", "1024")
    cfg = {"coding_overhead": "256", "coding_rates": "1000000,1000000,100000"}
    body = dict(FIRST, max_charge=10000)
    async with case.start(**cfg) as c:
        text = await (await c.get("/v1/models?operation=metered")).json()
        old, t = await quote(c, body, notes(80000, "initial"))
        assert t["max_tokens"] == 1024
    monkeypatch.setenv("CLEAR402_METERED_CODING_MAX_TOKENS", "4096")
    generate = AsyncMock(return_value=response(i=842, o=3000))
    monkeypatch.setattr(coding, "generate", generate)
    case.split.return_value = split(80000, 3842, "fresh")
    case.split.return_value.change_token = notes(76158, "fresh")
    async with case.start(**cfg) as c:
        assert await (await c.get("/v1/models?operation=metered")).json() == text
        assert (await c.post(PATH, json=body, headers=old)).status == 409
        h, t = await quote(c, body, notes(80000, "initial"))
        assert t["output_limit"] == t["coding"]["max_tokens"] == t["max_tokens"] == 4096
        assert t["max_charge"] == t["max_charge_limit"] == 10000
        _, short = await quote(c, dict(body, max_charge=t["input_bound"] + 300))
        assert short["max_tokens"] == 300
        assert (await c.post(PATH, json=dict(body, max_charge=10001))).status == 400
        result = await (await c.post(PATH, json=body, headers=h)).json()
        assert result["payment"]["change"] == 76158
    monkeypatch.delenv("CLEAR402_METERED_CODING_MAX_TOKENS")
    async with case.start(**cfg) as c:
        assert await (await c.post(PATH, json=body, headers=h)).json() == result
    generate.assert_awaited_once()
    monkeypatch.setenv("CLEAR402_METERED_CODING_MAX_TOKENS", "4097")
    with pytest.raises(ValueError):
        case.start(**cfg)


PASS_HEADERS = {"X-Clear402-Metering": "pass-through"}
PASS_CONFIG = {"coding_overhead": "256", "coding_rates": "1000000,1000000,100000"}


async def pass_quote(c, body, note):
    r = await c.post(PATH, json=body, headers=PASS_HEADERS)
    assert r.status == 402
    q = await r.json()
    t = q["terms"]
    assert t["metering_mode"] == "pass-through" and "input_bound" not in t
    return {**PASS_HEADERS, KEY: "b" * 64, "X-Cashu": note, m.QUOTE: q["quote"]}, t


@pytest.mark.parametrize(("used", "charge"), [(1902, 1963), (11000, 10000)])
async def test_passthrough_large_context_capped_change_and_recovery(
    case, monkeypatch, used, charge
):
    from test_funding import token as notes

    body = deepcopy(FIRST)
    body["messages"][-1]["content"] = "x" * 14000
    body["max_charge"] = 10000
    monkeypatch.setenv("CLEAR402_METERED_CODING_MAX_TOKENS", "4096")
    async with case.start(**PASS_CONFIG) as c:
        assert (await c.post(PATH, json=body, headers=PASS_HEADERS)).status == 400
        catalog = await (await c.get(DISCOVERY)).json()
    monkeypatch.setenv("CLEAR402_METERED_CODING_PASSTHROUGH", "1")
    generate = AsyncMock(return_value=response(i=used, o=61))
    monkeypatch.setattr(coding, "generate", generate)
    async with case.start(**PASS_CONFIG) as c:
        assert await (await c.get(DISCOVERY)).json() == catalog
        assert (await c.post(PATH, json=body)).status == 400
        assert (await c.post(TEXT, json=body, headers=PASS_HEADERS)).status == 400
        assert (
            await c.post(PATH, json=dict(body, max_charge=10001), headers=PASS_HEADERS)
        ).status == 400
        h, t = await pass_quote(c, body, notes(80000, "original"))
        assert t["max_tokens"] == 4096
        assert (
            await c.post(
                PATH,
                json=body,
                headers={k: v for k, v in h.items() if k != m.MODE_HEADER},
            )
        ).status == 409
        assert (
            await c.post(PATH, json=dict(body, max_charge=9999), headers=h)
        ).status == 409
        assert (
            await c.post(
                PATH, json=body, headers={**h, "X-Cashu": notes(9999, "small")}
            )
        ).status == 400
        generate.assert_not_awaited()
        case.split.side_effect = TimeoutError
        assert (await c.post(PATH, json=body, headers=h)).status == 503
        assert (await c.post(CANCEL, headers=h)).status == 409
    monkeypatch.delenv("CLEAR402_METERED_CODING_PASSTHROUGH")
    case.split.side_effect = None
    case.split.return_value = split(80000, charge, "returned")
    case.split.return_value.change_token = notes(80000 - charge, "returned")
    async with case.start(**PASS_CONFIG) as c:
        for _ in range(2):
            r = await c.post(PATH, json=body, headers=h)
            assert r.status == 200
            data = await r.json()
            assert data["metering"] == t and data["usage"]["prompt_tokens"] == used
            assert (
                data["payment"]["charged"] == charge
                and data["payment"]["change"] == 80000 - charge
            )
    generate.assert_awaited_once()
    assert generate.await_args.args[1] == {
        k: v for k, v in body.items() if k != "max_charge"
    }
    assert len({call.args[1] for call in case.split.await_args_list}) == 1


async def test_passthrough_exact_and_cancel(case, monkeypatch):
    monkeypatch.setenv("CLEAR402_METERED_CODING_PASSTHROUGH", "1")
    generate = AsyncMock(return_value=response(i=1500, o=300))
    monkeypatch.setattr(coding, "generate", generate)
    async with case.start(**PASS_CONFIG) as c:
        body = dict(FIRST, max_charge=8, max_tokens=300)
        h, t = await pass_quote(c, body, token(8))
        assert t["max_tokens"] == 300
        r = await c.post(PATH, json=body, headers=h)
        assert r.status == 200 and (await r.json())["payment"]["change"] == 0
        generate.return_value = response(i=1500, o=301)
        h, _ = await pass_quote(c, body, token(8, "new"))
        h[KEY] = "c" * 64
        assert (await c.post(PATH, json=body, headers=h)).status == 502
        assert (await (await c.post(CANCEL, headers=h)).json())["charged"] == 0
        assert (await c.post(PATH, json=body, headers=h)).status == 409
    case.w.stage_pasted_clear_token.assert_awaited_once()


@pytest.mark.parametrize("limit", [8192, 16384])
async def test_long_pass_through_cap_and_replay_after_rollback(
    case, monkeypatch, limit
):
    from test_funding import token as notes

    monkeypatch.setenv("CLEAR402_METERED_CODING_MAX_TOKENS", str(limit))
    monkeypatch.setenv("CLEAR402_METERED_CODING_PASSTHROUGH", "1")
    generate = AsyncMock(return_value=response(i=3000, o=limit))
    monkeypatch.setattr(coding, "generate", generate)
    body = dict(FIRST, max_charge=10000, max_completion_tokens=limit)
    case.split.return_value = split(80000, 10000, "returned")
    case.split.return_value.change_token = notes(70000, "returned")
    async with case.start(**PASS_CONFIG) as c:
        h, t = await pass_quote(c, body, notes(80000, "original"))
        assert (
            t["max_tokens"] == t["output_limit"] == t["coding"]["max_tokens"] == limit
        )
        assert t["max_charge"] == t["max_charge_limit"] == 10000
        _, standard = await quote(c, body)
        assert standard["max_tokens"] == min(limit, 10000 - standard["input_bound"])
        _, short = await pass_quote(
            c, dict(FIRST, max_tokens=512), notes(80000, "original")
        )
        assert short["max_tokens"] == 512
        for bad in [
            dict(body, max_charge=10001),
            dict(body, max_completion_tokens=16385),
        ]:
            assert (await c.post(PATH, json=bad, headers=PASS_HEADERS)).status == 400
        result = await (await c.post(PATH, json=body, headers=h)).json()
        assert result["usage"]["completion_tokens"] == limit
        assert result["payment"]["charged"] == 10000
        assert result["payment"]["change"] == 70000
    monkeypatch.setenv("CLEAR402_METERED_CODING_MAX_TOKENS", "4096")
    async with case.start(**PASS_CONFIG) as c:
        assert await (await c.post(PATH, json=body, headers=h)).json() == result
    generate.assert_awaited_once()
    assert generate.await_args.args[2] == limit
    with pytest.raises(ValueError):
        coding.parse(dict(BODY, max_tokens=8193))


async def test_sealed_continuation_and_large_history_replay(case, monkeypatch):
    monkeypatch.setenv("CLEAR402_METERED_CODING_PASSTHROUGH", "1")
    monkeypatch.setenv("CLEAR402_METERED_CODING_CONTEXT", "1")
    context = "synthetic-private-" + "x" * 50000
    first = response(reply(dict(ASSISTANT, reasoning_content=context)), i=3, o=5)
    last = response(reply({"role": "assistant", "content": "Done"}, "stop"), i=6, o=2)
    generate = AsyncMock(side_effect=[first, last])
    monkeypatch.setattr(coding, "generate", generate)
    body = dict(FIRST, clear402_context=True, max_charge=8)
    async with case.start(**PASS_CONFIG) as c:
        h, t = await pass_quote(c, body, token(8))
        assert t["coding"]["max_chars"] == 262144
        assert t["coding"]["max_bytes"] == 393216
        assert t["coding"]["sealed_tool_context"]
        assert (await c.post(PATH, json=body)).status == 400
        a = await (await c.post(PATH, json=body, headers=h)).json()
        assert "synthetic-private" not in json.dumps(a)
        msg = a["choices"][0]["message"]
        assert msg["tool_calls"][0]["clear402_continuation"]
        assert await (await c.post(PATH, json=body, headers=h)).json() == a
        follow = dict(
            body, messages=body["messages"] + [msg, dict(RESULT, content="z" * 110000)]
        )
        assert (await c.post(TEXT, json=follow)).status == 413
        for key, value in (
            ("clear402_continuation", "fake"),
            ("function", dict(msg["tool_calls"][0]["function"], arguments="{}")),
        ):
            bad = deepcopy(follow)
            bad["messages"][-2]["tool_calls"][0][key] = value
            assert (await c.post(PATH, json=bad, headers=PASS_HEADERS)).status == 400
        for size, status in [(270000, 400), (400000, 413)]:
            bad = deepcopy(follow)
            bad["messages"][-1]["content"] = "x" * size
            assert (await c.post(PATH, json=bad, headers=PASS_HEADERS)).status == status
        # Two separate exact payments must have distinct wallet receipt events.
        case.w.stage_pasted_clear_token.return_value["event_id"] = "def"
        case.w.accept_pending_clear_receipt.return_value["event_id"] = "def"
        h2, _ = await pass_quote(c, follow, token(8, "second"))
        h2[KEY] = "c" * 64
        result = await (await c.post(PATH, json=follow, headers=h2)).json()
        assert "payment" in result and result["payment"]["charged"] == 8, result
        sent = generate.await_args.args[1]
        assert sent["messages"][-2]["reasoning_content"] == context
        assert "clear402_" not in json.dumps(sent)
    monkeypatch.delenv("CLEAR402_METERED_CODING_CONTEXT")
    async with case.start(**PASS_CONFIG) as c:
        assert (await c.post(PATH, json=body, headers=PASS_HEADERS)).status == 400
        assert await (await c.post(PATH, json=follow, headers=h2)).json() == result
    assert generate.await_count == 2


async def test_failure_reports_only_bounded_usage(case, monkeypatch, caplog):
    bad = response(
        reply(dict(ASSISTANT, reasoning_content="private-material"), "length"),
        i=1234,
        o=512,
    )
    bad["usage"]["secret"] = "private-material"
    monkeypatch.setattr(coding, "generate", AsyncMock(return_value=bad))
    async with case.start(coding_overhead="256") as c:
        body = dict(FIRST, max_tokens=512)
        h, _ = await quote(c, body)
        r = await c.post(PATH, json=body, headers=h)
        assert r.status == 502
        for k, v in {
            "Input": 1234,
            "Output": 512,
            "Limit": 512,
            "Finish": "length",
        }.items():
            assert r.headers["X-Clear402-Coding-" + k] == str(v)
        assert "private-material" not in caplog.text + str(r.headers) + await r.text()
        assert (await (await c.post(CANCEL, headers=h)).json())["charged"] == 0
    assert m.diagnostic(
        {
            "choices": [{"finish_reason": "private-material"}],
            "usage": {"completion_tokens": True, "prompt_tokens": -1},
        },
        512,
    ) == {"X-Clear402-Coding-Limit": "512"}
