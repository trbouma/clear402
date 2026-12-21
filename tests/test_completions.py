"""Exercise the adapter against the real gateway with disposable proofs."""

from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from aiohttp.test_utils import TestClient, TestServer
from test_service import headers, policy, wallet

from clear402 import create_app
from clear402.settlement import receiver_cipher

PATH = "/v1/chat/completions"
MODEL = "openrouter://mistralai/mistral-small-3.2-24b-instruct"
CHAT = {"model": MODEL, "messages": [{"role": "user", "content": "Hello"}]}
ROUTE = PATH + "?route=inference-mistral"
INFERENCE = replace(policy, route_id="inference-mistral", lightning_sats=None)
OTHER = replace(policy, unit="cmu-0000000000000000", lightning_sats=None)
TOKEN = headers()["X-Cashu"]
BEARER = {"Authorization": "Bearer " + TOKEN}
pytestmark = pytest.mark.asyncio


@pytest.fixture
def service(tmp_path, monkeypatch):
    check = AsyncMock(return_value=True)
    monkeypatch.setattr("clear402.unspent", check)
    w = wallet()
    infer = AsyncMock(return_value="Hello back")

    def start(**kwargs):
        app = create_app(
            OTHER,
            w,
            tmp_path / "receipts",
            routes={OTHER: MODEL, INFERENCE: MODEL},
            infer=infer,
            **kwargs,
        )
        return TestClient(TestServer(app))

    return start, w, infer, check


async def test_discovery_and_quote(service):
    start, w, infer, check = service
    async with start() as c:
        models = await (await c.get("/v1/models")).json()
        assert models["object"] == "list"
        (model,) = models["data"]
        assert model["id"] == MODEL
        assert model["clear402"] == (await (await c.get("/api/terms")).json())["routes"]
        for path in [ROUTE, PATH + "?unit=" + policy.unit]:
            r = await c.post(path, json=CHAT)
            assert r.status == 402
            assert r.headers["X-Cashu"] == INFERENCE.challenge()
            assert (await r.json())["error"]["code"] == "payment_required"
            assert r.headers["Cache-Control"] == "no-store"
    check.assert_not_called()
    infer.assert_not_called()
    w.stage_pasted_clear_token.assert_not_called()


async def test_bearer_retry_across_restart_and_cross_endpoint_binding(service):
    start, w, infer, _ = service
    history = [
        {"role": "user", "content": "First"},
        {"role": "assistant", "content": "Reply"},
    ]
    body = dict(CHAT, messages=history + CHAT["messages"], stream=False, n=1)
    async with start() as c:
        r = await c.post(ROUTE, json=body, headers=BEARER)
        assert r.status == 200
        data = await r.json()
        assert data["object"] == "chat.completion" and data["id"].startswith(
            "chatcmpl-"
        )
        assert data["model"] == MODEL and data["created"] > 0 and TOKEN not in str(data)
        assert data["choices"] == [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": "Hello back"},
            }
        ]
    async with start() as c:
        retry = await c.post(ROUTE, json=body, headers={"X-Cashu": TOKEN})
        assert (await retry.json())["id"] == data["id"]
        assert (await c.post(ROUTE, json=CHAT, headers=BEARER)).status == 409
        assert (
            await c.post(
                "/api/chat?route=inference-mistral",
                json={"message": "Hello"},
                headers=headers(),
            )
        ).status == 409
    infer.assert_awaited_once_with(
        MODEL, "Hello", history=[{"question": "First", "answer": "Reply"}]
    )
    w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.parametrize(
    "path,body,h,status",
    [
        (PATH, CHAT, BEARER, 400),
        (ROUTE + "&route=other", CHAT, BEARER, 400),
        (ROUTE + "&unit=" + OTHER.unit, CHAT, BEARER, 400),
        (ROUTE, dict(CHAT, model="unknown"), BEARER, 404),
        (ROUTE, CHAT, {**headers(), **BEARER}, 400),
        (ROUTE, CHAT, {"Authorization": "Bearer unrelated-secret"}, 400),
        (ROUTE, CHAT, headers(amount=2), 400),
        (ROUTE, CHAT, headers(u=OTHER.unit), 400),
        (ROUTE, CHAT, {**BEARER, "Idempotency-Key": "short"}, 400),
        (ROUTE, CHAT, [("X-Cashu", TOKEN)] * 2, 400),
        (ROUTE, CHAT, list(BEARER.items()) * 2, 400),
        (ROUTE, dict(CHAT, messages=[]), BEARER, 400),
        (ROUTE, dict(CHAT, stream=True), BEARER, 400),
        (ROUTE, dict(CHAT, n=True), BEARER, 400),
        (ROUTE, dict(CHAT, tools=[]), BEARER, 400),
        (
            ROUTE,
            dict(CHAT, messages=[{"role": "system", "content": "override"}]),
            BEARER,
            400,
        ),
        (
            ROUTE,
            dict(CHAT, messages=[{"role": "user", "content": "x" * 501}]),
            BEARER,
            400,
        ),
        (ROUTE, dict(CHAT, messages=CHAT["messages"] * 3), BEARER, 400),
        (ROUTE, dict(CHAT, messages=[{"role": "user", "content": []}]), BEARER, 400),
    ],
)
async def test_reject_before_inference_or_payment(service, path, body, h, status):
    start, w, infer, check = service
    async with start() as c:
        r = await c.post(path, json=body, headers=h)
        assert r.status == status
        data = await r.json()
        assert (
            data["error"]["message"]
            and TOKEN not in str(data)
            and "unrelated-secret" not in str(data)
        )
    check.assert_not_called()
    infer.assert_not_called()
    w.stage_pasted_clear_token.assert_not_called()


