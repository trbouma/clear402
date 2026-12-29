"""Offline metered sheet integration tests with synthetic Clear proofs and model servers."""

import sqlite3
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import yaml
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from test_coding import BODY, reply
from test_metered import POLICY, RATES
from test_service import headers, policy, wallet

from clear402 import change, create_app, hosted, metered
from clear402.routes import load_routes, load_sheet
from clear402.settlement import receiver_cipher

pytestmark = pytest.mark.asyncio
PATH = "/v1/chat/completions?route="
CANCEL = "/v1/payments/cancel?route="
PRESET = {
    "source": "source",
    "route_id": "usage",
    "operation": "chat",
    "input_per_million": 1000,
    "output_per_million": 4000,
    "prompt_overhead": 256,
    "output_limit": 64,
}
SOURCE = replace(policy, route_id="source", price=7)
MODEL = "openrouter://test/model"
CHAT = {
    "model": MODEL,
    "messages": [{"role": "user", "content": "Hello"}],
    "max_charge": 5,
}


def note(value, secret="start", p=SOURCE):
    return headers(secret, value, p.keyset, m=p.mint, u=p.unit)["X-Cashu"]


def receipt(q, amount=10):
    return {
        "X-Cashu": note(amount),
        "Idempotency-Key": "a" * 64,
        metered.QUOTE: q["quote"],
    }


def response(model):
    return {
        "model": model,
        "choices": [
            {
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": "Hello"},
            }
        ],
        "usage": {"prompt_tokens": 201, "completion_tokens": 50, "total_tokens": 251},
    }


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_MONITOR", "0")
    db = tmp_path / "test.db"
    w = wallet()
    w.pubkey_hex = "a" * 64
    w.accept_clear_payment_with_change.return_value = SimpleNamespace(
        received=10,
        charged=1,
        change=9,
        change_token=note(9, "returned"),
        proof_event_id="event",
        mint=policy.mint,
        unit=policy.unit,
        keyset=policy.keyset,
    )
    monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
    monkeypatch.setattr("clear402.unspent", AsyncMock(return_value=True))
    monkeypatch.setattr(change, "eligible", AsyncMock(return_value=True))
    for provider in ["NUMES", "NUMES_BTC", "OPENROUTER"]:
        monkeypatch.setenv(f"CLEAR402_{provider}_API_KEY", provider)
        monkeypatch.setenv(f"CLEAR402_{provider}_MAX_TOKENS", "512")

    def start(rows, routes=None, **kw):
        routes = routes or {SOURCE: MODEL}
        limits = ",".join(f"{p.route_id or 'default:' + p.unit}=100" for p in routes)
        app = create_app(
            next(iter(routes)),
            w,
            db,
            routes=routes,
            change_secret="test",
            early=True,
            cipher=receiver_cipher("test"),
            change_limits=limits,
            metered_sheet=rows,
            **kw,
        )
        return TestClient(TestServer(app))

    return start, w, db


@pytest.mark.parametrize("provider", ["openrouter", "ollama", "numes", "numes-btc"])
@pytest.mark.parametrize("operation", ["chat", "coding"])
async def test_provider_dispatch_and_change(setup, monkeypatch, provider, operation):
    start, _, db = setup
    model = hosted.route_model(
        provider, "local:1" if provider == "ollama" else "test/model"
    )
    upstream = model.split("://")[-1]
    calls = []

    async def check(request):
        calls.append("key")
        return web.json_response(
            {
                "data": {
                    "billing_currency": "BTC",
                    "disabled": False,
                    "is_management_key": False,
                }
            }
        )

    async def infer(request):
        body = await request.json()
        calls.append((body, request.headers.get("Authorization")))
        result = response(upstream)
        if operation == "coding":
            result.update(reply())
        return web.json_response(result)

    app = web.Application()
    app.router.add_get("/key", check)
    app.router.add_post(
        "/v1/chat/completions" if provider == "ollama" else "/chat/completions", infer
    )
    async with TestServer(app) as server:
        url = str(server.make_url("")).rstrip("/")
        if provider == "ollama":
            monkeypatch.setenv("CLEAR402_OLLAMA_URL", url)
        else:
            monkeypatch.setitem(hosted.APIS, provider, url)
        row = dict(PRESET, operation=operation)
        data = dict(BODY if operation == "coding" else CHAT, model=model, max_charge=5)
        async with start([row], {SOURCE: model}) as c:
            path = PATH + "usage"
            r = await c.post(path, json=data)
            assert r.status == 402 and calls == []
            q = await r.json()
            assert q["terms"]["provider"] == provider
            assert q["terms"]["max_tokens"] == 64
            for _ in range(2):
                r = await c.post(path, json=data, headers=receipt(q))
                assert r.status == 200
                result = await r.json()
                assert result["payment"]["charged"] == 1
                assert result["payment"]["change"] == 9
                assert result["payment"]["unit"] == policy.unit
                assert result["model"] == model
                assert result["choices"][0]["finish_reason"] == (
                    "tool_calls" if operation == "coding" else "stop"
                )
        if provider == "numes-btc":
            assert calls.pop(0) == "key"
        ((body, auth),) = calls
        assert body["model"] == upstream and body["max_tokens"] == 64
        assert auth == (
            None
            if provider == "ollama"
            else "Bearer " + provider.upper().replace("-", "_")
        )
        assert "max_charge" not in body
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute(
            "select mint,unit,keyset,price from split_keys"
        ).fetchone() == (policy.mint, policy.unit, policy.keyset, 1)


