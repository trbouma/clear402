"""Decision pilot integration. No external wallet, mint or model calls."""

import asyncio
import json
from dataclasses import replace
from http.client import HTTPConnection
from unittest.mock import AsyncMock

import pytest
from acorn.clear_split import ClearSplitResult
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from clear402_agent import (
    EncryptedStore,
    FundedClient,
    PaymentPending,
    PolicyError,
    protocol,
)
from cryptography.fernet import Fernet
from test_agent_sdk import CHANGE, START, P
from test_completions import INFERENCE
from test_service import headers, wallet

from clear402 import change, create_app
from clear402.settlement import receiver_cipher

MODEL = "gemma3:1b"
PATH = "/v1/decisions?route=decision-gemma"
TERMS = "/api/terms?route=decision-gemma"
QUESTION = {"type": "noul", "instructions": "Is immediate review needed?"}
BODY = {
    "model": MODEL,
    "state": {"status": "offline", "minutes": 5},
    "questions": {"urgent": QUESTION},
}
SOURCE = replace(INFERENCE, route_id="gemma")
pytestmark = pytest.mark.asyncio


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    w = wallet()
    w.pubkey_hex = "a" * 64
    w.accept_clear_payment_with_change.return_value = ClearSplitResult(
        P.mint, P.unit, P.keyset, 2, 1, 1, "proof", "history", CHANGE
    )
    monkeypatch.setattr("clear402.unspent", AsyncMock(return_value=True))
    monkeypatch.setattr(change, "eligible", AsyncMock(return_value=True))
    chat = AsyncMock(return_value="chat only")

    def start(source="gemma", model=MODEL, early=True, override=""):
        return TestServer(
            create_app(
                SOURCE,
                w,
                tmp_path / "gateway",
                routes={SOURCE: model},
                infer=chat,
                names={SOURCE: "Test credits"},
                decision_source=source,
                decision_model=override,
                early=early,
                cipher=receiver_cipher("test"),
                change_limits="gemma=10",
                change_secret="test",
            )
        )

    return w, chat, start


async def test_disabled_and_separate_discovery(pilot):
    w, chat, start = pilot
    async with TestClient(start("")) as c:
        assert (await c.post(PATH, json=BODY)).status == 404
        assert "decisions" not in (await (await c.get("/info")).json())["services"]
        original = await (await c.get("/v1/models")).json()
        terms = await (await c.get("/api/terms")).json()
    with pytest.raises(ValueError):
        start("missing")
    with pytest.raises(ValueError):
        start(model="openrouter://example/example")
    async with TestClient(start()) as c:
        assert await (await c.get("/v1/models")).json() == original
        assert await (await c.get("/api/terms")).json() == terms
        directory = await (await c.get("/info")).json()
        assert directory["services"]["decisions"]["catalogue"] == "/v1/models?operation=decisions"
        assert "Decisions" in await (await c.get("/services")).text()
        offer = await (await c.get(TERMS)).json()
        assert not offer["early_reply"] and offer["calibrated"] is False
        assert offer["change"]["quote"] != terms["change"]["quote"]
        models = await (await c.get("/v1/models?operation=decisions")).json()
        assert models["data"][0]["clear402"][0]["route_id"] == "decision-gemma"
        quote = await c.post(PATH, json=BODY)
        assert quote.status == 402 and quote.headers["X-Cashu"] == SOURCE.challenge()
        assert (
            await c.post(
                PATH, json=BODY, headers={"X-Clear402-Change": terms["change"]["quote"]}
            )
        ).status == 409
        assert (await c.post("/v1/decisions?route=gemma", json=BODY)).status == 400
        assert (
            await c.post(
                "/v1/chat/completions?route=decision-gemma",
                json={"model": MODEL, "messages": [{"role": "user", "content": "Hi"}]},
            )
        ).status == 400
        assert (
            await c.post(
                "/v1/chat/completions?route=gemma",
                json={"model": MODEL, "messages": [{"role": "user", "content": "Hi"}]},
            )
        ).status == 402
        assert (await c.post(PATH, json=dict(BODY, model="other"))).status == 404
        for fields in [
            {"state": ""},
            {"state": "x" * 4097},
            {"state": None},
            {"state": START},
            {"questions": {}},
            {"questions": {"a": QUESTION, "b": QUESTION}},
            {"questions": {"a": dict(QUESTION, type="choice")}},
            {"tools": []},
        ]:
            assert (
                await c.post(PATH, json=dict(BODY, **fields), headers=headers())
            ).status == 400
        dup = json.dumps(BODY).replace('"state":', '"state":"duplicate","state":')
        assert (await c.post(PATH, data=dup, headers=headers())).status == 400
    w.stage_pasted_clear_token.assert_not_called()
    chat.assert_not_called()


