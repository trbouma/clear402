"""Run explicitly with CLEAR402_TEST_GOOSE set to a trusted local Goose binary."""

import asyncio
import os
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import test_session_inference as pilot
from aiohttp import web

case = pilot.case
setup = pilot.setup


@pytest.mark.asyncio
async def test_goose_openai(case, setup, monkeypatch, tmp_path):
    exe = Path(os.environ["CLEAR402_TEST_GOOSE"]).resolve(strict=True)
    received = []
    requests = []

    async def generate(data, limit):
        await asyncio.sleep(0.15)  # allow a concurrent background request
        if data.get("tools") and data["messages"][-1]["role"] == "user":
            answer = pilot.output(tool=True)
            answer["choices"][0]["message"]["tool_calls"][0]["function"] = {
                "name": "load_skill",
                "arguments": '{"name":"demo-greeting"}',
            }
            return answer
        if data["messages"][-1]["role"] == "tool":
            received.append(data["messages"][-1]["content"])
        return pilot.output()

    monkeypatch.setattr(
        pilot.metered.Pilot, "generate", AsyncMock(side_effect=generate)
    )
    setup[1].accept_clear_payment_with_change.side_effect = [
        pilot.change(75 - 5 * i, 5, f"change-{i}") for i in range(4)
    ]

    @web.middleware
    async def record(request, handler):
        response = await handler(request)
        if request.path in ("/v1/models", pilot.CHAT):
            assert request.headers["Authorization"] == pilot.SPEND["Authorization"]
            requests.append((request.path, response.status))
        return response

    client = pilot.start(setup, case)
    client.app.middlewares.append(record)
    home = tmp_path / "home"
    skill = home / ".agents/skills/demo-greeting/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: demo-greeting\ndescription: Greeting test\n---\nhello-fixture\n"
    )
    async with client:
        await pilot.fund(client)
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home),
            "XDG_DATA_HOME": str(home),
            "XDG_STATE_HOME": str(home),
            "GOOSE_DISABLE_KEYRING": "1",
            "GOOSE_TELEMETRY_ENABLED": "false",
            "OPENAI_BASE_URL": str(client.make_url("/v1")),
            "OPENAI_API_KEY": pilot.SPEND["Authorization"].split()[1],
            "HTTPS_PROXY": "http://127.0.0.1:1",
            "HTTP_PROXY": "http://127.0.0.1:1",
            "NO_PROXY": "127.0.0.1,localhost",
        }
        proc = await asyncio.create_subprocess_exec(
            exe,
            "run",
            "--no-session",
            "--no-profile",
            "--provider",
            "openai",
            "--model",
            pilot.MODEL,
            "-t",
            "Say hello.",
            cwd=home,
            env=env,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), 30)
            assert proc.returncode == 0 and "Hi 🌍" in out.decode()
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        assert any("hello-fixture" in text for text in received)
        assert ("/v1/models", 200) in requests
        assert all(status == 200 for _, status in requests)
        calls = requests.count((pilot.CHAT, 200))
        assert calls >= 2 and await pilot.balance(client) == (75 - 5 * calls, 0)
        refund = await (await client.post(pilot.CLOSE, headers=pilot.OWNER)).json()
        assert refund["refund"] == 75 - 5 * calls