async def test_sheet_coexists_with_legacy_and_fixed(setup, monkeypatch, tmp_path):
    start, _, _ = setup
    rates = {
        "credits": {
            "a": {"mint": policy.mint, "unit": policy.unit, "keyset": policy.keyset},
            "b": {"mint": POLICY.mint, "unit": POLICY.unit, "keyset": POLICY.keyset},
        },
        "rates": [
            {"model": "local:1", "prices": {"a": 7}},
            {
                "provider": "numes-btc",
                "model": metered.MODEL.split("://")[1],
                "prices": {"b": {"price": 1, "route_id": metered.SOURCE}},
            },
        ],
        "metered": [
            dict(PRESET, source="default:" + policy.unit),
            dict(
                PRESET, source=metered.SOURCE, route_id="usage-code", operation="coding"
            ),
        ],
    }
    path = tmp_path / "rates.yaml"
    path.write_text(yaml.safe_dump(rates))
    monkeypatch.setenv("CLEAR402_ROUTES", str(path))
    routes, rows = load_sheet()
    assert routes == load_routes()
    async with start(
        [], routes, metered_rates=RATES, metered_coding_overhead="256"
    ) as c:
        fixed = await (await c.get("/v1/models")).json()
        legacy = await (await c.get("/v1/models?operation=metered")).json()
    async with start(
        rows, routes, metered_rates=RATES, metered_coding_overhead="256"
    ) as c:
        assert await (await c.get("/v1/models")).json() == fixed
        offers = (await (await c.get("/v1/models?operation=metered")).json())["data"]
        assert offers[:-1] == legacy["data"]
        assert offers[-1]["unit"] == policy.unit and offers[-1]["model"] == "local:1"
        coding = (await (await c.get("/v1/models?operation=metered-coding")).json())[
            "data"
        ]
        page = await (await c.get("/rates")).text()
        assert "Metered API rates" in page and "usage-code" in page and "7 CMU" in page
        assert [o["route_id"] for o in coding] == [metered.CODING_ROUTE, "usage-code"]
        assert (await c.post(PATH + "usage", json=CHAT)).status == 400
        assert (
            await c.post(PATH + "usage", json=dict(CHAT, model="local:1"))
        ).status == 402


async def test_reprice_recover_and_route_isolation(setup, monkeypatch):
    start, w, _ = setup
    gen = AsyncMock(return_value=response("test/model"))
    monkeypatch.setattr(hosted, "metered_chat", gen)
    other = dict(PRESET, route_id="other", output_per_million=5000)
    path = PATH + "usage"
    async with start([PRESET, other]) as c:
        q = await (await c.post(path, json=CHAT)).json()
        h = receipt(q)
        assert (await c.post(PATH + "other", json=CHAT, headers=h)).status == 409
        assert (
            await c.post(path, json=CHAT, headers={**h, "X-Cashu": note(10, p=POLICY)})
        ).status == 400
        gen.assert_not_awaited()
        w.accept_clear_payment_with_change.side_effect = TimeoutError
        assert (await c.post(path, json=CHAT, headers=h)).status == 503
    w.accept_clear_payment_with_change.side_effect = None
    async with start([dict(PRESET, input_per_million=1500), other]) as c:
        assert (await c.post(PATH + "other", json=CHAT, headers=h)).status == 409
        assert (await c.post(CANCEL + "usage", headers=h)).status == 409
        r = await c.post(path, json=CHAT, headers=h)
        assert r.status == 200 and (await r.json())["metering"] == q["terms"]
    gen.assert_awaited_once()


async def test_invalid_usage_and_cancellation(setup, monkeypatch):
    start, w, _ = setup
    gen = AsyncMock(return_value=response("unexpected"))
    monkeypatch.setattr(hosted, "metered_chat", gen)
    path = PATH + "usage"
    async with start([PRESET]) as c:
        h = receipt(await (await c.post(path, json=CHAT)).json())
        assert (await c.post(path, json=CHAT, headers=h)).status == 502
        gen.return_value = dict(response("test/model"), usage={})
        assert (await c.post(path, json=CHAT, headers=h)).status == 502
        assert (await c.post(CANCEL + "usage", headers=h)).status == 200
        assert (await c.post(path, json=CHAT, headers=h)).status == 409
    w.accept_clear_payment_with_change.assert_not_awaited()


