"""Offline funding gateway with a private socket and disposable token data."""

import asyncio
import base64
import hashlib
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import cbor2
import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from stroma import Entities, Keys
from test_service import wallet

from clear402 import create_app
from clear402 import funding as f
from clear402.settlement import receiver_cipher

pytestmark = pytest.mark.asyncio
QUOTE = "/v1/funding/quote"
CLAIM = "/v1/funding/claim"
REF = "a" * 32
STATUS = QUOTE + "/" + REF
AUTH = "1" * 64
AUTH_HEADER = {"Authorization": "Bearer " + AUTH}
KEY = "Idempotency-Key"
HEADERS = {**AUTH_HEADER, KEY: "2" * 64}
CREATE = {KEY: "3" * 64}
BODY = {
    "amount": 100,
    "unit": f.CREDIT.unit,
    "keyset_id": f.CREDIT.keyset,
    "claim_hash": hashlib.sha256(bytes.fromhex(AUTH)).hexdigest(),
}


def token(amount, label, unit=f.CREDIT.unit):
    notes = [
        {"s": label + str(i), "a": 1 << i, "c": b"\x02" + b"x" * 32}
        for i in range(amount.bit_length())
        if amount & (1 << i)
    ]
    obj = {
        "m": f.CREDIT.mint,
        "u": unit,
        "t": [{"i": bytes.fromhex(f.CREDIT.keyset), "p": notes}],
    }
    return "cashuB" + base64.urlsafe_b64encode(cbor2.dumps(obj)).decode().rstrip("=")


def qr(receiver=f.RECEIVER):
    profile = Entities.encode(
        "nprofile",
        {"pubkey": Keys(pub_k=receiver).public_key_hex(), "relay": [f.RELAY]},
    )
    obj = {
        "i": REF,
        "a": 100,
        "m": [f.CREDIT.mint],
        "mp": False,
        "s": True,
        "u": f.CREDIT.unit,
        "t": [{"t": "nostr", "a": profile, "g": [["n", "17"]]}],
    }
    return "creqA" + base64.urlsafe_b64encode(cbor2.dumps(obj, canonical=True)).decode()


OLD = token(75, "existing")
NEW = token(100, "topup")
BOTH = token(175, "merged")
COMBINED = {"quote": REF, "token": OLD}


@pytest_asyncio.fixture
async def case(tmp_path):
    s = SimpleNamespace(
        status="UNPAID",
        request=qr(),
        fail="",
        keys=[],
        claims=0,
        data=tmp_path / "receipts.sqlite3",
        mode="on",
        replacement=BOTH,
        called=[],
        gate=None,
    )
    expiry = int(time.time()) + 300

    async def handler(request):
        s.called.append(request.path)
        obj = {
            **f.TERMS,
            "quote": REF,
            "amount": 100,
            "expires": expiry,
            "status": s.status,
        }
        if request.path == f.QUOTE:
            assert request.headers[KEY] == CREATE[KEY]
            assert await request.json() == BODY
            if s.status == "UNPAID":
                obj["request"] = s.request
        elif request.path == f.QUOTE + "/" + REF:
            assert request.headers["Authorization"] == AUTH_HEADER["Authorization"]
        elif request.path == f.CLAIM:
            assert request.headers["Authorization"] == AUTH_HEADER["Authorization"]
            assert await request.json() == {"quote": REF}
            s.claims += 1
            s.status = "CLAIMED"
            obj.update(status=s.status, token=getattr(s, "incoming", NEW))
            if s.gate:
                await s.gate.wait()
        elif request.path == "/v1/info":
            obj = {
                "clear_token_consolidate": {
                    "mode": s.mode,
                    "fee": 0,
                    "path": f.MERGE,
                    "recovery_seconds": 86400,
                }
            }
        elif request.path == "/v1/checkstate":
            ys = (await request.json())["Ys"]
            obj = {
                "states": [
                    {"Y": y, "state": getattr(s, "proof_state", "UNSPENT")} for y in ys
                ]
            }
        elif request.path == f.MERGE:
            assert "Authorization" not in request.headers
            assert (await request.json())["tokens"] == [NEW, OLD]
            s.keys.append(request.headers[KEY])
            obj = {**f.TERMS, "amount": 175, "token": s.replacement}
        else:
            raise AssertionError
        if request.path == s.fail:
            return web.Response(status=503, text=NEW)
        return web.json_response(obj)

    mint = web.Application()
    mint.router.add_route("*", "/{tail:.*}", handler)
    runner = web.AppRunner(mint)
    await runner.setup()
    import tempfile

    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        path = folder + "/mint.sock"
        await web.UnixSite(runner, path).start()
        s.w = wallet()
        s.infer = AsyncMock()

        def start(enabled=True):
            return TestClient(
                TestServer(
                    create_app(
                        f.CREDIT,
                        s.w,
                        s.data,
                        infer=s.infer,
                        cipher=receiver_cipher("test-only"),
                        funding_socket=path if enabled else "",
                    )
                )
            )

        s.start = start
        try:
            yield s
        finally:
            await runner.cleanup()
        s.infer.assert_not_called()
        assert not s.w.method_calls