def ollama(outputs, calls):
    async def handle(request):
        data = await request.json()
        calls.append(data)
        assert data["format"]["additionalProperties"] is False
        assert (
            "Authorization" not in request.headers and "X-Cashu" not in request.headers
        )
        assert "cashuB" not in json.dumps(data)
        return web.json_response(
            {
                "done": True,
                "model": data["model"],
                "done_reason": "stop",
                "prompt_eval_count": 50,
                "eval_count": 10,
                "message": {"role": "assistant", "content": outputs.pop(0)},
            }
        )

    app = web.Application()
    app.router.add_post("/api/chat", handle)
    return TestServer(app)


async def test_validation_before_collection_then_recover_exact(pilot, monkeypatch):
    w, chat, start = pilot
    invalid = [
        "{}",
        '{"answer":"yes","confidence":true}',
        '{"answer":"no","confidence":2}',
        '{"answer":"yes","confidence":NaN}',
        '{"answer":"yes","confidence":1,"extra":0}',
        '{"answer":"yes","answer":"no","confidence":1}',
        "not JSON",
    ]
    calls = []
    async with ollama(invalid + ['{"answer":"no","confidence":0.75}'], calls) as llm:
        monkeypatch.setenv("CLEAR402_OLLAMA_URL", str(llm.make_url("/")))
        async with TestClient(start()) as c:
            for _ in invalid:
                assert (await c.post(PATH, json=BODY, headers=headers())).status == 502
            w.stage_pasted_clear_token.assert_not_called()
            w.accept_pending_clear_receipt.side_effect = [
                TimeoutError(),
                w.accept_pending_clear_receipt.return_value,
            ]
            assert (await c.post(PATH, json=BODY, headers=headers())).status == 503
        async with TestClient(start()) as c:
            reordered = dict(BODY, state={"minutes": 5, "status": "offline"})
            result = await c.post(PATH, json=reordered, headers=headers())
            assert result.status == 200
            assert await result.json() == {
                "model": MODEL,
                "settlement": "settled",
                "calibrated": False,
                "answers": {"urgent": {"type": "noul", "noul": 0.25}},
                "usage": {"input_tokens": 50, "output_tokens": 10, "total_tokens": 60},
            }
            assert (
                await c.post(PATH, json=dict(BODY, state="changed"), headers=headers())
            ).status == 409
            assert (
                await c.post(
                    PATH,
                    json=dict(BODY, questions={"other": QUESTION}),
                    headers=headers(),
                )
            ).status == 409
            assert (
                await c.post(
                    "/v1/chat/completions?route=gemma",
                    json={
                        "model": MODEL,
                        "messages": [{"role": "user", "content": "Hi"}],
                    },
                    headers=headers(),
                )
            ).status == 409
    assert len(calls) == len(invalid) + 1
    w.stage_pasted_clear_token.assert_awaited_once()
    chat.assert_not_called()


async def test_sdk_lost_reply_change_and_replay(pilot, monkeypatch, tmp_path):
    w, chat, start = pilot
    calls = []
    async with ollama(['{"answer":"yes","confidence":0.92}'], calls) as llm:
        monkeypatch.setenv("CLEAR402_OLLAMA_URL", str(llm.make_url("/")))
        async with start(model="gemma3:4b") as gateway:
            monkeypatch.setattr(
                protocol,
                "HTTPSConnection",
                lambda host, timeout: HTTPConnection(
                    "127.0.0.1", gateway.port, timeout=timeout
                ),
            )
            original = protocol.request

            def lose_reply(*args, **kwargs):
                result = original(*args, **kwargs)
                if kwargs.get("status", 200) == 200 and args[1].startswith(
                    "/v1/decisions"
                ):
                    raise TimeoutError
                return result

            monkeypatch.setattr(protocol, "request", lose_reply)
            store = EncryptedStore.create(tmp_path / "budget", Fernet.generate_key())
            policy = replace(
                P, model="gemma3:4b", route="decision-gemma", change="direct"
            )
            client = FundedClient(policy=policy, store=store)
            client.fund(START, amount=2)
            with pytest.raises(PaymentPending):
                await asyncio.to_thread(
                    client.decide,
                    state=BODY["state"],
                    question_id="urgent",
                    instructions=QUESTION["instructions"],
                    purchase_id="one",
                )
            assert client.remaining_amount == 0
            assert len(calls) == 1
            monkeypatch.setattr(protocol, "request", original)
            client = FundedClient(policy=policy, store=store)
            # A mock wallet has no durable Acorn journal. Fail closed until
            # its original operation is confirmed, then retrieve the same split.
            with pytest.raises(PaymentPending):
                await asyncio.to_thread(client.resume, "one")
            split = w.accept_clear_payment_with_change
            split.assert_awaited_once()
            journal, original_id = split.await_args.args[:2]
            monkeypatch.setattr(
                type(journal),
                "status",
                lambda self, wallet, op: "complete" if op == original_id else None,
            )
            result = await asyncio.to_thread(client.resume, "one")
            assert (
                result.estimate == 0.92
                and result.charged == 1
                and result.calibrated is False
            )
            assert client.remaining_amount == 1 and store.release("return") == CHANGE
            assert client.resume("one") == result
            with pytest.raises(PolicyError):
                client.decide(
                    state="another",
                    question_id="urgent",
                    instructions="Different?",
                    purchase_id="one",
                )
            assert len(calls) == 1
            assert w.accept_clear_payment_with_change.await_count == 2
            assert (
                w.accept_clear_payment_with_change.await_args_list[0]
                == w.accept_clear_payment_with_change.await_args_list[1]
            )
            chat.assert_not_called()


