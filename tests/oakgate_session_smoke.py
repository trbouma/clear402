"""Optional offline interop check with a trusted OakGate checkout and its test fixtures."""

import asyncio
import json
import os
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import test_session_inference as pilot
from test_sessions import CLOSE, OWNER, SPEND

case = pilot.case
setup = pilot.setup

# Use OakGate's pinned Acorn version independently of Clear402's environment.
# Only synthetic refunds cross stdin. Model the mint's spent set by proof ID.
SCAN = """
import asyncio
import json
import sys
sys.path.insert(0,"tests")
from test_scan_tokens import adapter_with_wallet

async def run():
    adapter,wallet = adapter_with_wallet()
    spent = set()
    pending = set()

    async def states(mint, ys):
        assert mint == "https://brazil-mint.safebox.dev"
        pending.update(ys)
        return {"states": [{"Y": y, "state": "SPENT" if y in spent else "UNSPENT"} for y in ys]}

    async def accept(event):
        assert event == "receipt" and pending and not spent.intersection(pending)
        spent.update(pending)
        pending.clear()
        return {"accepted": True}

    adapter._fetch_token_states.side_effect = states
    wallet.accept_pending_clear_receipt.side_effect = accept
    first, replay = json.load(sys.stdin)
    for token in (first,replay):
        assert adapter.inspect_scanned_token(token) == {
            "mint":"https://brazil-mint.safebox.dev","unit":"cmu-008057f10479383f","amount":70
        }
    assert (await adapter.accept_scanned_token(None, first))["accepted"]
    assert await adapter.accept_scanned_token(None, replay) == {"accepted":False,"token_status":"SPENT"}
    assert pending == spent
    wallet.stage_pasted_clear_token.assert_awaited_once()
    wallet.accept_pending_clear_receipt.assert_awaited_once()

asyncio.run(run())
"""


@pytest.mark.asyncio
async def test_replayed_refund_at_oakgate(setup, case, monkeypatch):
    oakgate = Path(os.environ["CLEAR402_TEST_OAKGATE"]).resolve(strict=True)
    monkeypatch.setattr(
        pilot.metered.Pilot, "generate", AsyncMock(return_value=pilot.output())
    )
    setup[1].accept_clear_payment_with_change.return_value = pilot.change()
    async with pilot.start(setup, case) as c:
        await pilot.fund(c)
        assert (await c.post(pilot.CHAT, json=pilot.TEXT, headers=SPEND)).status == 200
        shared = await (
            await c.post(CLOSE, headers={**OWNER, "X-Clear-Token-Format": "bech32m"})
        ).json()
    async with pilot.start(setup, case) as c:
        replay = await (await c.post(CLOSE, headers=OWNER)).json()
    assert shared["token"].startswith("cashub1") and replay["token"].startswith(
        "cashuB"
    )
    proc = await asyncio.create_subprocess_exec(
        oakgate / ".venv/bin/python",
        "-B",
        "-c",
        SCAN,
        cwd=oakgate,
        stdin=asyncio.subprocess.PIPE,
    )
    await proc.communicate(json.dumps([shared["token"], replay["token"]]).encode())
    assert proc.returncode == 0