async def create(c):
    r = await c.post(QUOTE, json=BODY, headers=CREATE)
    assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
    return await r.json()


async def test_off(case):
    async with case.start(False) as c:
        assert (await c.post(QUOTE)).status == 404
        assert "funding" not in await (await c.get("/info")).json()
        models = await (await c.get("/v1/models")).json()
    assert not case.called
    async with case.start() as c:
        assert (await (await c.get("/info")).json())["funding"] == f.DISCOVERY
        assert models == await (await c.get("/v1/models")).json()


async def test_plain(case):
    async with case.start() as c:
        q = await create(c)
        assert q["request"] == qr() and q == await create(c)
        assert (await c.get(STATUS)).status == 400
        assert (
            await c.get(STATUS, headers={"Authorization": "Bearer " + "0" * 64})
        ).status == 404
        for state in ("UNPAID", "DETECTED", "EXPIRED"):
            case.status = state
            r = await c.get(STATUS, headers=AUTH_HEADER)
            assert (await r.json())["status"] == state
            assert (
                await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
            ).status == 409
        assert not case.claims
        case.status = "PAID"
        r = await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
        result = await r.json()
        assert (
            result["token"] == NEW
            and result["funded_amount"] == result["amount"] == 100
        )
    async with case.start() as c:
        r = await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
        assert await r.json() == result
        assert case.claims == 1
        assert (await c.post(CLAIM, json=COMBINED, headers=HEADERS)).status == 409


@pytest.mark.parametrize("timeout", [f.CLAIM, f.MERGE, ""])
async def test_recover(case, timeout):
    async with case.start() as c:
        await create(c)
        case.status = "PAID"
        case.fail = timeout
        r = await c.post(CLAIM, json=COMBINED, headers=HEADERS)
        if timeout:
            assert r.status == 503 and NEW not in await r.text()
            assert (
                await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
            ).status == 409
    case.fail = ""
    async with case.start() as c:
        r = await c.post(CLAIM, json=COMBINED, headers=HEADERS)
        result = await r.json()
        assert result["amount"] == 175 and result["funded_amount"] == 100
        assert result["token"] == BOTH
        assert (await create(c))["status"] == "CLAIMED"
        assert (
            await c.post(CLAIM, json=COMBINED, headers={**HEADERS, KEY: "4" * 64})
        ).status == 409
        assert case.claims == 1 + (timeout == f.CLAIM)
        assert len(set(case.keys)) == 1 and len(case.keys) == 1 + (timeout == f.MERGE)
    raw = (case.data.parent / (case.data.name + ".funding")).read_bytes()
    assert not any(
        x.encode() in raw for x in (OLD, NEW, BOTH, case.keys[0], AUTH, HEADERS[KEY])
    )