@pytest.mark.parametrize(
    "bad",
    [
        {"input_per_million": True},
        {"output_per_million": 0},
        {"max_tender": 101},
        {"prompt_overhead": 1.5},
        {"source": "absent"},
        {"route_id": "source"},
        {"route_id": metered.ROUTE},
        {"output_limit": 513},
        {"operation": "briefing"},
        {"extra": True},
        {"paused": "false"},
        {"response_model": ""},
        {"route_id": "bad route"},
    ],
)
async def test_invalid_sheet(setup, bad):
    start, _, _ = setup
    with pytest.raises(ValueError):
        start([dict(PRESET, **bad)])


async def test_reject_conflicting_sources(setup):
    start, _, _ = setup
    with pytest.raises(ValueError):
        start([PRESET, PRESET])
    with pytest.raises(ValueError, match="with change"):
        create_app(
            SOURCE, None, ":memory:", routes={SOURCE: MODEL}, metered_sheet=[PRESET]
        )


async def test_whole_credit_exact_and_recovery_only(setup, monkeypatch):
    start, w, db = setup
    gen = AsyncMock(return_value=response("test/model-v2"))
    monkeypatch.setattr(hosted, "metered_chat", gen)
    # 201 * 4000 + 50 * 4000 = 1,004,000. Charge two, despite fixed price seven.
    row = dict(PRESET, input_per_million=4000, response_model="test/model-v2")
    w.accept_pending_clear_receipt.return_value["amount"] = 2
    path = PATH + "usage"
    data = dict(CHAT, max_charge=2)
    async with start([row]) as c:
        q = await (await c.post(path, json=data)).json()
        h = receipt(q, 2)
        result = await (await c.post(path, json=data, headers=h)).json()
        assert result["payment"]["charged"] == 2 and result["payment"]["change"] == 0
        assert "change_token" not in result["payment"]
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("select model from dispatches").fetchone() == (MODEL,)
    async with start([dict(row, paused=True)]) as c:
        assert "Metered API rates" not in await (await c.get("/rates")).text()
        assert (await (await c.get("/v1/models?operation=metered")).json())[
            "data"
        ] == []
        assert (await c.post(path, json=data)).status == 400
        assert await (await c.post(path, json=data, headers=h)).json() == result
        other = {**h, "Idempotency-Key": "c" * 64, "X-Cashu": note(2, "other")}
        assert (await c.post(path, json=data, headers=other)).status == 409
        assert (await c.post(CANCEL + "usage", headers=other)).status == 200
    gen.assert_awaited_once()


async def test_documented_mistral_rates(tmp_path, monkeypatch):
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    source = (root / "rates.example.yaml").read_text()
    base, example = source.split("# Optional output-only Mistral chat")[0].split(
        "# metered:\n"
    )
    sheet = (
        base
        + "metered:\n"
        + "".join(line.removeprefix("# ") for line in example.splitlines(keepends=True))
    )
    config = tmp_path / "rates.yaml"
    config.write_text(sheet)
    monkeypatch.setenv("CLEAR402_ROUTES", str(config))
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("CLEAR402_OPENROUTER_MAX_TOKENS", "384")
    routes, rows = load_sheet()
    w = wallet()
    w.pubkey_hex = "b" * 64

    def client(enabled):
        app = create_app(
            next(iter(routes)),
            w,
            tmp_path / "db",
            routes=routes,
            early=True,
            cipher=receiver_cipher("test"),
            change_secret="test",
            change_limits="default:cmu-0021d2d6267eec95=1000",
            metered_sheet=rows if enabled else [],
        )
        return TestClient(TestServer(app))

    async with client(False) as c:
        fixed = await (await c.get("/v1/models")).json()
    async with client(True) as c:
        assert await (await c.get("/v1/models")).json() == fixed
        for operation, route, body, limit in [
            ("metered", "usage-mistral-chat", CHAT, 384),
            ("metered-coding", "usage-mistral-code", BODY, 4096),
        ]:
            catalog = await (await c.get("/v1/models?operation=" + operation)).json()
            (offer,) = catalog["data"]
            assert offer["route_id"] == route
            r = await c.post(
                PATH + route, json=dict(body, model=offer["model"], max_charge=500)
            )
            assert r.status == 402
            terms = (await r.json())["terms"]
            assert terms["max_tokens"] == limit
            assert terms["input_per_million"] == 10000
            assert terms["output_per_million"] == 40000
    w.accept_clear_payment_with_change.assert_not_awaited()


async def test_whole_token_rate_normalization(setup):
    start, _, _ = setup
    row = dict(PRESET, input_per_token=1, output_per_token=2)
    for k in ("input_per_million", "output_per_million"):
        with pytest.raises(ValueError):
            start([row])
        row.pop(k)
    for bad in [True, 0, -1, 1.5, 1000]:
        with pytest.raises(ValueError):
            start([dict(row, input_per_token=bad)])
    async with start([row]) as c:
        catalog = await (await c.get("/v1/models?operation=metered")).json()
    assert catalog["data"][0]["input_per_million"] == 1_000_000
    assert catalog["data"][0]["output_per_million"] == 2_000_000
    async with start(
        [dict(PRESET, input_per_million=1_000_000, output_per_million=2_000_000)]
    ) as c:
        assert await (await c.get("/v1/models?operation=metered")).json() == catalog
    del row["output_per_token"]
    with pytest.raises(ValueError):
        start([row])


