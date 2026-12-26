"""Goose-shaped requests, synthetic proofs and a local OpenRouter stand-in."""

import sqlite3
from contextlib import closing
from unittest.mock import AsyncMock

import pytest
import test_change
import test_completions
from acorn.clear_split import SplitPendingError
from aiohttp import web
from aiohttp.test_utils import TestServer
from test_change import RETURNED, TENDER, offer
from test_completions import BEARER, CHAT, INFERENCE, MODEL, OTHER, PATH, ROUTE
from test_service import headers

from clear402 import coding, hosted
from clear402.settlement import receiver_cipher

service = test_completions.service
change_case = test_change.case
pytestmark = pytest.mark.asyncio
SOURCE = "inference-mistral"
SYSTEM = {"role": "system", "content": "Inspect only this moon lander project."}
TOOL = {
    "type": "function",
    "function": {
        "name": "developer__read",
        "description": "Read a file",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}},
        "strict": False,
    },
}
CALL = {
    "id": "call_1",
    "type": "function",
    "function": {"name": "developer__read", "arguments": '{"path":"lander.js"}'},
}
BODY = {
    "model": MODEL,
    "messages": [SYSTEM, {"role": "user", "content": "Fix scoring. " + "x" * 700}],
    "tools": [TOOL],
    "tool_choice": "auto",
    "stream": False,
}
ASSISTANT = {"role": "assistant", "content": None, "tool_calls": [CALL]}
RESULT = {"role": "tool", "tool_call_id": "call_1", "content": "score++;"}
FOLLOW = dict(BODY, messages=BODY["messages"] + [ASSISTANT, RESULT])


def reply(msg=ASSISTANT, finish="tool_calls"):
    return {"choices": [{"message": msg, "finish_reason": finish}]}


async def test_coding_default_off_and_route_isolation(service):
    start, w, infer, check = service
    async with start() as c:
        assert (await c.post(ROUTE, json=BODY, headers=BEARER)).status == 400
        assert "coding" not in await (await c.get("/api/terms?route=" + SOURCE)).json()
    async with start(coding_source=SOURCE) as c:
        data = await (await c.get("/v1/models")).json()
        first, second = data["data"][0]["clear402"]
        assert "coding" not in first
        terms = await (await c.get("/api/terms?route=" + SOURCE)).json()
        assert second["coding"] == terms["coding"]
        assert terms["coding"]["tools"] and not terms["coding"]["early_reply"]
        assert (
            await c.post(PATH + "?unit=" + OTHER.unit, json=BODY, headers=BEARER)
        ).status == 400
        instructions = dict(CHAT, messages=[SYSTEM, *CHAT["messages"]])
        assert (await c.post(ROUTE, json=instructions)).status == 402
        r = await c.post(ROUTE, json=BODY)
        assert r.status == 402 and r.headers["X-Cashu"] == INFERENCE.challenge()
        check.assert_not_called()
        w.stage_pasted_clear_token.assert_not_called()
        assert (await c.post(ROUTE, json=CHAT, headers=BEARER)).status == 200
    infer.assert_awaited_once_with(MODEL, "Hello")