async def test_normal_paid_chat_still_works_with_pilot(pilot):
    w, chat, start = pilot
    async with TestClient(start(early=False)) as c:
        body = {"model": MODEL, "messages": [{"role": "user", "content": "Hello"}]}
        response = await c.post(
            "/v1/chat/completions?route=gemma", json=body, headers=headers()
        )
        assert response.status == 200
        assert (await response.json())["choices"][0]["message"][
            "content"
        ] == "chat only"
        assert (await c.post(PATH, json=BODY, headers=headers())).status == 409
    w.accept_pending_clear_receipt.assert_awaited_once()
    chat.assert_awaited_once()


async def test_inconsistent_sdk_decision_requires_review(tmp_path, monkeypatch):
    from clear402_agent import ReviewRequired

    store = EncryptedStore.create(tmp_path / "budget", Fernet.generate_key())
    client = FundedClient(
        policy=replace(P, model=MODEL, route="decision-gemma", change="exact"),
        store=store,
    )
    client.fund(CHANGE, amount=1)
    monkeypatch.setattr(protocol, "preflight", lambda *a, **kw: ({}, False, None, 0))
    calls = []

    def reply(*args, **kwargs):
        calls.append(args[1])
        return {
            "model": MODEL,
            "settlement": "settled",
            "calibrated": False,
            "answers": {"urgent": {"type": "noul", "noul": True}},
        }

    monkeypatch.setattr(protocol, "request", reply)
    with pytest.raises(ReviewRequired):
        client.decide(
            state="offline",
            question_id="urgent",
            instructions="Urgent?",
            purchase_id="one",
        )
    with pytest.raises(ReviewRequired):
        client.resume("one")
    assert client.remaining_amount == 0 and calls == [PATH]


@pytest.mark.parametrize("provider", ["numes", "openrouter"])
async def test_hosted_decision_uses_separate_model_and_clear_change(
    pilot, monkeypatch, tmp_path, provider
):
    from clear402 import decisions, hosted

    w, chat, start = pilot
    model = decisions.NUMES_MODEL if provider == "numes" else decisions.MISTRAL_MODEL
    route = "decision-deepseek" if provider == "numes" else "decision-mistral"
    key = f"CLEAR402_{provider.upper()}_API_KEY"
    monkeypatch.delenv(key, raising=False)
    with pytest.raises(ValueError):
        start(override=model)
    monkeypatch.setenv(key, "test")
    with pytest.raises(ValueError):
        start(override=model + "-unsupported")
    modes = ["wrong", "length", "stop"]

    async def handle(request):
        data = await request.json()
        assert request.headers["Authorization"] == "Bearer test"
        assert "X-Cashu" not in request.headers and "cashuB" not in json.dumps(data)
        assert data["response_format"]["json_schema"]["strict"] is True
        assert data["model"] == model.partition("://")[2]
        mode = modes.pop(0)
        return web.json_response(
            {
                "model": "other" if mode == "wrong" else data["model"],
                "choices": [
                    {
                        "finish_reason": "length" if mode == "length" else "stop",
                        "message": {
                            "role": "assistant",
                            "content": '{"answer":"yes","confidence":0.95}',
                        },
                    }
                ],
            }
        )

    app = web.Application()
    app.router.add_post("/chat/completions", handle)
    async with TestServer(app) as upstream:
        monkeypatch.setitem(
            hosted.APIS, provider, str(upstream.make_url("/")).rstrip("/")
        )
        async with TestClient(start(override=model)) as c:
            assert (await (await c.get("/v1/models")).json())["data"][0]["id"] == MODEL
            for _ in range(2):
                assert (
                    await c.post(
                        "/v1/decisions?route=" + route,
                        json=dict(BODY, model=model),
                        headers=headers(),
                    )
                ).status == 502
            w.stage_pasted_clear_token.assert_not_awaited()
            monkeypatch.setattr(
                protocol,
                "HTTPSConnection",
                lambda host, timeout: HTTPConnection(
                    "127.0.0.1", c.server.port, timeout=timeout
                ),
            )
            store = EncryptedStore.create(tmp_path / "budget", Fernet.generate_key())
            client = FundedClient(
                policy=replace(
                    P, model=model, route=route, change="direct"
                ),
                store=store,
            )
            client.fund(START, amount=2)
            result = await asyncio.to_thread(
                client.decide,
                state=BODY["state"],
                question_id="urgent",
                instructions=QUESTION["instructions"],
                purchase_id=provider,
            )
            assert result.model == model and result.estimate == 0.95
            assert client.remaining_amount == result.charged == 1
            w.accept_clear_payment_with_change.assert_awaited_once()
            chat.assert_not_called()
            assert not modes