@pytest.mark.parametrize("bad", [True, -1, 1001, 0.5, None, "100"])
async def test_invalid_cache_rate(setup, bad):
    start, _, _ = setup
    with pytest.raises(ValueError):
        start([dict(PRESET, cached_input_per_million=bad)])
    with pytest.raises(ValueError):
        start([dict(PRESET, cached_input_per_token=0)])


async def test_cache_discount_and_validation(setup, monkeypatch):
    start, w, _ = setup
    row = dict(PRESET, input_per_million=5000, cached_input_per_million=1000)
    body = response("test/model")
    gen = AsyncMock(return_value=body)
    monkeypatch.setattr(hosted, "metered_chat", gen)
    path = PATH + "usage"
    async with start([row]) as c:
        q = await (await c.post(path, json=CHAT)).json()
        h = receipt(q)
        terms = q["terms"]
        assert terms["cached_input_per_million"] == 1000
        assert metered.measure(body, terms)[2] == 2
        for invalid in [-1, 202, True, 2.5, None, "5"]:
            body["usage"]["prompt_tokens_details"] = {"cached_tokens": invalid}
            assert (await c.post(path, json=CHAT, headers=h)).status == 502
        w.accept_clear_payment_with_change.assert_not_awaited()
        # 101 * 5000 + 100 * 1000 + 50 * 4000 = 805000, rounded once.
        body["usage"]["prompt_tokens_details"] = {"cached_tokens": 100}
        result = await (await c.post(path, json=CHAT, headers=h)).json()
        assert result["payment"]["charged"] == 1
        assert result["payment"]["change"] == 9
        assert result["usage"]["prompt_tokens_details"]["cached_tokens"] == 100
    async with start([dict(row, cached_input_per_million=2000)]) as c:
        new = await (await c.post(path, json=CHAT)).json()
        assert new["terms"]["rate_version"] != terms["rate_version"]
        assert await (await c.post(path, json=CHAT, headers=h)).json() == result


MISTRAL = replace(POLICY, route_id="inference-mistral")
MISTRAL_ROW = {
    "source": MISTRAL.route_id,
    "route_id": metered.MISTRAL_CHAT_ROUTE,
    "model": hosted.MISTRAL_SMALL,
    "operation": "chat",
    "input_per_token": 0,
    "cached_input_per_token": 0,
    "output_per_token": 1,
    "prompt_overhead": 256,
    "output_limit": 4096,
    "max_tender": 100000,
}
MISTRAL_BODY = {
    "model": hosted.MISTRAL_SMALL,
    "messages": [
        {"role": "user", "content": "Suggest a soup."},
        {"role": "assistant", "content": "Try tomato soup."},
        {"role": "user", "content": "Make it for four."},
    ],
    "max_charge": 1000,
}


async def test_documented_output_only_mistral_profile(tmp_path, monkeypatch, setup):
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "rates.example.yaml").read_text()
    base, _, profile = source.split("# metered:\n")
    profile = profile.split("\n\n", 1)[0] + "\n"
    base = base.replace("    prices: {brazil: 1}", "").replace(
        "    # prices: {brazil:", "    prices: {brazil:"
    )
    prefix, credits = base.split("  # inference:")
    base = prefix + "  inference:" + credits.replace("  #   ", "    ")
    path = tmp_path / "rates.yaml"
    path.write_text(base + "metered:\n" + profile.replace("# ", ""))
    monkeypatch.setenv("CLEAR402_ROUTES", str(path))
    routes, rows = load_sheet()
    assert rows == [MISTRAL_ROW]
    start, _, _ = setup
    async with start(rows, routes) as c:
        r = await c.post(PATH + metered.MISTRAL_CHAT_ROUTE, json=MISTRAL_BODY)
        assert r.status == 402
        assert (await r.json())["terms"]["max_tokens"] == 1000