async def test_two_paid_turns_and_lost_reply(service, monkeypatch):
    start, w, infer, _ = service
    generate = AsyncMock(
        side_effect=[
            reply(dict(ASSISTANT, reasoning="private")),
            reply({"role": "assistant", "content": "Count only transitions."}, "stop"),
        ]
    )
    monkeypatch.setattr(coding, "generate", generate)
    async with start(
        coding_source=SOURCE, early=True, cipher=receiver_cipher("local")
    ) as c:
        r = await c.post(ROUTE, json=BODY, headers=BEARER)
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        first = await r.json()
        assert first["choices"] == [
            {"message": ASSISTANT, "finish_reason": "tool_calls", "index": 0}
        ]
        assert "ticket" not in first
    async with start(coding_source=SOURCE) as c:
        replay = await (
            await c.post(ROUTE, json=dict(reversed(list(BODY.items()))), headers=BEARER)
        ).json()
        assert replay["id"] == first["id"] and replay["choices"] == first["choices"]
        for changed in (
            dict(BODY, temperature=0),
            dict(BODY, tool_choice="none"),
            dict(BODY, messages=[dict(SYSTEM, content="Other"), BODY["messages"][1]]),
            dict(
                BODY,
                tools=[
                    dict(TOOL, function=dict(TOOL["function"], description="Other"))
                ],
            ),
            CHAT,
        ):
            assert (await c.post(ROUTE, json=changed, headers=BEARER)).status == 409
        w.stage_pasted_clear_token.return_value["event_id"] = "second"
        w.accept_pending_clear_receipt.return_value["event_id"] = "second"
        h = headers("follow-up")
        r = await c.post(ROUTE, json=FOLLOW, headers=h)
        assert r.status == 200
        choice = (await r.json())["choices"][0]
        assert choice["finish_reason"] == "stop"
        assert choice["message"]["content"] == "Count only transitions."
        altered = dict(
            FOLLOW, messages=FOLLOW["messages"][:-1] + [dict(RESULT, content="Other")]
        )
        assert (await c.post(ROUTE, json=altered, headers=h)).status == 409
    assert generate.await_count == 2
    generate.assert_awaited_with(MODEL, FOLLOW, 4096)
    assert w.accept_pending_clear_receipt.await_count == 2
    infer.assert_not_called()


async def test_pending_change_replays_original_call(change_case, monkeypatch):
    case = change_case
    generate = AsyncMock(return_value=reply())
    monkeypatch.setattr(coding, "generate", generate)
    case.split.side_effect = [SplitPendingError(TENDER), case.result]
    async with case.start(coding_source=SOURCE) as c:
        h = await offer(c)
        r = await c.post(ROUTE, json=BODY, headers=h)
        assert r.status == 503 and "tool_calls" not in await r.text()
    case.check.return_value = False
    async with case.start(coding_source=SOURCE) as c:
        changed = dict(BODY, temperature=0.5)
        assert (await c.post(ROUTE, json=changed, headers=h)).status == 409
        r = await c.post(ROUTE, json=BODY, headers=h)
        assert r.status == 200
        result = await r.json()
        assert result["choices"][0]["message"] == ASSISTANT
        assert result["payment"]["change_token"] == RETURNED
        assert result["payment"]["change"] == 9 and result["payment"]["charged"] == 1
        assert result["settlement"] == "settled"
    generate.assert_awaited_once()
    original, replay = case.split.await_args_list
    assert original.args[1:] == replay.args[1:] and original.kwargs == replay.kwargs
    with closing(sqlite3.connect(case.db)) as db:
        assert db.execute("select count(*) from pending_answers").fetchone() == (0,)
        assert db.execute("select count(*) from dispatches").fetchone() == (1,)


async def test_invalid_inputs_never_check_funds(service):
    start, w, _, check = service
    async with start(coding_source=SOURCE) as c:
        for body in [
            dict(BODY, stream=True),
            dict(BODY, tools=[TOOL, TOOL]),
            dict(BODY, tool_choice="required"),
            dict(BODY, provider="override"),
            dict(BODY, max_tokens=True),
            dict(BODY, n=2),
            dict(BODY, messages=[SYSTEM, SYSTEM, *CHAT["messages"]]),
            dict(BODY, messages=[SYSTEM, RESULT]),
            dict(BODY, messages=BODY["messages"] + [ASSISTANT]),
            dict(BODY, messages=FOLLOW["messages"] + [RESULT]),
            dict(
                BODY,
                messages=BODY["messages"]
                + [ASSISTANT, dict(RESULT, tool_call_id="other")],
            ),
            dict(BODY, messages=[SYSTEM, {"role": "user", "content": "x" * 65536}]),
            dict(
                BODY,
                messages=[SYSTEM, {"role": "user", "content": [{"type": "image"}]}],
            ),
        ]:
            assert (await c.post(ROUTE, json=body, headers=BEARER)).status == 400
    check.assert_not_called()
    w.stage_pasted_clear_token.assert_not_called()


