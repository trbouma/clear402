"""Session deposits use the mock Clear Brazil Unix socket, never real funds."""

import asyncio
from pathlib import Path

import pytest
import test_funding as mint
from acorn.token_codec import cashub_to_bech32m

from clear402 import funding as f

case = mint.case
pytestmark = pytest.mark.asyncio
CREATE = "/v1/session/create"
BALANCE = "/v1/session/balance"
CLOSE = "/v1/session/close"
OWNER = {"Authorization": "Bearer rk-" + "a" * 64}
SPEND = {"Authorization": "Bearer sk-" + "b" * 64}
HEADERS = {**OWNER, "Idempotency-Key": "c" * 64}
BODY = {"token": mint.OLD, "api_key_hash": f.digest("b" * 64)}
FRESH = mint.token(75, "fresh")


async def test_disabled(case):
    async with case.start(tokens=True) as client:
        assert (await client.post(CREATE, headers=HEADERS, json=BODY)).status == 404
        assert (await client.get(BALANCE)).status == 404
        assert (await client.post(CLOSE)).status == 404
    with pytest.raises(ValueError, match="require"):
        case.start(sessions=True)
    assert not case.called


async def test_lost_create_and_close_responses(case):
    async with case.start(tokens=True, sessions=True) as client:
        first = await client.post(CREATE, headers=HEADERS, json=BODY)
        assert first.status == 200
        result = await first.json()
        assert result == {
            **f.TERMS,
            "session_id": result["session_id"],
            "state": "active",
            "available": 75,
            "reserved": 0,
        }
    async with case.start(tokens=True, sessions=True) as client:
        replay = await client.post(CREATE, headers=HEADERS, json=BODY)
        assert await replay.json() == result
        for auth in (OWNER, SPEND):
            r = await client.get(BALANCE, headers=auth)
            assert r.headers["Cache-Control"] == "no-store"
            assert await r.json() == result
        assert (await client.post(CLOSE, headers=SPEND)).status == 403
        assert (
            await client.post(CLOSE, headers={"Authorization": "Bearer rk-" + "b" * 64})
        ).status == 401
        r = await client.post(CLOSE, headers=OWNER)
        refund = await r.json()
        assert (
            refund["token"] == FRESH
            and refund["refund"] == 75
            and refund["available"] == 0
        )
    async with case.start(tokens=True, sessions=True) as client:
        assert await (await client.post(CLOSE, headers=OWNER)).json() == refund
        assert (await client.get(BALANCE, headers=SPEND)).status == 401
        assert await (await client.post(CREATE, headers=HEADERS, json=BODY)).json() == {
            **result,
            "state": "closed",
            "available": 0,
        }
    assert len(case.keys) == 1
    disk = Path(str(case.data) + ".funding").read_bytes()
    for secret in (mint.OLD, FRESH, case.keys[0], "a" * 64, "b" * 64, "c" * 64):
        assert secret.encode() not in disk


async def test_pending_recovery_after_lost_mint_reply(case):
    case.fail = "/v1/token/refresh"
    async with case.start(tokens=True, sessions=True) as client:
        r = await client.post(CREATE, headers=HEADERS, json=BODY)
        assert r.status == 503 and mint.NEW not in await r.text()
        pending = await (await client.get(BALANCE, headers=OWNER)).json()
        assert pending["available"] == 0 and pending["state"] == "pending"
        assert (await client.post(CLOSE, headers=OWNER)).status == 409
    case.fail = ""
    case.mode = "drain"
    async with case.start(tokens=True, sessions=True) as client:
        active = await (await client.post(CREATE, headers=HEADERS, json=BODY)).json()
        assert (
            active["available"] == 75 and active["session_id"] == pending["session_id"]
        )
    assert case.keys[0] == case.keys[1] != HEADERS["Idempotency-Key"]
    assert case.inputs == [{"token": mint.OLD}] * 2