async def test_mistral_chat_output_only_and_replay(setup, monkeypatch):
    from test_funding import token
    from test_metered_coding import split

    start, w, _ = setup
    model = hosted.MISTRAL_SMALL
    routes = {MISTRAL: model}
    path = PATH + metered.MISTRAL_CHAT_ROUTE
    calls = []

    async def upstream(request):
        body = await request.json()
        calls.append(body)
        assert request.headers["Authorization"] == "Bearer OPENROUTER"
        assert "X-Cashu" not in request.headers and "max_charge" not in body
        assert body["model"] == model.split("://")[1]
        assert body["messages"][1:] == MISTRAL_BODY["messages"]
        assert body["max_tokens"] == 1000
        result = response(body["model"])
        result["usage"]["prompt_tokens_details"] = {"cached_tokens": 123}
        return web.json_response(result)

    app = web.Application()
    app.router.add_post("/chat/completions", upstream)
    payment = w.accept_clear_payment_with_change
    payment.return_value = split(100000, 50, "mistral")
    catalogue = "/v1/models?operation=metered"
    async with start([], routes) as c:
        fixed = await (await c.get("/v1/models")).json()
        assert not (await (await c.get(catalogue)).json())["data"]
    async with TestServer(app) as srv, start([MISTRAL_ROW], routes) as c:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(srv.make_url("/")).rstrip("/")
        )
        assert await (await c.get("/v1/models")).json() == fixed
        services = (await (await c.get("/info")).json())["services"]
        assert services["metered"]["catalogue"] == catalogue
        (offer,) = (await (await c.get(catalogue)).json())["data"]
        assert offer["pricing"] == "metered-v2"
        assert offer["model"] == model and offer["unit"] == metered.UNIT
        assert offer["input_per_million"] == offer["cached_input_per_million"] == 0
        assert offer["output_per_million"] == metered.SCALE
        assert offer["max_tender"] == 100000 and offer["max_charge_limit"] == 10000
        assert (
            await c.post(path, json=dict(MISTRAL_BODY, max_charge=10001))
        ).status == 400
        assert (
            await c.post(
                path, json=MISTRAL_BODY, headers={metered.MODE_HEADER: "pass-through"}
            )
        ).status == 400
        high = await (
            await c.post(path, json=dict(MISTRAL_BODY, max_charge=10000))
        ).json()
        assert high["terms"]["max_tokens"] == 4096
        r = await c.post(path, json=MISTRAL_BODY)
        assert r.status == 402 and calls == []
        quote = await r.json()
        h = {
            metered.QUOTE: quote["quote"],
            "Idempotency-Key": "c" * 64,
            "X-Cashu": token(100000, "allowance"),
        }
        paid = await c.post(path, json=MISTRAL_BODY, headers=h)
        assert paid.status == 200, await paid.text()
        result = await paid.json()
        assert result["payment"]["charged"] == 50
        assert result["payment"]["change"] == 99950
        assert result["usage"]["prompt_tokens_details"]["cached_tokens"] == 123
    async with start([dict(MISTRAL_ROW, paused=True, output_per_token=2)], routes) as c:
        assert await (await c.post(path, json=MISTRAL_BODY, headers=h)).json() == result
    assert len(calls) == 1
    # Replay fetches the same change from Acorn's journal by operation ID.
    original, replay = payment.await_args_list
    assert original.args[1:] == replay.args[1:]
    assert original.kwargs == replay.kwargs
    assert original.kwargs["price"] == 50


async def test_mistral_chat_failed_usage_can_cancel(setup, monkeypatch):
    start, w, _ = setup
    path = PATH + metered.MISTRAL_CHAT_ROUTE
    gen = AsyncMock(
        return_value=dict(response(hosted.MISTRAL_SMALL.split("://")[1]), usage={})
    )
    monkeypatch.setattr(hosted, "metered_chat", gen)
    async with start([MISTRAL_ROW], {MISTRAL: hosted.MISTRAL_SMALL}) as c:
        q = await (await c.post(path, json=MISTRAL_BODY)).json()
        h = receipt(q)
        h["X-Cashu"] = note(1024, p=MISTRAL)
        assert (await c.post(path, json=MISTRAL_BODY, headers=h)).status == 502
        gen.assert_awaited_once()
        assert (
            await c.post(CANCEL + metered.MISTRAL_CHAT_ROUTE, headers=h)
        ).status == 200
        assert (await c.post(path, json=MISTRAL_BODY, headers=h)).status == 409
    w.accept_clear_payment_with_change.assert_not_awaited()


@pytest.mark.parametrize(
    "bad",
    [
        {"operation": "coding"},
        {"output_limit": 4097},
        {"max_tender": 100001},
        {"route_id": "other"},
        {"pass_through": True},
    ],
)
async def test_mistral_profile_guardrails(setup, bad):
    start, _, _ = setup
    with pytest.raises(ValueError):
        start([dict(MISTRAL_ROW, **bad)], {MISTRAL: hosted.MISTRAL_SMALL})


async def test_mistral_requires_matching_model_and_inference_credit(setup):
    start, _, _ = setup
    with pytest.raises(ValueError):
        start([MISTRAL_ROW], {MISTRAL: MODEL})
    with pytest.raises(ValueError):
        start(
            [MISTRAL_ROW],
            {replace(SOURCE, route_id=MISTRAL.route_id): hosted.MISTRAL_SMALL},
        )


def boumster_row(size):
    return dict(
        MISTRAL_ROW,
        backend="boumster",
        route_id=f"metered-boumster-qwen25-coder-{size}",
        model=f"qwen2.5-coder:{size}",
        output_limit=512,
    )