async def test_invalid_model_response_does_not_consume_tender(service, monkeypatch):
    start, w, _, _ = service
    bad = [
        reply(ASSISTANT, "length"),
        reply(ASSISTANT, "stop"),
        reply(dict(ASSISTANT, tool_calls=[CALL, CALL])),
        reply(dict(ASSISTANT, tool_calls=[])),
        reply(
            dict(
                ASSISTANT,
                tool_calls=[
                    dict(CALL, function=dict(CALL["function"], arguments="[]"))
                ],
            )
        ),
        reply(
            dict(
                ASSISTANT,
                tool_calls=[
                    dict(CALL, function=dict(CALL["function"], name="unlisted"))
                ],
            )
        ),
        hosted.ProviderUnavailable(),
        reply(),
    ]
    generate = AsyncMock(side_effect=bad)
    monkeypatch.setattr(coding, "generate", generate)
    async with start(coding_source=SOURCE) as c:
        for i, _ in enumerate(bad[:-1]):
            r = await c.post(ROUTE, json=BODY, headers=BEARER)
            assert r.status == 502
            code = "coding_output_limit" if i == 0 else "coding_invalid_response"
            if i == len(bad) - 2:
                code = "provider_unavailable"
            assert r.headers["X-Clear402-Failure"] == code
            assert (await r.json())["error"]["code"] == code
            assert "lander.js" not in await r.text()
        assert r.headers["X-Clear402-Failure"] == "provider_unavailable"
        w.stage_pasted_clear_token.assert_not_called()
        assert (await c.post(ROUTE, json=BODY, headers=BEARER)).status == 200
    w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.parametrize(
    ("options", "limit", "expected"),
    [
        ({}, 4096, 4096),
        ({"max_completion_tokens": 2048}, 4096, 2048),
        ({"max_tokens": 8192}, 4096, 4096),
        ({"max_tokens": 3000}, "1500", 1500),
    ],
)
async def test_openrouter_wire_and_system_prompt(
    service, monkeypatch, options, limit, expected
):
    start, _, _, _ = service
    seen = []

    async def handle(request):
        seen.append((dict(request.headers), await request.json()))
        return web.json_response(
            reply({"role": "assistant", "content": "Ready."}, "stop")
        )

    app = web.Application()
    app.router.add_post("/chat/completions", handle)
    async with TestServer(app) as upstream:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(upstream.make_url("/")).rstrip("/")
        )
        monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "local-test")
        monkeypatch.setenv("CLEAR402_OPENROUTER_MAX_TOKENS", "1024")
        assert hosted.settings("openrouter")[1] == 1024
        async with start(coding_source=SOURCE, coding_max_tokens=limit) as c:
            terms = await (await c.get("/api/terms?route=" + SOURCE)).json()
            assert terms["coding"]["max_tokens"] == int(limit)
            assert terms["coding"]["timeout_seconds"] == 180
            body = dict(FOLLOW, **options)
            assert (await c.post(ROUTE, json=body, headers=headers())).status == 200
        assert await hosted.generate(MODEL, "Hello", []) == "Ready."
    [(h, payload), (_, ordinary)] = seen
    assert ordinary["max_tokens"] == 1024
    assert h["Authorization"] == "Bearer local-test"
    assert not {"x-cashu", "idempotency-key", "x-clear402-change"} & {
        key.lower() for key in h
    }
    assert payload == {
        "model": MODEL.split("://")[1],
        "messages": body["messages"],
        "tools": [TOOL],
        "tool_choice": "auto",
        "stream": False,
        "max_tokens": expected,
    }


