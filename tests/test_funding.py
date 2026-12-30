"""Offline funding gateway with a private socket and disposable token data."""

import asyncio
import base64
import hashlib
import json
import sqlite3
import time
from contextlib import closing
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


def token(amount, label, unit=None, *, credit=f.CREDIT):
    notes = [
        {"s": label + str(i), "a": 1 << i, "c": b"\x02" + b"x" * 32}
        for i in range(amount.bit_length())
        if amount & (1 << i)
    ]
    obj = {
        "m": credit.mint,
        "u": credit.unit if unit is None else unit,
        "t": [{"i": bytes.fromhex(credit.keyset), "p": notes}],
    }
    return "cashuB" + base64.urlsafe_b64encode(cbor2.dumps(obj)).decode().rstrip("=")


def qr(receiver=f.RECEIVER, *, credit=f.CREDIT, relay=f.RELAY, ref=REF, amount=100):
    profile = Entities.encode(
        "nprofile",
        {"pubkey": Keys(pub_k=receiver).public_key_hex(), "relay": [relay]},
    )
    obj = {
        "i": ref,
        "a": amount,
        "m": [credit.mint],
        "mp": False,
        "s": True,
        "u": credit.unit,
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
        qr_credit = getattr(s, "qr_credit", f.CREDIT)
        obj = {
            "mint": qr_credit.mint, **selector(qr_credit),
            "quote": getattr(s, "session_ref", REF),
            "amount": getattr(s, "amount", 100),
            "expires": expiry,
            "status": s.status,
        }

        def check_auth():
            if not getattr(s, "session_page", False):
                assert request.headers["Authorization"] == AUTH_HEADER["Authorization"]
                return
            auth = f.credential(request, "Authorization", "Bearer ")
            assert hashlib.sha256(bytes.fromhex(auth)).hexdigest() == s.verifier
            s.claim_secret = auth

        if request.path == f.QUOTE:
            if getattr(s, "session_page", False):
                body = await request.json()
                assert body == dict(BODY, **selector(qr_credit), amount=obj["amount"], claim_hash=body["claim_hash"])
                assert getattr(s, "quote_key", request.headers[KEY]) == request.headers[KEY]
                s.quote_key = request.headers[KEY]
                s.verifier = body["claim_hash"]
            else:
                assert request.headers[KEY] == CREATE[KEY]
                assert await request.json() == dict(BODY, amount=obj["amount"])
            if s.status == "UNPAID":
                obj["request"] = s.request
        elif request.path == f.QUOTE + "/" + obj["quote"]:
            check_auth()
        elif request.path == f.CLAIM:
            check_auth()
            assert await request.json() == {"quote": obj["quote"]}
            s.claims += 1
            s.status = "CLAIMED"
            obj.update(status=s.status, token=getattr(s, "incoming", NEW))
            if s.gate:
                await s.gate.wait()
        elif request.path == "/v1/keysets":
            assert request.method == "GET" and "Authorization" not in request.headers
            obj = {"keysets": s.keysets}
        elif request.path == "/v1/info":
            obj = {
                "mint_url": getattr(s, "exchange_credit", f.CREDIT).mint,
                "clear_token_consolidate": {
                    "mode": s.mode,
                    "fee": 0,
                    "path": f.MERGE,
                    "recovery_seconds": 86400,
                },
            }
            for op in ("refresh", "split"):
                obj["clear_token_" + op] = {
                    "mode": s.mode,
                    "path": "/v1/token/" + op,
                    "fee": 0,
                    "recovery_seconds": 86400,
                } | getattr(s, "cap", {})
        elif request.path in ("/v1/token/split", "/v1/token/refresh"):
            assert "Authorization" not in request.headers
            data = await request.json()
            s.keys.append(request.headers[KEY])
            if not hasattr(s, "inputs"):
                s.inputs = []
            if s.inputs and data != s.inputs[0]:
                return web.Response(status=409)
            s.inputs.append(data)
            obj = {**f.TERMS, "amount": getattr(s, "refresh_amount", 75)}
            if "amount" in data:
                n = data["amount"]
                obj.update(
                    payment={"amount": n, "token": token(n, "payment")},
                    change={"amount": 75 - n, "token": token(75 - n, "change")},
                )
            else:
                credit = getattr(s, "exchange_credit", f.CREDIT)
                obj.update(
                    mint=credit.mint,
                    unit=credit.unit,
                    keyset_id=credit.keyset,
                    token=token(obj["amount"], "fresh", credit=credit),
                )
            s.exchange = obj.copy()
            obj.update(extra="private", **getattr(s, "bad", {}))
        elif request.path == "/v1/checkstate":
            ys = (await request.json())["Ys"]
            obj = {
                "states": [
                    {"Y": y, "state": getattr(s, "proof_state", "UNSPENT")} for y in ys
                ]
            }
            obj["states"] = getattr(s, "rows", list(reversed(obj["states"])))
        elif request.path == f.MERGE:
            assert "Authorization" not in request.headers
            assert (await request.json())["tokens"] == getattr(s, "merge_inputs", [NEW, OLD])
            s.keys.append(request.headers[KEY])
            obj = {**f.TERMS, "amount": getattr(s, "combined", 175), "token": s.replacement}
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

        s.path = path

        def start(enabled=True, *, tokens=False, extra="", policies=(), refresh_max="", sessions=False):
            routes = {f.CREDIT: "gemma3:1b"}
            routes.update({p: "gemma3:1b" for p in policies})
            return TestClient(
                TestServer(
                    create_app(
                        f.CREDIT,
                        s.w,
                        s.data,
                        infer=s.infer,
                        cipher=receiver_cipher("test-only"),
                        funding_socket=path if enabled else "",
                        funding_tokens=tokens,
                        sessions=sessions,
                        routes=routes,
                        funding_routes=extra,
                        inference_refresh_max=refresh_max,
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
            {**BODY, "amount": 100001},
            {**BODY, "amount": 99999.5},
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


Y1 = "02" + "1" * 64
Y2 = "03" + "2" * 64
CHECK = "/v1/funding/checkstate"
REFRESH = "/v1/funding/refresh"
SPLIT = "/v1/funding/split"
SPLIT_BODY = {"token": OLD, "amount": 1}


async def test_token_opt_in(case):
    for enabled, tokens in [(False, True), (True, False)]:
        async with case.start(enabled, tokens=tokens) as c:
            offer = (await (await c.get("/info")).json()).get("funding", {})
            assert not set(f.TOKEN_PATHS).intersection(offer)
            for path in (REFRESH, SPLIT, CHECK):
                assert (await c.post(path)).status == 404
    assert not case.called


@pytest.mark.parametrize("path", [REFRESH, SPLIT])
async def test_exchange_recovery(case, path):
    body = SPLIT_BODY if path == SPLIT else {"token": OLD}
    upstream = path.replace("funding", "token")
    case.fail = upstream
    async with case.start(tokens=True) as c:
        offer = (await (await c.get("/info")).json())["funding"]
        assert offer == {
            **f.DISCOVERY,
            **f.TOKEN_PATHS,
            "max_ys": 128,
            "recovery_seconds": 86400,
        }
        r = await c.post(path, json=body, headers=CREATE)
        assert r.status == 503 and NEW not in await r.text()
    case.fail = ""
    case.mode = "drain"
    async with case.start(tokens=True) as c:
        r = await c.post(path, json=body, headers=CREATE)
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        result = await r.json()
        assert result == case.exchange
        assert case.keys == [CREATE[KEY]] * 2
        assert case.inputs == [body] * 2
        assert case.called == ["/v1/info", upstream] * 2
        changed = dict(body, token=token(75, "other"))
        assert (await c.post(path, json=changed, headers=CREATE)).status == 409


@pytest.mark.parametrize(
    "path,body,headers",
    [
        (REFRESH, {"token": OLD}, {}),
        (REFRESH, {"token": OLD}, HEADERS),
        (REFRESH, {"token": token(1, "wrong", "sat")}, CREATE),
        (REFRESH, {"token": token(1001, "high")}, CREATE),
        (REFRESH, {"token": OLD, "mint": "https://other.invalid"}, CREATE),
        (SPLIT, SPLIT_BODY, {KEY: "short"}),
        (SPLIT, dict(SPLIT_BODY, amount=True), CREATE),
        (SPLIT, dict(SPLIT_BODY, amount=0), CREATE),
        (SPLIT, dict(SPLIT_BODY, amount=75), CREATE),
        (SPLIT, dict(SPLIT_BODY, amount=76), CREATE),
        (CHECK, {"Ys": [Y1, Y1]}, {}),
        (CHECK, {"Ys": [Y1], "token": OLD}, {}),
        (CHECK, {"Ys": []}, {}),
        (CHECK, {"Ys": [OLD]}, {}),
        (CHECK, {"Ys": [Y1]}, CREATE),
        (CHECK, {"Ys": ["02" + format(i, "064x") for i in range(129)]}, {}),
    ],
)
async def test_reject_before_contact(case, path, body, headers):
    async with case.start(tokens=True) as c:
        assert (await c.post(path, json=body, headers=headers)).status == 400
    assert not case.called


async def test_exchange_capabilities(case):
    async with case.start(tokens=True) as c:
        for cap in (
            {"path": "/other"},
            {"mode": "off"},
            {"fee": 1},
            {"recovery_seconds": 1},
        ):
            case.cap = cap
            r = await c.post(SPLIT, json=SPLIT_BODY, headers=CREATE)
            assert r.status == 409
    assert case.called == ["/v1/info"] * 4


@pytest.mark.parametrize(
    "path,bad",
    [
        (REFRESH, {"token": OLD}),
        (REFRESH, {"amount": 74}),
        (REFRESH, {"unit": "other"}),
        (REFRESH, {"token": token(75, "bad", "sat")}),
        (SPLIT, {"payment": {"amount": 1, "token": token(1, "existing")}}),
        (SPLIT, {"change": {"amount": 74, "token": token(73, "wrong")}}),
        (
            SPLIT,
            {
                "payment": {"amount": 5, "token": token(5, "same")},
                "change": {"amount": 70, "token": token(70, "same")},
            },
        ),
    ],
)
async def test_untrusted_exchange(case, path, bad):
    case.bad = bad
    body = {"token": OLD} if path == REFRESH else SPLIT_BODY
    if "payment" in bad and "change" in bad:
        body = dict(SPLIT_BODY, amount=5)
    async with case.start(tokens=True) as c:
        r = await c.post(path, json=body, headers=CREATE)
        assert r.status == 502 and "cashuB" not in await r.text()


async def test_read_only_status(case):
    async with case.start(tokens=True) as c:
        for state in ("UNSPENT", "SPENT", "PENDING"):
            case.proof_state = state
            r = await c.post(CHECK, json={"Ys": [Y2, Y1]})
            assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
            assert await r.json() == {
                "states": [{"Y": y, "state": state} for y in (Y2, Y1)]
            }
        for ids in ([], [Y1, Y1], [Y1, "unknown"], [Y1, Y2, Y2], [Y1, Y2]):
            case.rows = [
                {"Y": y, "state": "UNKNOWN" if ids == [Y1, Y2] else "SPENT"}
                for y in ids
            ]
            assert (await c.post(CHECK, json={"Ys": [Y1, Y2]})).status == 502
    assert case.called == ["/v1/checkstate"] * 8


OTHER = f.Policy("https://other.example", "cmu-" + "a" * 16, "01" + "b" * 64)
SECOND = f.Policy(f.CREDIT.mint, "cmu-" + "c" * 16, "01" + "d" * 64)


def selector(credit):
    return {"unit": credit.unit, "keyset_id": credit.keyset}


def group(path, credit, receiver=None):
    item = {"mint": credit.mint, "socket": path, "credits": [selector(credit)]}
    if receiver:
        item.update(receiver=receiver, relay=f.RELAY)
    return item


@pytest_asyncio.fixture
async def multi(case):
    receiver = Keys().public_key_bech32()
    ref = "e" * 32
    terms = {"mint": OTHER.mint, **selector(OTHER)}
    path = case.path + ".other"
    case.extra = [group(case.path, SECOND, f.RECEIVER), group(path, OTHER, receiver)]
    case.other_calls = []
    case.other_state = "UNPAID"
    case.lose_claim = False
    expiry = int(time.time()) + 300
    case.other_token = token(100, "paid", credit=OTHER)

    async def other(request):
        case.other_calls.append(request.path)
        obj = {
            **terms,
            "status": case.other_state,
            "amount": 100,
            "expires": expiry,
            "quote": ref,
        }
        if request.path == f.QUOTE:
            assert await request.json() == {**BODY, **selector(OTHER)}
            obj["request"] = qr(receiver, credit=OTHER, ref=ref)
        elif request.path == f.QUOTE + "/" + ref:
            assert request.headers["Authorization"] == AUTH_HEADER["Authorization"]
        elif request.path == f.CLAIM:
            assert await request.json() == {"quote": ref}
            assert request.headers["Authorization"] == AUTH_HEADER["Authorization"]
            case.other_state = "CLAIMED"
            if case.lose_claim:
                return web.Response(status=503)
            obj.update(status="CLAIMED", token=case.other_token)
        elif request.path == "/v1/info":
            obj = {
                "clear_token_" + op: {
                    "mode": "on",
                    "fee": 0,
                    "path": "/v1/token/" + op,
                    "recovery_seconds": 86400,
                }
                for op in ("refresh", "split", "consolidate")
            }
            obj["mint_url"] = getattr(case, "mint_url", OTHER.mint)
        elif request.path == "/v1/checkstate":
            obj = {
                "states": [
                    {"Y": y, "state": "UNSPENT"} for y in (await request.json())["Ys"]
                ]
            }
        elif request.path == f.MERGE:
            assert (await request.json())["tokens"] == [
                case.other_token,
                token(75, "old", credit=OTHER),
            ]
            obj = {**terms, "amount": 175, "token": token(175, "new", credit=OTHER)}
        else:
            assert request.path in ("/v1/token/refresh", "/v1/token/split")
            data = await request.json()
            assert data["token"] == token(75, "old", credit=OTHER)
            obj = {**terms, "amount": 75}
            if "amount" in data:
                obj.update(
                    payment={"amount": 1, "token": token(1, "give", credit=OTHER)},
                    change={"amount": 74, "token": token(74, "back", credit=OTHER)},
                )
            else:
                obj.update(
                    token=getattr(case, "output", token(75, "new", credit=OTHER))
                )
        return web.json_response(obj)

    mint = web.Application()
    mint.router.add_route("*", "/{tail:.*}", other)
    runner = web.AppRunner(mint)
    await runner.setup()
    await web.UnixSite(runner, path).start()
    case.multi = lambda: case.start(
        tokens=True, extra=json.dumps(case.extra), policies=[SECOND, OTHER]
    )
    case.ref = ref
    try:
        yield case
    finally:
        await runner.cleanup()


async def test_discovery_and_token_routing(multi):
    async with multi.multi() as c:
        info = await (await c.get("/info")).json()
        funding = info["services"]["funding"]
        assert funding["credits"] == "#/funding_credits" and funding["offers"] == 3
        assert {"method": "GET", "path": f.DISCOVERY["status"]} in funding["endpoints"]
        assert {"method": "POST", "path": SPLIT} in funding["endpoints"]
        page = await (await c.get("/services")).text()
        assert OTHER.unit in page and "Check proofs" in page and multi.path not in page
        assert not multi.called and not multi.other_calls
        offers = info["funding_credits"]
        assert offers[0] == info["funding"]
        assert [o["unit"] for o in offers] == [f.CREDIT.unit, SECOND.unit, OTHER.unit]
        assert all(o["refresh"] == REFRESH and o["quote"] == QUOTE for o in offers)
        assert multi.path not in json.dumps(info)
        for path in (REFRESH, SPLIT):
            body = {"token": token(75, "old", credit=OTHER)}
            if path == SPLIT:
                body["amount"] = 1
            r = await c.post(path, json=body, headers=CREATE)
            assert r.status == 200 and (await r.json())["unit"] == OTHER.unit
        assert (await c.post(CHECK, json={**selector(OTHER), "Ys": [Y1]})).status == 200
        assert multi.other_calls == [
            "/v1/info",
            "/v1/token/refresh",
            "/v1/info",
            "/v1/token/split",
            "/v1/checkstate",
        ]
        assert not multi.called
        assert (await c.post(CHECK, json={"Ys": [Y1]})).status == 200
        assert multi.called == ["/v1/checkstate"]
        multi.output = OLD
        r = await c.post(
            REFRESH, json={"token": token(75, "old", credit=OTHER)}, headers=CREATE
        )
        assert r.status == 502 and OLD not in await r.text()


async def test_restart_claim_and_consolidation_on_second_mint(multi):
    claim = {"quote": multi.ref, "token": token(75, "old", credit=OTHER)}
    async with multi.multi() as c:
        r = await c.post(QUOTE, json={**BODY, **selector(OTHER)}, headers=CREATE)
        assert r.status == 200 and (await r.json())["quote"] == multi.ref
        assert (await c.post(QUOTE, json=BODY, headers=CREATE)).status == 409
        multi.other_state = "PAID"
        assert (
            await c.post(CLAIM, json={**claim, "token": OLD}, headers=HEADERS)
        ).status == 400
        multi.lose_claim = True
        assert (await c.post(CLAIM, json=claim, headers=HEADERS)).status == 503
    multi.extra.reverse()
    multi.lose_claim = False
    async with multi.multi() as c:
        r = await c.get(QUOTE + "/" + multi.ref, headers=AUTH_HEADER)
        assert (await r.json())["status"] == "PAID"
        for _ in range(2):
            r = await c.post(CLAIM, json=claim, headers=HEADERS)
            assert r.status == 200
            result = await r.json()
            assert result["amount"] == 175 and result["unit"] == OTHER.unit
    assert multi.other_calls.count(f.MERGE) == 1
    assert not multi.called


async def test_existing_legacy_quote_survives_registry(multi):
    async with multi.start() as c:
        await create(c)
    # Reproduce the original encrypted record without per-mint receiver pins.
    cipher = receiver_cipher("test-only")
    with closing(sqlite3.connect(str(multi.data) + ".funding")) as db, db:
        (sealed,) = db.execute("SELECT sealed FROM funding").fetchone()
        original = json.loads(cipher.decrypt(sealed))
        del original["receiver"], original["relay"]
        db.execute(
            "UPDATE funding SET sealed=?",
            (cipher.encrypt(json.dumps(original).encode()),),
        )
    multi.status = "PAID"
    async with multi.multi() as c:
        reply = await c.post(CLAIM, json=COMBINED, headers=HEADERS)
        assert (await reply.json())["token"] == BOTH
    assert not multi.other_calls


async def test_token_only_mint_and_unknown_credit(multi):
    setting = json.dumps([group(multi.path + ".other", OTHER)])
    async with multi.start(
        enabled=False, tokens=True, extra=setting, policies=[OTHER]
    ) as c:
        info = await (await c.get("/info")).json()
        assert "funding" not in info and "quote" not in info["funding_credits"][0]
        assert (await c.post(QUOTE, json=BODY, headers=CREATE)).status == 404
        assert (await c.post(CHECK, json={"Ys": [Y1]})).status == 400
        for bad in [
            OLD,
            token(75, "mixed", unit=OTHER.unit),
            token(75, "mixed", unit=SECOND.unit, credit=OTHER),
        ]:
            assert (
                await c.post(REFRESH, json={"token": bad}, headers=CREATE)
            ).status == 400
        assert not multi.called and not multi.other_calls
        assert (
            await c.post(
                REFRESH, json={"token": token(75, "old", credit=OTHER)}, headers=CREATE
            )
        ).status == 200


async def test_invalid_registry_fails_closed(multi):
    a, b = multi.extra
    for config in [
        [a, a],
        [{**b, "socket": multi.path}],
        [{**a, "receiver": b["receiver"]}],
        [{**b, "socket": "https://attacker.invalid"}],
        [{**b, "relay": "ws://bad"}],
        [{**b, "credits": [selector(SECOND)]}],
        [group(multi.path, f.CREDIT, f.RECEIVER)],
    ]:
        with pytest.raises(ValueError):
            multi.start(extra=json.dumps(config), tokens=True, policies=[OTHER, SECOND])


async def test_same_mint_different_credit(multi):
    multi.exchange_credit = SECOND
    async with multi.multi() as c:
        r = await c.post(
            REFRESH,
            json={"token": token(75, "original", credit=SECOND)},
            headers=CREATE,
        )
        assert r.status == 200 and (await r.json())["unit"] == SECOND.unit
    assert multi.called == ["/v1/info", "/v1/token/refresh"]
    assert not multi.other_calls


async def test_miswired_socket_stops_before_tender(multi):
    multi.mint_url = f.CREDIT.mint
    async with multi.multi() as c:
        r = await c.post(
            REFRESH, json={"token": token(75, "old", credit=OTHER)}, headers=CREATE
        )
        assert r.status == 502
    assert multi.other_calls == ["/v1/info"] and not multi.called


async def test_receiver_drift_blocks_pending_claim(multi):
    async with multi.multi() as c:
        assert (
            await c.post(QUOTE, json={**BODY, **selector(OTHER)}, headers=CREATE)
        ).status == 200
    multi.extra[1]["receiver"] = Keys().public_key_bech32()
    async with multi.multi() as c:
        assert (await c.get(QUOTE + "/" + multi.ref, headers=AUTH_HEADER)).status == 502
    assert multi.other_calls == [f.QUOTE]


@pytest.mark.parametrize("limit", [10000, 80000, 100000])
async def test_inference_refresh_limit_independent_of_quote_limit(case, limit):
    case.refresh_amount = limit
    async with case.start(tokens=True, refresh_max=str(limit)) as c:
        cap = (await (await c.get("/info")).json())["funding"]
        assert cap["max_amount"] == 1000 and cap["max_refresh_amount"] == limit
        assert cap["max_quote_amount"] == 100000
        for path, data in [
            (REFRESH, {"token": token(limit + 1, "large")}),
            (SPLIT, {"token": token(limit, "input"), "amount": 1}),
            (QUOTE, dict(BODY, amount=100001)),
        ]:
            assert (await c.post(path, json=data, headers=CREATE)).status == 400
        assert not case.called
        for _ in range(2):
            r = await c.post(
                REFRESH, json={"token": token(limit, "input")}, headers=CREATE
            )
            assert r.status == 200 and (await r.json())["amount"] == limit
    assert case.keys == [CREATE[KEY]] * 2


async def test_reject_excessive_inference_refresh_limit(case):
    with pytest.raises(ValueError):
        case.start(tokens=True, refresh_max="100001")


@pytest.mark.parametrize("amount", [1000, 1001, 100000])
async def test_inference_qr_quote_and_uncombined_recovery(case, amount):
    case.amount = amount
    case.request = qr(amount=amount)
    case.incoming = token(amount, "large-topup")
    body = dict(BODY, amount=amount)
    async with case.start() as c:
        info = await (await c.get("/info")).json()
        assert info["funding"] == info["funding_credits"][0]
        assert info["funding"]["max_quote_amount"] == 100000
        assert info["funding"]["max_amount"] == 1000
        assert "max_refresh_amount" not in info["funding"]
        assert "100,000" in await (await c.get("/services")).text()
        for _ in range(2):
            r = await c.post(QUOTE, json=body, headers=CREATE)
            assert r.status == 200 and (await r.json())["request"] == case.request
        changed = dict(body, amount=amount - 1)
        assert (await c.post(QUOTE, json=changed, headers=CREATE)).status == 409
        case.status = "PAID"
        status = await (await c.get(STATUS, headers=AUTH_HEADER)).json()
        assert status["amount"] == amount and status["status"] == "PAID"
        # Refuse an oversized merge before binding the claim or consuming the quote.
        assert (await c.post(CLAIM, json=COMBINED, headers=HEADERS)).status == 400
        assert case.claims == 0
        case.fail = f.CLAIM
        r = await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
        assert r.status == 503 and case.incoming not in await r.text()
    case.fail = ""
    async with case.start() as c:
        for _ in range(2):
            r = await c.post(CLAIM, json={"quote": REF}, headers=HEADERS)
            result = await r.json()
            assert r.status == 200 and result["token"] == case.incoming
            assert result["amount"] == result["funded_amount"] == amount
        assert case.claims == 2
        assert f.MERGE not in case.called
        case.infer.assert_not_awaited()


async def test_other_credits_keep_original_qr_limit(multi):
    async with multi.multi() as c:
        info = await (await c.get("/info")).json()
        for offer in info["funding_credits"][1:]:
            assert "max_quote_amount" not in offer and offer["max_amount"] == 1000
        for credit in (SECOND, OTHER):
            body = dict(BODY, **selector(credit), amount=1001)
            assert (await c.post(QUOTE, json=body, headers=CREATE)).status == 400
        assert not multi.called and not multi.other_calls


async def test_large_quote_rejects_mismatched_qr_amount(case):
    case.amount = 100000
    async with case.start() as c:
        r = await c.post(QUOTE, json=dict(BODY, amount=case.amount), headers=CREATE)
        assert r.status == 502
        assert (await c.get(STATUS, headers=AUTH_HEADER)).status == 404


@pytest.mark.parametrize("path", [REFRESH, SPLIT, CLAIM])
async def test_sharing_and_standard_recovery(case, path):
    from acorn.token_codec import cashub_to_bech32m

    async with case.start(tokens=True) as c:
        if path == CLAIM:
            await create(c)
            case.status = "PAID"
        data = (
            COMBINED
            if path == CLAIM
            else SPLIT_BODY
            if path == SPLIT
            else {"token": OLD}
        )
        headers = HEADERS if path == CLAIM else CREATE
        shared = dict(data, token=cashub_to_bech32m(data["token"]))
        invalid = dict(shared, token=shared["token"][:-1])
        assert (await c.post(path, json=invalid, headers=headers)).status == 400
        assert not case.claims and not hasattr(case, "inputs")
        r = await c.post(
            path, json=shared, headers={**headers, "X-Clear-Token-Format": "bech32m"}
        )
        assert r.status == 200
        result = await r.json()
        standard = await (await c.post(path, json=data, headers=headers)).json()
        if path == SPLIT:
            for leg in ("payment", "change"):
                assert result[leg]["token"] == cashub_to_bech32m(standard[leg]["token"])
        else:
            assert result["token"] == cashub_to_bech32m(standard["token"])
        if path == CLAIM:
            assert case.claims == 1
        else:
            assert case.inputs == [data, data]