async def test_reject(case):
    async with case.start() as c:
        for body in [
            {**BODY, "mint": "http://localhost"},
            {**BODY, "unit": "sat"},
            {**BODY, "amount": True},
            {**BODY, "amount": 1001},
        ]:
            assert (await c.post(QUOTE, json=body, headers=CREATE)).status == 400
        assert not case.called
        case.request = qr(Keys().public_key_bech32())
        assert (await c.post(QUOTE, json=BODY, headers=CREATE)).status == 502
        case.request = qr()
        await create(c)
        case.status = "PAID"
        for t in [token(1, "other", "sat"), token(901, "large"), "bad"]:
            assert (
                await c.post(CLAIM, json={"quote": REF, "token": t}, headers=HEADERS)
            ).status == 400
        case.proof_state = "SPENT"
        r = await c.post(CLAIM, json=COMBINED, headers=HEADERS)
        assert (await r.json())["error"] == "existing_unavailable"
        case.mode = "off"
        assert (await c.post(CLAIM, json=COMBINED, headers=HEADERS)).status == 409
        assert case.claims == 0
        assert (await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)).status == 200


async def test_concurrent(case):
    async with case.start() as c:
        await create(c)
        case.status = "PAID"
        case.gate = asyncio.Event()
        task = asyncio.create_task(c.post(CLAIM, json=COMBINED, headers=HEADERS))
        try:
            async with asyncio.timeout(3):
                while not case.claims:
                    await asyncio.sleep(0.01)
            assert (await c.post(CLAIM, json=COMBINED, headers=HEADERS)).status == 409
        finally:
            case.gate.set()
        assert (await task).status == 200
        assert len(case.keys) == 1


async def test_irrecoverable_merge_never_returns_intermediate(case, monkeypatch):
    async with case.start() as c:
        await create(c)
        case.status = "PAID"
        case.replacement = NEW
        r = await c.post(CLAIM, json=COMBINED, headers=HEADERS)
        assert r.status == 503 and NEW not in await r.text()
        s = await (await c.get(STATUS, headers=AUTH_HEADER)).json()
        assert s["status"] == "PAID" and "token" not in s
        now = time.time()
        monkeypatch.setattr(f, "time", SimpleNamespace(time=lambda: now + 86400))
        r = await c.post(CLAIM, json=COMBINED, headers=HEADERS)
        assert r.status == 409 and (await r.json())["error"] == "review_required"
        assert len(case.keys) == 1


async def test_mint_failure_does_not_disable_inference_routes(case):
    async with case.start() as c:
        case.fail = f.QUOTE
        r = await c.post(QUOTE, json=BODY, headers=CREATE)
        assert r.status == 503 and NEW not in await r.text()
        assert (await c.get("/health")).status == 200
        assert (await c.get("/v1/models")).status == 200
        assert (
            await c.post(
                "/v1/chat/completions",
                json={
                    "model": "gemma3:1b",
                    "messages": [{"role": "user", "content": "test"}],
                },
            )
        ).status == 402


async def test_unauthorized_claim_and_changed_token(case):
    async with case.start() as c:
        await create(c)
        case.status = "PAID"
        denied = {**HEADERS, "Authorization": "Bearer " + "0" * 64}
        assert (await c.post(CLAIM, json=COMBINED, headers=denied)).status == 404
        assert not case.claims
        assert (await c.post(CLAIM, json=COMBINED, headers=HEADERS)).status == 200
        changed = {**COMBINED, "token": token(75, "other")}
        assert (await c.post(CLAIM, json=changed, headers=HEADERS)).status == 409
        assert len(case.keys) == case.claims == 1


async def test_many_small_notes_preserve_header_limit(case):
    notes = [
        {"s": "s" * 64 + str(i), "a": 1, "c": b"\x02" + b"x" * 32} for i in range(100)
    ]
    payload = {
        "m": f.CREDIT.mint,
        "u": f.CREDIT.unit,
        "t": [{"i": bytes.fromhex(f.CREDIT.keyset), "p": notes}],
    }
    case.incoming = "cashuB" + base64.urlsafe_b64encode(cbor2.dumps(payload)).decode()
    assert len(case.incoming) > 8192
    with pytest.raises(ValueError, match="Invalid token"):
        f.CREDIT.token_proofs(case.incoming)
    async with case.start() as c:
        await create(c)
        case.status = "PAID"
        r = await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
        assert r.status == 200 and (await r.json())["token"] == case.incoming
