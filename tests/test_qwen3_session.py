"""Offline Qwen3 token sizing and session settlement with synthetic tools."""

import json
import sqlite3
from contextlib import closing
from unittest.mock import AsyncMock

import pytest
import test_session_inference as pilot
from test_coding import FOLLOW, TOOL

from clear402 import coding, metered, qwen3

case = pilot.case
setup = pilot.setup


def desktop():
    tools = [
        dict(
            TOOL,
            function=dict(
                TOOL["function"],
                name=f"workspace_{i}",
                description="Read a local file and return its contents to the assistant. "
                * 10,
            ),
        )
        for i in range(17)
    ]
    return dict(
        pilot.LOCAL_TEXT,
        tools=tools,
        tool_choice="auto",
        stream=False,
        messages=[
            {
                "role": "system",
                "content": "Use the tools to work on the project. " * 105,
            },
            {"role": "user", "content": "Write a clock in index.html. " * 20},
        ],
    )


def test_qwen3_tokens_and_template():
    tokenizer = qwen3.tokenizer()
    assert tokenizer.encode("Hello, world!").ids == [9707, 11, 1879, 0]
    assert tokenizer.encode("你好，世界！").ids == [108386, 3837, 99489, 6313]
    assert qwen3.count({"messages": [{"role": "user", "content": "Hello"}]}) == 17
    serialized = coding.canonical(FOLLOW)
    prompt = qwen3.render(FOLLOW)
    assert "<tools>" in prompt and "developer__read" in prompt
    assert "<tool_call>" in prompt and "lander.js" in prompt
    assert "<tool_response>\nscore++;\n</tool_response>" in prompt
    assert prompt.count("/no_think") == 1
    assert coding.canonical(FOLLOW) == serialized


@pytest.mark.asyncio
async def test_desktop_session_quotes_actual_prompt_and_recovers(
    setup, case, monkeypatch
):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    data = desktop()
    size = len(coding.canonical(data).encode())
    assert size > 16000
    estimate = qwen3.count(data)
    assert 0 < estimate < 8192 - 2048 - 256
    answer = dict(pilot.output(), model=pilot.LOCAL)
    answer["usage"].update(prompt_tokens=estimate + 6, total_tokens=estimate + 11)
    gen = AsyncMock(return_value=answer)
    monkeypatch.setattr(metered.Pilot, "generate", gen)
    pay = setup[1].accept_clear_payment_with_change
    pay.side_effect = [TimeoutError(), pilot.change(75, 3)]
    async with pilot.multi(setup, case) as c:
        await pilot.fund(c)
        for field in ("session_tokens", "input_bound"):
            r = await c.post(
                pilot.CHAT, json=dict(data, **{field: 1}), headers=pilot.KEY
            )
            assert r.status == 400
        gen.assert_not_awaited()
        r = await c.post(pilot.CHAT, json=data, headers=pilot.KEY)
        assert r.status == 503 and await pilot.balance(c) == (0, 75)
        sent, limit = gen.await_args.args
        assert (
            limit == 150
            and sent["tools"] == data["tools"]
            and sent["messages"] == data["messages"]
        )
    with closing(sqlite3.connect(setup[2])) as db:
        terms = json.loads(
            db.execute("SELECT terms FROM metered_receipts").fetchone()[0]
        )
        assert terms["input_bound"] == estimate + 256 and terms["max_tokens"] == 150

    def unavailable():
        raise OSError("tokenizer unavailable")

    monkeypatch.setattr(qwen3, "tokenizer", unavailable)
    async with pilot.multi(setup, case) as c:
        assert (await c.post(pilot.RECOVER, headers=pilot.OWNER)).status == 200
        assert (await c.post(pilot.CHAT, json=data, headers=pilot.KEY)).status == 200
        assert await pilot.balance(c) == (72, 0)
        # The fallback applies the byte limit only to a fresh purchase.
        r = await c.post(pilot.CHAT, json=data, headers=pilot.SPEND)
        assert (
            r.status == 400
            and (await r.json())["error"]["code"] == "context_length_exceeded"
        )
        assert await pilot.balance(c) == (72, 0)
        gen.assert_awaited_once()


@pytest.mark.asyncio
async def test_native_quote_keeps_byte_bound(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    async with pilot.multi(setup, case) as c:
        path = pilot.CHAT + "?route=" + metered.BOUMSTER_CODING
        payload = dict(pilot.LOCAL_TEXT, stream=False)
        r = await c.post(path, json=dict(payload, max_charge=50))
        assert r.status == 402
        terms = (await r.json())["terms"]
        assert terms["input_bound"] == len(coding.canonical(payload).encode()) + 256
        assert (await c.post(path, json=dict(desktop(), max_charge=50))).status == 400