@pytest.mark.parametrize("size", ["3b", "7b"])
async def test_boumster_chat_isolated_change_replay(setup, monkeypatch, size):
    from test_funding import token
    from test_metered_coding import split

    start, w, _ = setup
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    row = boumster_row(size)
    path = PATH + row["route_id"]
    body = dict(MISTRAL_BODY, model=row["model"])
    calls = []

    async def upstream(request):
        data = await request.json()
        calls.append(data)
        assert not {"Authorization", "X-Cashu"} & set(request.headers)
        assert set(data) == {"model", "messages", "max_tokens", "stream"}
        assert data["model"] == body["model"] and data["max_tokens"] == 512
        return web.json_response(response(data["model"]))

    app = web.Application()
    app.router.add_post("/v1/chat/completions", upstream)
    monkeypatch.setenv("CLEAR402_OLLAMA_URL", "http://127.0.0.1:1")
    payment = w.accept_clear_payment_with_change
    payment.return_value = split(100000, 50, "boumster")
    async with TestServer(app) as srv:
        base = str(srv.make_url("/"))
        monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", base)
        async with start([MISTRAL_ROW, row], routes) as c:
            for op in ("", "?operation=metered-coding"):
                assert (
                    body["model"] not in await (await c.get("/v1/models" + op)).text()
                )
            r = await c.post(path, json=body)
            assert r.status == 402 and not calls
            quote = await r.json()
            terms = quote["terms"]
            assert base.rstrip("/") not in str(quote)
            assert terms["provider"] == "ollama" and "coding" not in terms
            assert terms["max_charge_limit"] == 10000 and terms["max_tokens"] == 512
            long = dict(
                body,
                messages=[
                    {"role": "user", "content": "界" * 490},
                    {"role": "assistant", "content": "a" * 500},
                    {"role": "user", "content": "next"},
                ],
            )
            assert (await c.post(path, json=long)).status == 400
            h = receipt(quote)
            h["X-Cashu"] = token(100000, "allowance")
            paid = await c.post(path, json=body, headers=h)
            assert paid.status == 200, await paid.text()
            result = await paid.json()
            assert result["payment"]["charged"] == 50
            assert result["payment"]["change"] == 99950
    async with start([dict(row, paused=True)], routes) as c:
        assert await (await c.post(path, json=body, headers=h)).json() == result
    assert len(calls) == 1
    original, replay = payment.await_args_list
    assert original.args[1:] == replay.args[1:]
    assert original.kwargs == replay.kwargs


async def test_boumster_invalid_usage_can_cancel(setup, monkeypatch):
    start, w, _ = setup
    row = boumster_row("3b")
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    monkeypatch.setattr(metered.coding, "generate", AsyncMock(return_value={}))
    async with start([row], {MISTRAL: hosted.MISTRAL_SMALL}) as c:
        body = dict(MISTRAL_BODY, model=row["model"])
        path = PATH + row["route_id"]
        h = receipt(await (await c.post(path, json=body)).json())
        h["X-Cashu"] = note(1024, p=MISTRAL)
        assert (await c.post(path, json=body, headers=h)).status == 502
        assert (await c.post(CANCEL + row["route_id"], headers=h)).status == 200
        assert (await c.post(path, json=body, headers=h)).status == 409
    w.accept_clear_payment_with_change.assert_not_awaited()


async def test_boumster_requires_matching_private_profile(setup, monkeypatch):
    start, _, _ = setup
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    row = boumster_row("3b")
    for url in ("", "http://user@boumster", "http://boumster/v1"):
        monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", url)
        with pytest.raises(ValueError):
            start([row], routes)
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    for bad in (
        {"backend": "unknown"},
        {"model": "qwen2.5-coder:7b"},
        {"operation": "coding"},
        {"output_limit": 513},
        {"source": SOURCE.route_id},
        {"prompt_overhead": 1},
    ):
        with pytest.raises(ValueError):
            start([dict(row, **bad)], {**routes, SOURCE: MODEL})


async def test_extended_chat_prompt_and_history_limits(setup, monkeypatch):
    start, w, _ = setup
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    local = boumster_row("7b")
    async with start([MISTRAL_ROW, local], {MISTRAL: hosted.MISTRAL_SMALL}) as c:
        for row, length in [(MISTRAL_ROW, 2304), (local, 1122)]:
            path = PATH + row["route_id"]
            messages = [{"role": "user", "content": "x" * length}]
            body = {"model": row["model"], "messages": messages, "max_charge": 512}
            assert (await c.post(path, json=body)).status == 402
            messages.extend(
                [
                    {"role": "assistant", "content": "OK"},
                    {"role": "user", "content": "Explain."},
                ]
            )
            assert (await c.post(path, json=body)).status == 402
            messages[0]["content"] = "x" * 2305
            assert (await c.post(path, json=body)).status == 400
            assert (
                await c.post(path, json=dict(body, messages=messages[:1]))
            ).status == 400
    w.accept_clear_payment_with_change.assert_not_awaited()