async def test_decision_page_only_advertised_for_enabled_pilot(pilot):
    w, chat, start = pilot
    async with TestClient(start("")) as c:
        assert 'href="decisions"' not in await (await c.get("/")).text()
        assert (await c.get("/decisions")).status == 404
    async with TestClient(start()) as c:
        assert 'href="decisions"' in await (await c.get("/")).text()
        page = await c.get("/decisions")
        assert page.content_type == "text/html"
        assert page.headers["Cache-Control"] == "no-store"
        assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
        html = await page.text()
        assert "/v1/models?operation=decisions" in html
        assert "/v1/decisions" in html and "/api/chat" not in html
        assert "sessionStorage" not in html and "localStorage" not in html
        assert (await (await c.get(TERMS)).json())["friendly_name"] == "Test credits"
        w.stage_pasted_clear_token.assert_not_awaited()
        w.accept_clear_payment_with_change.assert_not_awaited()
        chat.assert_not_called()


async def test_decision_with_two_clear_tokens(pilot, monkeypatch):
    w, chat, start = pilot
    calls = []
    async with ollama(['{"answer":"yes","confidence":0.75}'], calls) as llm:
        monkeypatch.setenv("CLEAR402_OLLAMA_URL", str(llm.make_url("/")))
        async with TestClient(start()) as c:
            terms = await (await c.get(TERMS)).json()
            h = {
                "X-Clear402-Change": terms["change"]["quote"],
                "Idempotency-Key": "c" * 64,
                "X-Cashu": headers("one")["X-Cashu"] + "," + headers("two")["X-Cashu"],
            }
            r = await c.post(PATH, json=BODY, headers=h)
            assert r.status == 200
            assert (await r.json())["payment"]["change_token"] == CHANGE
            assert len(calls) == 1
            w.accept_clear_payment_with_change.assert_awaited_once()
            chat.assert_not_called()


async def test_retired_decision_recovers_without_new_dispatch(pilot, monkeypatch):
    from clear402 import decisions

    _, _, start = pilot
    for provider in ("NUMES", "OPENROUTER"):
        monkeypatch.setenv(f"CLEAR402_{provider}_API_KEY", "test")
    infer = AsyncMock(return_value=('{"answer":"yes","confidence":0.9}', 5, 8))
    monkeypatch.setattr(decisions, "hosted_result", infer)
    old = "/v1/decisions?route=decision-deepseek"
    body = dict(BODY, model=decisions.NUMES_MODEL)
    h = headers()
    async with TestClient(start(override=decisions.NUMES_MODEL)) as c:
        response = await c.post(old, json=body, headers=h)
        assert response.status == 200
        saved = await response.json()
    monkeypatch.setenv("CLEAR402_RETIRE_DEEPSEEK", "1")
    async with TestClient(start(override=decisions.MISTRAL_MODEL)) as c:
        assert (await c.post(old, json=body)).status == 410
        assert await (await c.post(old, json=body, headers=h)).json() == saved
        infer.assert_awaited_once()
        rows = await (await c.get("/v1/models?operation=decisions")).json()
        assert [r["id"] for r in rows["data"]] == [decisions.MISTRAL_MODEL]
        assert (await c.post("/v1/decisions?route=decision-mistral",
                             json=dict(BODY, model=decisions.MISTRAL_MODEL))).status == 402