@pytest.mark.parametrize(
    "failure",
    [
        "provider_unavailable",
        "coding_output_limit",
        "coding_invalid_response",
        "coding_timeout",
    ],
)
async def test_cancel_unavailable_coding_payment(change_case, monkeypatch, failure):
    generate = AsyncMock(
        side_effect=[
            {
                "coding_timeout": TimeoutError("private diagnostics"),
                "provider_unavailable": hosted.ProviderUnavailable(),
                "coding_output_limit": reply(ASSISTANT, "length"),
                "coding_invalid_response": reply(ASSISTANT, "stop"),
            }[failure]
        ]
    )
    monkeypatch.setattr(coding, "generate", generate)
    async with change_case.start(coding_source=SOURCE) as c:
        h = await offer(c)
        failed = await c.post(ROUTE, json=BODY, headers=h)
        assert failed.status == (504 if failure == "coding_timeout" else 502)
        assert failed.headers["X-Clear402-Failure"] == failure
        assert "private diagnostics" not in await failed.text()
        assert (await failed.json())["error"]["code"] == failure
        r = await c.post(test_change.CANCEL, headers=test_change.cancellation(h))
        assert r.status == 200 and (await r.json())["charged"] == 0
        replay = await c.post(ROUTE, json=BODY, headers=h)
        assert replay.status == 409
        assert replay.headers["X-Clear402-Failure"] == "purchase_cancelled"
    change_case.split.assert_not_called()
    generate.assert_awaited_once()


async def test_parallel_calls_and_developer_instructions(service, monkeypatch):
    start, _, _, _ = service
    second = dict(CALL, id="call_2")
    upstream = dict(ASSISTANT, tool_calls=[dict(CALL, index=0), dict(second, index=1)])
    monkeypatch.setattr(coding, "generate", AsyncMock(return_value=reply(upstream)))
    body = dict(BODY, messages=[dict(SYSTEM, role="developer"), BODY["messages"][1]])
    async with start(coding_source=SOURCE) as c:
        r = await c.post(ROUTE, json=body, headers=BEARER)
        assert r.status == 200
        msg = (await r.json())["choices"][0]["message"]
        assert msg["tool_calls"] == [CALL, second]
        body["messages"].extend([msg, dict(RESULT, tool_call_id="call_2"), RESULT])
        assert (await c.post(ROUTE, json=body)).status == 402
        body["messages"].extend([ASSISTANT, RESULT])
        assert (await c.post(ROUTE, json=body)).status == 400


async def test_invalid_coding_limit_only_checked_when_enabled(service):
    start, _, _, _ = service
    for value in ("oops", "0", "8193", "-1"):
        with pytest.raises(ValueError, match="CLEAR402_CODING_MAX_TOKENS"):
            start(coding_source=SOURCE, coding_max_tokens=value)
    async with start(coding_max_tokens="unused") as c:
        assert (await c.post(ROUTE, json=CHAT)).status == 402


@pytest.mark.parametrize("upstream_status", [408, 504, None])
async def test_coding_timeout_before_exact_payment(
    service, monkeypatch, upstream_status
):
    import asyncio

    start, w, _, _ = service

    async def handle(request):
        if upstream_status is None:
            await asyncio.sleep(0.15)
        return web.Response(status=upstream_status or 200, text="private upstream body")

    app = web.Application()
    app.router.add_post("/chat/completions", handle)
    async with TestServer(app) as upstream:
        monkeypatch.setitem(
            hosted.APIS, "openrouter", str(upstream.make_url("/")).rstrip("/")
        )
        monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "local-test")
        if upstream_status is None:
            monkeypatch.setattr(coding, "CODING_TIMEOUT_SECONDS", 0.03)
        async with start(coding_source=SOURCE) as c:
            r = await c.post(ROUTE, json=BODY, headers=BEARER)
            assert (
                r.status == 504 and r.headers["X-Clear402-Failure"] == "coding_timeout"
            )
            assert r.headers["Cache-Control"] == "no-store"
            assert (await r.json())["error"]["code"] == "coding_timeout"
            assert "private upstream body" not in await r.text()
            w.stage_pasted_clear_token.assert_not_called()
            w.accept_pending_clear_receipt.assert_not_called()
            monkeypatch.setattr(coding, "generate", AsyncMock(return_value=reply()))
            assert (await c.post(ROUTE, json=BODY, headers=BEARER)).status == 200
            w.accept_pending_clear_receipt.assert_awaited_once()