async def test_isolation_and_conflicts(case):
    other = {"Authorization": "Bearer rk-" + "d" * 64, "Idempotency-Key": "e" * 64}
    async with case.start(tokens=True, sessions=True) as client:
        assert (await client.post(CREATE, headers=HEADERS, json=BODY)).status == 200
        for headers, body in [
            (HEADERS, dict(BODY, token=mint.NEW)),
            (HEADERS, dict(BODY, api_key_hash="f" * 64)),
            (other, dict(BODY, token=mint.NEW)),
            (other, dict(BODY, api_key_hash="f" * 64)),
            (other, dict(BODY, api_key_hash="f" * 64, token=mint.token(1, "fresh"))),
        ]:
            assert (await client.post(CREATE, headers=headers, json=body)).status == 409
        assert (
            await client.get(BALANCE, headers={"Authorization": other["Authorization"]})
        ).status == 401
        assert (await (await client.get(BALANCE, headers=OWNER)).json())[
            "available"
        ] == 75
    assert len(case.keys) == 1


async def test_reject_invalid_deposits(case):
    async with case.start(tokens=True, sessions=True) as client:
        for headers, body in [
            (HEADERS, dict(BODY, token=mint.token(75, "bad", "sat"))),
            (HEADERS, dict(BODY, token=mint.token(1024, "large"))),
            (HEADERS, dict(BODY, api_key_hash=f.digest("a" * 64))),
            (HEADERS, dict(BODY, api_key_hash="bad")),
            ({**HEADERS, "X-Cashu": mint.OLD}, BODY),
            ({**HEADERS, **SPEND}, BODY),
            (OWNER, BODY),
        ]:
            assert (
                400
                <= (await client.post(CREATE, headers=headers, json=body)).status
                < 500
            )
    assert not case.called


async def test_concurrent_creation(case, monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()
    original = f.Backend.exchange

    async def paused(*args):
        started.set()
        await release.wait()
        return await original(*args)

    monkeypatch.setattr(f.Backend, "exchange", paused)
    async with case.start(tokens=True, sessions=True) as client:
        first = asyncio.create_task(client.post(CREATE, headers=HEADERS, json=BODY))
        try:
            await asyncio.wait_for(started.wait(), 2)
            assert (await client.post(CREATE, headers=HEADERS, json=BODY)).status == 409
            assert (await client.post(CLOSE, headers=OWNER)).status == 409
        finally:
            release.set()
        assert (await first).status == 200
    assert len(case.keys) == 1


async def test_bech32m(case):
    async with case.start(tokens=True, sessions=True) as client:
        body = dict(BODY, token=cashub_to_bech32m(mint.OLD))
        assert (await client.post(CREATE, headers=HEADERS, json=body)).status == 200
        r = await client.post(
            CLOSE, headers={**OWNER, "X-Clear-Token-Format": "bech32m"}
        )
        assert (await r.json())["token"] == cashub_to_bech32m(FRESH)


async def test_invalid_refresh_does_not_fund_or_refund(case):
    case.bad = {"token": mint.OLD}
    async with case.start(tokens=True, sessions=True) as client:
        r = await client.post(CREATE, headers=HEADERS, json=BODY)
        assert r.status == 503
        assert (await (await client.get(BALANCE, headers=SPEND)).json())[
            "available"
        ] == 0
        assert (await client.post(CLOSE, headers=OWNER)).status == 409
        case.bad = {}
        assert (await client.post(CREATE, headers=HEADERS, json=BODY)).status == 200
        assert case.keys[0] == case.keys[1]


async def test_expired_pending_deposit_never_reissues(case, monkeypatch):
    from types import SimpleNamespace

    from clear402 import sessions

    case.fail = "/v1/token/refresh"
    async with case.start(tokens=True, sessions=True) as client:
        assert (await client.post(CREATE, headers=HEADERS, json=BODY)).status == 503
        future = sessions.time.time() + f.RECOVERY_SECONDS + 1
        monkeypatch.setattr(sessions, "time", SimpleNamespace(time=lambda: future))
        r = await client.post(CREATE, headers=HEADERS, json=BODY)
        assert r.status == 409 and (await r.json())["error"] == "review_required"
        assert (await client.post(CLOSE, headers=OWNER)).status == 409
        assert len(case.keys) == 1