@pytest.mark.parametrize("legacy", [True, False])
async def test_boumster_7b_upgrade_and_replay(setup, monkeypatch, legacy):
    from test_funding import token
    from test_metered_coding import split

    start, w, _ = setup
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    old = boumster_row("7b")
    new = dict(old, output_limit=2048)
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    path = PATH + old["route_id"]
    body = dict(MISTRAL_BODY, model=old["model"], max_charge=2048)
    gen = AsyncMock(return_value=response(old["model"]))
    monkeypatch.setattr(metered.coding, "generate", gen)
    w.accept_clear_payment_with_change.return_value = split(100000, 50, "upgrade")
    with pytest.raises(ValueError):
        start([dict(new, output_limit=2049)], routes)
    async with start([old], routes) as c:
        first = await (await c.post(path, json=body)).json()
        assert first["terms"]["max_tokens"] == 512
    async with start([new, boumster_row("3b")], routes) as c:
        current = await (await c.post(path, json=body)).json()
        assert current["terms"]["max_tokens"] == 2048
        assert first["terms"]["rate_version"] != current["terms"]["rate_version"]
        limited = await (await c.post(path, json=dict(body, max_charge=300))).json()
        assert limited["terms"]["max_tokens"] == 300
        h = receipt(first if legacy else current)
        h["X-Cashu"] = token(100000, "allowance")
        paid = await c.post(path, json=body, headers=h)
        assert paid.status == 200
        result = await paid.json()
        assert result["payment"]["change"] == 99950
        assert gen.await_args.args[2] == (512 if legacy else 2048)
    async with start([dict(new, paused=True)], routes) as c:
        assert await (await c.post(path, json=body, headers=h)).json() == result
    gen.assert_awaited_once()


@pytest.mark.parametrize("previous_limit", [None, 512, 2048])
async def test_local_rate_change_signed_quote_and_replay(
    setup, monkeypatch, previous_limit
):
    from test_funding import token
    from test_metered_coding import split

    start, w, _ = setup
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    old = dict(boumster_row("7b"), output_limit=previous_limit or 2048)
    new = {k: v for k, v in old.items() if not k.endswith("_per_token")}
    new.update(
        output_limit=2048,
        input_per_million=0,
        cached_input_per_million=0,
        output_per_million=500000,
    )
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    path = PATH + old["route_id"]
    body = dict(MISTRAL_BODY, model=old["model"], max_charge=300)
    answer = response(old["model"])
    answer["usage"].update(completion_tokens=71, total_tokens=272)
    gen = AsyncMock(return_value=answer)
    monkeypatch.setattr(metered.coding, "generate", gen)
    price = 71 if previous_limit else 36
    w.accept_clear_payment_with_change.return_value = split(100000, price, "rate")
    async with start([old], routes) as c:
        first = await (await c.post(path, json=body)).json()
    async with start([new], routes) as c:
        current = await (await c.post(path, json=body)).json()
        assert current["terms"]["max_tokens"] == 600
        assert current["terms"]["rate_version"] != first["terms"]["rate_version"]
        h = receipt(first if previous_limit else current)
        h["X-Cashu"] = token(100000, "allowance")
        assert (
            await c.post(path, json=dict(body, max_charge=301), headers=h)
        ).status == 409
        paid = await c.post(path, json=body, headers=h)
        assert paid.status == 200
        result = await paid.json()
        assert result["payment"]["change"] == 100000 - price
        assert result["payment"]["charged"] == price
        assert gen.await_args.args[2] == (300 if previous_limit else 600)
    async with start([dict(new, paused=True)], routes) as c:
        assert await (await c.post(path, json=body, headers=h)).json() == result
    gen.assert_awaited_once()


LOCAL_CODING = yaml.safe_load("""
  - source: inference-mistral
    route_id: metered-boumster-qwen3-8b-coding
    backend: boumster
    model: qwen3:8b
    operation: coding
    input_per_million: 0
    cached_input_per_million: 0
    output_per_million: 500000
    prompt_overhead: 256
    output_limit: 2048
    max_tender: 100000
""")[0]