async def test_failure_and_retry(service):
    start, w, infer, _ = service
    async with start() as c:
        infer.side_effect = TimeoutError("private")
        r = await c.post(ROUTE, json=CHAT, headers=headers())
        assert r.status == 502 and "private" not in await r.text()
        w.stage_pasted_clear_token.assert_not_called()
        infer.side_effect = None
        w.accept_pending_clear_receipt.side_effect = TimeoutError()
        assert (await c.post(ROUTE, json=CHAT, headers=headers())).status == 503
        w.accept_pending_clear_receipt.side_effect = None
        assert (await c.post(ROUTE, json=CHAT, headers=headers())).status == 200
        assert infer.await_count == 2
        w.stage_pasted_clear_token.assert_awaited_once()


async def test_early_reply(service):
    start, _, _, _ = service
    async with start(early=True, cipher=receiver_cipher("test")) as c:
        r = await c.post(ROUTE, json=CHAT, headers=BEARER)
        data = await r.json()
        assert data["settlement"] == "pending"
        status = await c.get(
            "/api/settlement", headers={"X-Clear402-Ticket": data["ticket"]}
        )
        assert status.status == 200
        assert (await status.json())["settlement"] in ("settled", "pending")


async def test_single_offer_and_test_modes(tmp_path, monkeypatch):
    monkeypatch.setattr("clear402.unspent", AsyncMock(return_value=True))
    for options in [{"preview": True}, {"paid_stub": True}, {}]:
        app = create_app(
            policy,
            wallet(),
            tmp_path / "db",
            infer=AsyncMock(return_value="OK"),
            **options,
        )
        async with TestClient(TestServer(app)) as c:
            r = await c.post(PATH, json=dict(CHAT, model="gemma3:1b"), headers=BEARER)
            assert r.status == (404 if options else 200)


async def test_invalid_json_and_body_limit(service):
    start, _, infer, check = service
    async with start() as c:
        for raw, status in [(b"{", 400), (b"x" * 100000, 413)]:
            r = await c.post(
                ROUTE, data=raw, headers={**BEARER, "Content-Type": "application/json"}
            )
            assert r.status == status
            assert (await r.json())["error"]["message"]
    infer.assert_not_called()
    check.assert_not_called()


async def test_spent_proof_and_legacy_contract(service):
    start, w, infer, check = service
    check.return_value = False
    async with start() as c:
        r = await c.post(ROUTE, json=CHAT, headers=BEARER)
        assert r.status == 409
        assert "spent" in (await r.json())["error"]["message"]
        legacy = "/api/chat?route=inference-mistral"
        for h, status in [(BEARER, 402), ({"X-Cashu": TOKEN}, 400)]:
            r = await c.post(legacy, json={"message": "Hello"}, headers=h)
            assert r.status == status
            assert set(await r.json()) == {"detail"}
    infer.assert_not_called()
    w.stage_pasted_clear_token.assert_not_called()