@pytest.mark.parametrize("limit,original", [(2048, 2048), (4096, 2048), (4096, 4096)])
async def test_boumster_structured_payment_and_recovery(
    setup, monkeypatch, limit, original
):
    from test_coding import FOLLOW
    from test_funding import token
    from test_metered_coding import response as tool_response
    from test_metered_coding import split

    start, w, _ = setup
    row = dict(LOCAL_CODING, output_limit=original)
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    path = PATH + row["route_id"]
    body = dict(BODY, model=row["model"], max_charge=original // 2)
    charge = original // 2
    calls = []

    async def upstream(request):
        assert (
            "Authorization" not in request.headers and "X-Cashu" not in request.headers
        )
        calls.append(await request.json())
        return web.json_response(
            dict(tool_response(o=original - 1), model=row["model"])
        )

    app = web.Application()
    app.router.add_post("/v1/chat/completions", upstream)
    w.accept_clear_payment_with_change.return_value = split(100000, charge, "qwen3")
    async with TestServer(app) as server:
        monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", str(server.make_url("/")))
        async with start([row], routes) as c:
            offers = await (await c.get("/v1/models?operation=metered-coding")).json()
            assert row["route_id"] in str(offers["data"])
            assert (
                row["route_id"]
                not in await (await c.get("/v1/models?operation=metered")).text()
            )
            q = await (await c.post(path, json=body)).json()
            t = q["terms"]
            assert t["max_tokens"] == original and t["max_charge_limit"] == charge
            assert t["coding"]["timeout_seconds"] == (480 if original == 4096 else 180)
            assert (
                t["coding"]["thinking"] is False
                and t["coding"]["context_tokens"] == 8192
            )
            follow = dict(FOLLOW, model=row["model"], max_charge=1024)
            assert (await (await c.post(path, json=follow)).json())["terms"][
                "max_tokens"
            ] == 2048
            assert (
                await c.post(path, json=dict(body, max_charge=charge + 1))
            ).status == 400
            assert (
                await c.post(
                    path, json=body, headers={metered.MODE_HEADER: metered.PASS}
                )
            ).status == 400
            large = dict(body, messages=[{"role": "user", "content": "x" * 6600}])
            assert (await c.post(path, json=large)).status == 400
            assert not calls
            h = receipt(q)
            h["X-Cashu"] = token(100000, "allowance")
        row = dict(row, output_limit=limit)
        async with start([row], routes) as c:
            paid = await c.post(path, json=body, headers=h)
            result = await paid.json()
            assert paid.status == 200, result
            assert result["choices"][0]["finish_reason"] == "tool_calls"
            assert result["payment"]["change"] == 100000 - charge
            assert result["payment"]["charged"] == charge
            assert (
                calls[0]["reasoning_effort"] == "none"
                and calls[0]["max_tokens"] == original
            )
            assert "max_charge" not in calls[0]
        async with start([dict(row, paused=True)], routes) as c:
            assert await (await c.post(path, json=body, headers=h)).json() == result
    assert len(calls) == 1
    # Replay uses the same idempotent wallet operation.
    payments = w.accept_clear_payment_with_change.await_args_list
    assert len({call.args[1] for call in payments}) == 1


async def test_boumster_coding_isolation_and_cancel(setup, monkeypatch):
    start, w, _ = setup
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    row = LOCAL_CODING
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    for bad in (
        {"operation": "chat"},
        {"model": "qwen2.5-coder:7b"},
        {"output_per_million": 1},
        {"input_per_million": 1},
        {"output_limit": 4097},
        {"output_limit": 3072},
    ):
        with pytest.raises(ValueError):
            start([dict(row, **bad)], routes)
    monkeypatch.setattr(metered.coding, "generate", AsyncMock(return_value={}))
    async with start([row], routes) as c:
        body = dict(BODY, model=row["model"], max_charge=1024)
        path = PATH + row["route_id"]
        h = receipt(await (await c.post(path, json=body)).json())
        h["X-Cashu"] = note(1024, p=MISTRAL)
        assert (await c.post(path, json=body, headers=h)).status == 502
        assert (await c.post(CANCEL + row["route_id"], headers=h)).status == 200
        assert (await c.post(path, json=body, headers=h)).status == 409
    w.accept_clear_payment_with_change.assert_not_awaited()


async def test_services_shows_active_capabilities_and_costs(setup, monkeypatch):
    start, w, _ = setup
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://boumster:11434")
    routes = {MISTRAL: hosted.MISTRAL_SMALL}
    async with start([LOCAL_CODING, boumster_row("3b"), MISTRAL_ROW], routes) as c:
        info = await (await c.get("/info")).json()
        page = await (await c.get("/services")).text()
        assert 'href="#metered-coding">Metered coding <span>1</span>' in page
        assert 'href="#metered">Metered text <span>2</span>' in page
        coding = page.split('<section id="metered-coding">')[1].split("</section>")[0]
        chat = page.split('<section id="metered">')[1].split("</section>")[0]
        for label in (
            "Boumster · Ollama",
            "Tool calls",
            "Thinking off",
            "8,192-token context",
            "2,048 output tokens",
            "1,024 credits per call",
            "1 credit per 2 output tokens",
            "500,000 output",
        ):
            assert label in coding
        assert "Chat only" in chat and "Tool calls" not in chat
        assert "OpenRouter" in chat and "Boumster · Ollama" in chat
        assert "1 credit per output token" in chat and "512 output tokens" in chat
        assert "http://boumster:11434" not in page
        assert await (await c.get("/info")).json() == info
    async with start([dict(LOCAL_CODING, paused=True), MISTRAL_ROW], routes) as c:
        page = await (await c.get("/services")).text()
        assert 'href="#metered-coding"' not in page
        assert "qwen3:8b" not in page and "Boumster" not in page
    w.accept_clear_payment_with_change.assert_not_awaited()
