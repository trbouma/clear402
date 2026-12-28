"""Opt-in overpayment. All tokens, wallets, and journal keys here are disposable."""

import hashlib
import sqlite3
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from acorn.clear_split import ClearSplitResult, SplitPendingError
from aiohttp.test_utils import TestClient, TestServer
from test_completions import CHAT, INFERENCE, MODEL, OTHER, ROUTE
from test_service import headers, wallet

from clear402 import change, create_app
from clear402.settlement import receiver_cipher

LIMITS = "inference-mistral=10"
CHANGE = "X-Clear402-Change"
KEY = "Idempotency-Key"
SECRET = "disposable"
TENDER = headers("original-proof", 10)["X-Cashu"]
RETURNED = headers("change-proof", 9)["X-Cashu"]


@pytest.fixture
def case(tmp_path, monkeypatch):
    w = wallet()
    w.pubkey_hex = "a" * 64
    check = AsyncMock(return_value=True)
    monkeypatch.setattr("clear402.unspent", check)
    eligible = AsyncMock(return_value=True)
    monkeypatch.setattr(change, "eligible", eligible)
    db = tmp_path / "receipts"
    infer = AsyncMock(return_value="Answer")
    result = ClearSplitResult(
        INFERENCE.mint,
        INFERENCE.unit,
        INFERENCE.keyset,
        10,
        1,
        9,
        "proof",
        "history",
        RETURNED,
    )
    split = w.accept_clear_payment_with_change
    split.return_value = result

    def start(limits=LIMITS, early=True, default=OTHER, *, coding_source=""):
        return TestClient(
            TestServer(
                create_app(
                    default,
                    w,
                    db,
                    routes={default: MODEL, INFERENCE: MODEL},
                    infer=infer,
                    early=early,
                    cipher=receiver_cipher(SECRET),
                    change_secret=SECRET,
                    change_limits=limits,
                    coding_source=coding_source,
                )
            )
        )

    return SimpleNamespace(
        start=start,
        w=w,
        split=split,
        infer=infer,
        check=check,
        eligible=eligible,
        db=db,
        result=result,
    )


async def offer(c):
    terms = await (await c.get("/api/terms?route=inference-mistral")).json()
    assert terms["change"]["max_tender"] == 10 and terms["price"] == 1
    models = await (await c.get("/v1/models")).json()
    first, second = models["data"][0]["clear402"]
    assert "change" not in first and second["change"] == terms["change"]
    return {
        CHANGE: terms["change"]["quote"],
        KEY: "b" * 64,
        "Authorization": "Bearer " + TENDER,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("early", [True, False])
async def test_opt_in_and_private_replay(case, early):
    async with case.start(early=early) as c:
        h = await offer(c)
        quote = await c.post(ROUTE, json=CHAT, headers={CHANGE: h[CHANGE]})
        assert quote.status == 402 and quote.headers["X-Cashu"] == INFERENCE.challenge()
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        data = await r.json()
        assert data["choices"][0]["message"]["content"] == "Answer"
        assert data["settlement"] == "settled" and "ticket" not in data
        assert data["payment"] == {
            "received": 10,
            "charged": 1,
            "change": 9,
            "change_token": RETURNED,
            "unit": INFERENCE.unit,
            "keyset": INFERENCE.keyset,
            "mint": INFERENCE.mint,
        }
        assert (
            await c.post(ROUTE, json=CHAT, headers={**h, KEY: "c" * 64})
        ).status == 409
        assert (
            await c.post(
                ROUTE,
                json=CHAT,
                headers={
                    **h,
                    "Authorization": "Bearer " + headers("other", 10)["X-Cashu"],
                },
            )
        ).status == 409
        changed = dict(CHAT, messages=[{"role": "user", "content": "different"}])
        assert (await c.post(ROUTE, json=changed, headers=h)).status == 409
        assert (
            await c.post(
                ROUTE,
                json=changed,
                headers={
                    **h,
                    "Authorization": "Bearer " + headers("new", 10)["X-Cashu"],
                },
            )
        ).status == 409
        assert (
            await c.post(
                ROUTE,
                json=CHAT,
                headers={
                    **h,
                    KEY: "d" * 64,
                    "Authorization": "Bearer "
                    + headers("original-proof", 10, d="alternate")["X-Cashu"],
                },
            )
        ).status == 409
    case.infer.assert_awaited_once_with(MODEL, "Hello")
    case.split.assert_awaited_once()
    case.w.stage_pasted_clear_token.assert_not_called()
    with closing(sqlite3.connect(case.db)) as db:
        assert db.execute("SELECT count(*) FROM settlement_jobs").fetchone() == (0,)
        assert db.execute("SELECT event,result FROM purchases").fetchone() == (
            "proof",
            "Answer",
        )
    for path in case.db.parent.iterdir():
        for private in [TENDER, RETURNED, h[KEY], "change-proof", "original-proof"]:
            assert private.encode() not in path.read_bytes()


@pytest.mark.asyncio
async def test_restart_after_uncertain_swap(case):
    case.split.side_effect = [SplitPendingError(TENDER), case.result]
    async with case.start() as c:
        h = await offer(c)
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 503 and TENDER not in await r.text()
        assert "payment" not in await r.json()
    case.check.return_value = False
    async with case.start() as c:
        replay = {KEY: h[KEY], CHANGE: h[CHANGE], "X-Cashu": TENDER}
        r = await c.post(ROUTE, json=CHAT, headers=replay)
        assert (
            r.status == 200 and (await r.json())["payment"]["change_token"] == RETURNED
        )
        # Mock wallet has no real journal record. Never resubmit a completed payment.
        assert (await c.post(ROUTE, json=CHAT, headers=replay)).status == 503
    case.infer.assert_awaited_once()
    case.check.assert_awaited_once()
    first, last = case.split.await_args_list
    assert first.args[1:] == last.args[1:] and first.kwargs == last.kwargs


@pytest.mark.asyncio
async def test_no_accidental_change(case):
    async with case.start("") as c:
        terms = await (await c.get("/api/terms?route=inference-mistral")).json()
        assert "change" not in terms
        assert (
            await c.post(ROUTE, json=CHAT, headers={CHANGE: "stale", "X-Cashu": TENDER})
        ).status == 409
    assert not case.db.with_suffix(".splits").exists()
    async with case.start() as c:
        h = await offer(c)
        for bad in (
            {k: v for k, v in h.items() if k != KEY},
            {**h, KEY: "short"},
            {**h, KEY: "x" * 64},
            {**h, CHANGE: "stale"},
            {KEY: h[KEY], "X-Cashu": TENDER},
            list(h.items()) + [(CHANGE, h[CHANGE])],
            list(h.items()) + [(KEY, h[KEY])],
            {**h, "X-Cashu": TENDER},
            *[
                {**h, "Authorization": "Bearer " + value["X-Cashu"]}
                for value in [
                    headers(amount=11),
                    headers(amount=1),
                    headers(amount=10, keyset="01" + "cc" * 32),
                    headers(amount=10, m="https://wrong.invalid"),
                    headers(amount=10, u="sat"),
                ]
            ],
        ):
            assert (await c.post(ROUTE, json=CHAT, headers=bad)).status in (400, 409)
        assert (
            await c.post(
                "/api/chat?route=inference-mistral",
                json={"message": "test"},
                headers={CHANGE: h[CHANGE], KEY: h[KEY], "X-Cashu": TENDER},
            )
        ).status == 400
        case.check.assert_not_called()
        case.infer.assert_not_called()
        case.split.assert_not_called()
        r = await c.post(ROUTE, json=CHAT, headers=headers())
        assert r.status == 200 and "payment" not in await r.json()


@pytest.mark.asyncio
async def test_failure_and_fee_guard(case):
    async with case.start() as c:
        h = await offer(c)
        case.eligible.return_value = False
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 503
        case.infer.assert_not_called()
        case.eligible.return_value = True
        case.infer.side_effect = TimeoutError()
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 502
        case.split.assert_not_called()
        case.infer.side_effect = None
        case.split.return_value = replace(case.result, change_token=TENDER)
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 503 and TENDER not in await r.text()


@pytest.mark.parametrize(
    "bad",
    [
        "unknown=10",
        "inference-mistral=1",
        "inference-mistral=-1",
        LIMITS + "," + LIMITS,
    ],
)
def test_config_fail_closed(bad):
    with pytest.raises(ValueError):
        change.limits_for({INFERENCE: MODEL}, bad)


def test_journal_must_survive_restart(tmp_path):
    db = tmp_path / "db"
    change.open_journal(db, SECRET)
    (tmp_path / "db.splits").rename(tmp_path / "moved")
    with pytest.raises(sqlite3.OperationalError):
        change.open_journal(db, SECRET)


@pytest.mark.asyncio
async def test_retry_after_response_loss_and_admin_net_total(case, monkeypatch):
    import asyncio

    monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
    case.w.get_clear_receipts.return_value = []
    case.w.get_clear_balances.return_value = []
    async with case.start() as c:
        h = await offer(c)
        replies = await asyncio.gather(
            *(c.post(ROUTE, json=CHAT, headers=h) for _ in range(2))
        )
        for r in replies:
            assert (
                r.status == 200
                and (await r.json())["payment"]["change_token"] == RETURNED
            )
    async with case.start() as c:
        replay = await c.post(ROUTE, json=CHAT, headers=h)
        assert (await replay.json())["payment"]["change_token"] == RETURNED
    async with case.start("") as c:
        page = await (await c.get("/admin")).text()
        assert 'data-label="Collected">1<' in page
        assert 'data-label="Collected">10<' not in page
        assert RETURNED not in page and TENDER not in page
    case.infer.assert_awaited_once()
    case.check.assert_awaited_once()


@pytest.mark.asyncio
async def test_reserved_proof_blocks_exact_and_prepaid_reuse(case):
    case.split.side_effect = SplitPendingError()
    async with case.start() as c:
        h = await offer(c)
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 503
        exact = headers("original-proof", 1)
        assert (await c.post(ROUTE, json=CHAT, headers=exact)).status == 409
        pack = {"requests": 10, "price": 10, "keyset": INFERENCE.keyset, "model": MODEL}
        pack_headers = {KEY: "a" * 32, "X-Clear402-Pass": "e" * 32, "X-Cashu": TENDER}
        r = await c.post(
            "/api/prepay?route=inference-mistral", json=pack, headers=pack_headers
        )
        assert r.status == 409
    case.infer.assert_awaited_once()
    case.w.stage_pasted_clear_token.assert_not_called()


@pytest.mark.asyncio
async def test_mint_capability_check():
    from aiohttp import web

    info = {"nuts": {"9": {"supported": True}}}
    key = {
        "id": INFERENCE.keyset,
        "unit": INFERENCE.unit,
        "active": True,
        "input_fee_ppk": 0,
    }
    rows = [key]

    async def meta(request):
        return web.json_response(
            info if request.path.endswith("info") else {"keysets": rows}
        )

    app = web.Application()
    app.router.add_get("/v1/info", meta)
    app.router.add_get("/v1/keysets", meta)
    async with TestServer(app) as server:
        policy = replace(INFERENCE, mint=str(server.make_url("/")).rstrip("/"))
        assert await change.eligible(policy)
        key["input_fee_ppk"] = 1
        assert not await change.eligible(policy)
        key["input_fee_ppk"] = 0
        rows.append(key.copy())
        assert not await change.eligible(policy)
        rows.pop()
        info["nuts"]["9"]["supported"] = False
        assert not await change.eligible(policy)


@pytest.mark.asyncio
async def test_explicit_price_and_cap_are_bound_to_quote(case):
    async with case.start() as c:
        old = await offer(c)
    async with case.start("inference-mistral=11") as c:
        assert (await c.post(ROUTE, json=CHAT, headers=old)).status == 409
    case.infer.assert_not_called()
    case.check.assert_not_called()
    case.split.assert_not_called()


@pytest.mark.asyncio
async def test_multi_token_restart_and_overlap(case, monkeypatch):
    first = headers("first-credit", 4, d="private memo")["X-Cashu"]
    second = headers("second-credit", 6)["X-Cashu"]
    case.split.side_effect = [SplitPendingError(first), case.result, case.result]
    async with case.start() as c:
        h = await offer(c)
        del h["Authorization"]
        h["X-Cashu"] = first + ", " + second
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 503 and first not in await r.text()
        combined = case.split.await_args.args[2]
        assert [p.secret for p in INFERENCE.token_proofs(combined)] == [
            "first-credit",
            "second-credit",
        ]
        assert [p.amount for p in case.check.await_args.args[1]] == [4, 6]
        # A second purchase cannot spend a pending batch member, even alone.
        reuse = {**h, KEY: "c" * 64, "X-Cashu": first}
        assert (await c.post(ROUTE, json=CHAT, headers=reuse)).status == 409
        different = headers("first-credit", 4, d="other")["X-Cashu"]
        for replacement in [combined, second + "," + first, different + "," + second]:
            assert (
                await c.post(ROUTE, json=CHAT, headers={**h, "X-Cashu": replacement})
            ).status == 409
    case.check.return_value = False
    async with case.start() as c:
        h["X-Cashu"] = first + "," + second
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200
        response = await r.json()
        assert response["settlement"] == "settled"
        assert response["payment"]["received"] == 10
        assert response["payment"]["change"] == 9
        assert response["payment"]["change_token"] == RETURNED
        assert first not in str(response) and second not in str(response)
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        replay = await c.post(ROUTE, json=CHAT, headers=h)
        assert (await replay.json())["payment"] == response["payment"]
        assert (await replay.json())["id"] == response["id"]
    case.infer.assert_awaited_once_with(MODEL, "Hello")
    case.check.assert_awaited_once()
    assert len(case.split.await_args_list) == 3
    assert all(
        call.args[1:] == case.split.await_args.args[1:]
        for call in case.split.await_args_list
    )
    for path in case.db.parent.iterdir():
        if path.is_file():
            for private in (
                first,
                second,
                combined,
                RETURNED,
                "first-credit",
                "second-credit",
                "private memo",
            ):
                assert private.encode() not in path.read_bytes()


@pytest.mark.asyncio
async def test_invalid_token_lists_are_atomic(case):
    async with case.start() as c:
        h = await offer(c)
        del h["Authorization"]
        terms = await (await c.get("/api/terms?route=inference-mistral")).json()
        assert terms["change"]["max_tokens"] == 9
        assert terms["change"]["max_payment_bytes"] == 8192
        a = headers("a", 4)["X-Cashu"]
        b = headers("b", 6)["X-Cashu"]
        invalid = [
            a + ",",
            "," + b,
            a + ", ," + b,
            a + ",cashuBbroken",
            a + "," + headers("a", 4, u="cmu-9999999999999999")["X-Cashu"],
            a + "," + headers("b", 6, u="cmu-9999999999999999")["X-Cashu"],
            a + "," + headers("a", 4, m="https://wrong.invalid")["X-Cashu"],
            a + "," + headers("a", 4, keyset="01" + "cc" * 32)["X-Cashu"],
            headers("only")["X-Cashu"] + "," + headers("only")["X-Cashu"],
            a + "," + headers("a", 6, d="different")["X-Cashu"],
            a + "," + headers("b", 7)["X-Cashu"],
            a + "," + headers("b", 6, m="https://wrong.invalid")["X-Cashu"],
            a + "," + headers("b", 6, u="sat")["X-Cashu"],
            a + "," + headers("b", 6, keyset="01" + "bb" * 32)["X-Cashu"],
            ",".join(headers(str(i))["X-Cashu"] for i in range(10)),
        ]
        for field in invalid:
            r = await c.post(ROUTE, json=CHAT, headers={**h, "X-Cashu": field})
            assert r.status == 400 and a not in await r.text()
        field = a + "," + b
        for bad in [
            {KEY: h[KEY], "X-Cashu": field},
            {**h, "Authorization": "Bearer " + field},
            {**h, "X-Cashu": field, "Authorization": "Bearer " + a},
            [*h.items(), ("X-Cashu", a), ("X-Cashu", b)],
        ]:
            assert (await c.post(ROUTE, json=CHAT, headers=bad)).status == 400
        with pytest.raises(ValueError):
            change.combine(INFERENCE, field + " " * 8192)
        case.check.assert_not_called()
        case.infer.assert_not_called()
        case.split.assert_not_called()


def test_combining_preserves_proofs_and_private_metadata_stays_local():
    from acorn.token_codec import decode_cashu_token

    group = {
        "i": bytes.fromhex(INFERENCE.keyset),
        "p": [
            {
                "s": "one",
                "a": 2,
                "c": b"\x02" + b"y" * 32,
                "d": {"e": b"e" * 32, "s": b"s" * 32, "r": b"r" * 32},
            },
            {"s": "two", "a": 4, "c": b"\x03" + b"z" * 32},
        ],
    }
    first = headers(t=[group], d="private")["X-Cashu"]
    rest = [headers(f"additional-{i}")["X-Cashu"] for i in range(8)]
    combined, _ = change.combine(INFERENCE, ",".join([first, *rest]))
    decoded = decode_cashu_token(combined)
    assert not decoded.memo
    assert INFERENCE.token_proofs(combined) == [
        p for t in [first, *rest] for p in INFERENCE.token_proofs(t)
    ]
    with pytest.raises(ValueError):
        change.combine(INFERENCE, first + "," + headers("two")["X-Cashu"])


@pytest.mark.asyncio
async def test_smartthing_refill_uses_one_purchase(case):
    parts = [headers("active", 46)["X-Cashu"], headers("reserve", 32)["X-Cashu"]]
    replacement = headers("replacement", 77)["X-Cashu"]
    case.split.return_value = ClearSplitResult(
        INFERENCE.mint,
        INFERENCE.unit,
        INFERENCE.keyset,
        78,
        1,
        77,
        "proof",
        "history",
        replacement,
    )
    async with case.start("inference-mistral=100") as c:
        terms = await (await c.get("/api/terms?route=inference-mistral")).json()
        h = {
            KEY: "b" * 64,
            CHANGE: terms["change"]["quote"],
            "X-Cashu": ",".join(parts),
        }
        case.check.return_value = False
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 409
        case.infer.assert_not_called()
        case.check.return_value = True
        case.infer.side_effect = [RuntimeError("unavailable"), "Answer"]
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 502
        case.split.assert_not_called()
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200
        payment = (await r.json())["payment"]
        assert (payment["received"], payment["charged"], payment["change"]) == (
            78,
            1,
            77,
        )
        assert payment["change_token"] == replacement
        case.split.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_tokens_count_once_even_with_new_memo(case):
    a = headers("a", 4)["X-Cashu"]
    b = headers("b", 6)["X-Cashu"]
    copy = headers("a", 4, d="another memo")["X-Cashu"]
    async with case.start() as c:
        h = await offer(c)
        del h["Authorization"]
        h["X-Cashu"] = f"{a},{b},{copy},{b}"
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200
        payment = (await r.json())["payment"]
        assert (payment["received"], payment["change"], payment["change_token"]) == (
            10,
            9,
            RETURNED,
        )
        assert [p.secret for p in case.check.await_args.args[1]] == ["a", "b"]
        case.split.assert_awaited_once()


def test_whole_token_proof_order_and_partial_overlap():
    def token(*pairs):
        group = {
            "i": bytes.fromhex(INFERENCE.keyset),
            "p": [
                {"s": secret, "a": 1, "c": b"\x02" + byte * 32}
                for secret, byte in pairs
            ],
        }
        return headers(t=[group])["X-Cashu"]

    a, b, c = ("a", b"a"), ("b", b"b"), ("c", b"c")
    original = token(a, b)
    combined, _ = change.combine(INFERENCE, original + "," + token(b, a))
    assert [p.secret for p in INFERENCE.token_proofs(combined)] == ["a", "b"]
    for bad in [token(b, c), token(a), token(a, ("b", b"x"))]:
        with pytest.raises(ValueError):
            change.combine(INFERENCE, original + "," + bad)


@pytest.mark.asyncio
async def test_smartthing_thousand_credit_limit_and_restart(case, monkeypatch):
    from pathlib import Path

    preset = Path(__file__).resolve().parents[1] / "deploy" / "smartthing.env"
    (config,) = [
        s
        for s in preset.read_text().splitlines()
        if s.startswith("CLEAR402_CHANGE_LIMITS=")
    ]
    limits = config.split("=", 1)[1]

    def token(name, value):
        proofs = [
            {"a": 1 << i, "s": f"{name}-{i}", "c": b"\x02" + b"x" * 32}
            for i in range(value.bit_length())
            if value & (1 << i)
        ]
        return headers(t=[{"i": bytes.fromhex(INFERENCE.keyset), "p": proofs}])[
            "X-Cashu"
        ]

    reserves = [token(f"reserve-{n}", 100) for n in range(8)]
    field = ",".join([token("active", 200), *reserves])
    replacement = token("replacement", 999)
    result = replace(case.result, received=1000, change=999, change_token=replacement)
    case.split.side_effect = [SplitPendingError("interrupted"), result, result]
    async with case.start(limits) as c:
        terms = await (await c.get("/api/terms?route=inference-mistral")).json()
        assert terms["price"] == 1 and terms["change"]["max_tender"] == 1000
        assert terms["change"]["max_tokens"] == 9
        assert len(field) < terms["change"]["max_payment_bytes"] == 8192
        h = {KEY: "a" * 64, CHANGE: terms["change"]["quote"], "X-Cashu": field}
        oversized = {**h, "X-Cashu": ",".join([token("active", 201), *reserves])}
        assert (await c.post(ROUTE, json=CHAT, headers=oversized)).status == 400
        case.check.assert_not_called()
        case.infer.assert_not_called()
        case.split.assert_not_called()
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 503
    async with case.start(limits) as c:
        response = await c.post(ROUTE, json=CHAT, headers=h)
        assert response.status == 200
        payment = (await response.json())["payment"]
        assert (payment["received"], payment["charged"], payment["change"]) == (
            1000,
            1,
            999,
        )
        assert payment["change_token"] == replacement
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        replay = await c.post(ROUTE, json=CHAT, headers=h)
        assert (await replay.json())["payment"] == payment
    case.infer.assert_awaited_once()
    case.check.assert_awaited_once()
    assert case.split.await_count == 3
    assert all(call.kwargs["max_tender"] == 1000 for call in case.split.await_args_list)
    assert all(
        call.args[1:] == case.split.await_args.args[1:]
        for call in case.split.await_args_list
    )


def test_default_limit_requires_one_unnamed_offer():
    selector = f"default:{OTHER.unit}=1000"
    named = replace(OTHER, route_id="alternate")
    other_mint = replace(OTHER, mint="https://other.example")
    assert change.limits_for({OTHER: MODEL, named: "other"}, selector) == {OTHER: 1000}
    for routes, setting in (
        ([named], selector),
        ([OTHER, other_mint], selector),
        ([OTHER], selector + "," + selector),
        ([OTHER], f"default:{OTHER.unit}=1"),
    ):
        with pytest.raises(ValueError):
            change.limits_for(routes, setting)


@pytest.mark.asyncio
@pytest.mark.parametrize("price", [1, 2])
async def test_unnamed_change_preserves_exact_replay_and_named_quote(
    case, price, monkeypatch
):
    default = replace(OTHER, price=price)
    selector = f"?unit={default.unit}&mint={default.mint}"
    path = "/v1/chat/completions" + selector
    exact = headers("exact", price, u=default.unit)
    case.w.accept_pending_clear_receipt.return_value.update(
        unit=default.unit, amount=price
    )
    async with case.start(early=False, default=default) as c:
        named = await offer(c)
        original = await c.post(path, json=CHAT, headers=exact)
        assert original.status == 200
        answer = await original.json()
    limits = LIMITS + f",default:{default.unit}=1000"
    async with case.start(limits, early=False, default=default) as c:
        terms = await (await c.get("/api/terms" + selector)).json()
        assert "route_id" not in terms and terms["change"]["max_tender"] == 1000
        models = await (await c.get("/v1/models")).json()
        first, second = models["data"][0]["clear402"]
        assert first["change"] == terms["change"]
        assert second["change"]["quote"] == named[CHANGE]
        replay = await c.post(path, json=CHAT, headers=exact)
        assert replay.status == 200 and await replay.json() == answer
        case.w.accept_pending_clear_receipt.assert_awaited_once()
        payment = headers("larger", 32, u=default.unit)
        payment[KEY] = "d" * 64
        payment[CHANGE] = terms["change"]["quote"]
        returned = headers("returned", 32 - price, u=default.unit)["X-Cashu"]
        case.split.return_value = ClearSplitResult(
            default.mint,
            default.unit,
            default.keyset,
            32,
            price,
            32 - price,
            "proof",
            "history",
            returned,
        )
        # Model the durable Acorn result that the synthetic wallet does not write.
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        for _ in range(2):
            response = await c.post(path, json=CHAT, headers=payment)
            assert response.status == 200
            result = (await response.json())["payment"]
            assert result["change_token"] == returned and result["change"] == 32 - price
        first, retry = case.split.await_args_list
        assert first.args[1:] == retry.args[1:]
        assert first.kwargs == retry.kwargs
        assert case.infer.await_count == 2  # One exact payment and one split.


CANCEL = "/v1/payments/cancel?route=inference-mistral"


def cancellation(h):
    return {KEY: h[KEY], CHANGE: h[CHANGE], "X-Cashu": TENDER}


@pytest.mark.asyncio
async def test_unavailable_then_cancel_restart_and_reuse(case):
    from clear402.hosted import ProviderUnavailable

    async with case.start() as c:
        h = await offer(c)
        case.infer.side_effect = ProviderUnavailable("private upstream data")
        failed = await c.post(ROUTE, json=CHAT, headers=h)
        assert failed.status == 502
        assert (await failed.json())["error"]["code"] == "provider_unavailable"
        assert "private" not in await failed.text()
        response = await c.post(CANCEL, headers=cancellation(h))
        assert response.status == 200
        receipt = await response.json()
        assert receipt == {"status": "cancelled", "charged": 0, "binding": change.digest(
            "cancel-v1", hashlib.sha256(h[KEY].encode()).hexdigest(),
            hashlib.sha256(TENDER.encode()).hexdigest(), h[CHANGE])}
        case.split.assert_not_called()
    async with case.start() as c:
        assert await (await c.post(CANCEL, headers=cancellation(h))).json() == receipt
        replay = await c.post(ROUTE, json=CHAT, headers=h)
        assert replay.status == 409
        assert replay.headers["X-Clear402-Failure"] == "purchase_cancelled"
        assert case.infer.await_count == 1
        case.infer.side_effect = None
        fresh = {**h, KEY: "e" * 64}
        assert (await c.post(ROUTE, json=CHAT, headers=fresh)).status == 200
        assert (await c.post(CANCEL, headers=cancellation(fresh))).status == 409
        assert (await c.post(CANCEL, headers=cancellation(h))).status == 409
        assert case.split.await_count == 1


@pytest.mark.asyncio
async def test_cancel_never_releases_uncertain_tender(case):
    async with case.start() as c:
        h = await offer(c)
        ch = cancellation(h)
        for bad in ({KEY:"short"}, {CHANGE:"d"*64}, {"X-Cashu": TENDER+","+TENDER},
                    {"X-Cashu": headers("exact",1)["X-Cashu"]}):
            assert (await c.post(CANCEL, headers={**ch, **bad})).status == 400
        case.check.return_value = False
        assert (await c.post(CANCEL, headers=ch)).status == 409
        case.check.side_effect = TimeoutError
        assert (await c.post(CANCEL, headers=ch)).status == 503
        case.check.side_effect = None
        case.check.return_value = True
        case.split.side_effect = SplitPendingError("pending")
        assert (await c.post(ROUTE, json=CHAT, headers=h)).status == 503
        assert (await c.post(CANCEL, headers=ch)).status == 409
        assert case.split.await_count == 1


def exact_headers():
    return {**headers("one-credit", 1), KEY: "c" * 64}


@pytest.mark.asyncio
async def test_exact_cancel_restart_and_fresh_purchase(case):
    from clear402.hosted import ProviderUnavailable

    h = exact_headers()
    original = {KEY: h[KEY], "Authorization": "Bearer " + h["X-Cashu"]}
    async with case.start() as c:
        case.infer.side_effect = ProviderUnavailable("busy")
        assert (await c.post(ROUTE, json=CHAT, headers=original)).status == 502
        response = await c.post(CANCEL, headers=h, json={})
        assert response.status == 200
        receipt = await response.json()
        assert receipt == {"status": "cancelled", "charged": 0, "binding": change.digest(
            "cancel-exact-v1", hashlib.sha256(h[KEY].encode()).hexdigest(),
            hashlib.sha256(h["X-Cashu"].encode()).hexdigest(),
            INFERENCE.route_id, INFERENCE.mint, INFERENCE.unit, INFERENCE.keyset, 1)}
        assert case.check.await_count == 2
        case.w.stage_pasted_clear_token.assert_not_called()
        case.infer.side_effect = None
    async with case.start(limits="") as c:
        replay = await c.post(ROUTE, json=CHAT, headers=original)
        assert replay.status == 409
        assert replay.headers["X-Clear402-Failure"] == "purchase_cancelled"
        assert case.infer.await_count == 1
    async with case.start(early=False) as c:
        assert await (await c.post(CANCEL, headers=h)).json() == receipt
        other = {**headers("second-credit"), KEY: h[KEY]}
        assert (await c.post(CANCEL, headers=other)).status == 409
        fresh = {**h, KEY: "d" * 64}
        assert (await c.post(ROUTE, headers=fresh, json=CHAT)).status == 200
        assert (await c.post(CANCEL, headers=fresh)).status == 409
        assert (await c.post(CANCEL, headers=h)).status == 409
        assert (await c.post(ROUTE, headers=fresh, json=CHAT)).status == 200
        assert case.infer.await_count == 2


@pytest.mark.asyncio
async def test_exact_cancel_refuses_uncertain_or_invalid_inputs(case):
    h = exact_headers()
    async with case.start() as c:
        for bad in ({KEY:"short"}, {"X-Cashu":TENDER}, {"X-Cashu":TENDER+","+TENDER},
                    {"Authorization":"Bearer bad"}, {CHANGE:""}):
            assert (await c.post(CANCEL, headers={**h, **bad})).status == 400
        case.check.assert_not_called()
        case.check.return_value = False
        assert (await c.post(CANCEL, headers=h)).status == 409
        case.check.side_effect = TimeoutError
        assert (await c.post(CANCEL, headers=h)).status == 503
        with closing(sqlite3.connect(case.db)) as db:
            assert db.execute("SELECT count(*) FROM cancelled_changes").fetchone() == (0,)
        case.infer.assert_not_called()


@pytest.mark.asyncio
async def test_exact_cancel_during_inference_blocks_commit_across_workers(case):
    import asyncio

    h = exact_headers()
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow(*args, **kwargs):
        entered.set()
        await asyncio.wait_for(release.wait(), 5)
        return "late answer"

    case.infer.side_effect = slow
    async with case.start(early=False) as buyer, case.start(early=False) as other:
        call = asyncio.create_task(buyer.post(ROUTE, headers=h, json=CHAT))
        await asyncio.wait_for(entered.wait(), 5)
        try:
            assert (await other.post(CANCEL, headers=h)).status == 200
        finally:
            release.set()
        response = await call
        assert response.status == 409
        assert response.headers["X-Clear402-Failure"] == "purchase_cancelled"
        with closing(sqlite3.connect(case.db)) as db:
            assert db.execute("SELECT count(*) FROM purchases").fetchone() == (0,)
        case.w.stage_pasted_clear_token.assert_not_called()


@pytest.mark.asyncio
async def test_sonar_report_change_and_recovery(case, monkeypatch):
    from clear402 import generate, hosted

    policy = replace(INFERENCE, route_id="inference-sonar-pro")
    payload = {
        "choices": [{"finish_reason": "stop", "message": {"content": "Brief [1]"}}]
    }
    completion = AsyncMock(return_value=payload)
    monkeypatch.setattr(hosted, "_completion", completion)
    monkeypatch.setenv("CLEAR402_OPENROUTER_API_KEY", "synthetic")
    app = create_app(
        OTHER,
        case.w,
        case.db,
        routes={OTHER: MODEL, policy: hosted.SONAR_PRO},
        infer=generate,
        cipher=receiver_cipher(SECRET),
        change_secret=SECRET,
        change_limits="inference-sonar-pro=100000",
    )
    async with TestClient(TestServer(app)) as c:
        terms = await (await c.get("/api/terms?route=inference-sonar-pro")).json()
        assert terms["price"] == 1 and terms["change"]["max_tender"] == 100000
        headers = {
            CHANGE: terms["change"]["quote"],
            KEY: "b" * 64,
            "Authorization": "Bearer " + TENDER,
        }
        path = "/v1/chat/completions?route=inference-sonar-pro"
        body = dict(CHAT, model=hosted.SONAR_PRO)
        assert (await c.post(path, json=body, headers=headers)).status == 502
        case.split.assert_not_awaited()
        payload["citations"] = ["https://example.org/prices"]
        first = await (await c.post(path, json=body, headers=headers)).json()
        assert first["payment"]["charged"] == 1 and first["payment"]["change"] == 9
        assert first["choices"][0]["message"]["content"].endswith(
            "[1] https://example.org/prices"
        )
        case.split.assert_awaited_once()
        # The disposable wallet has no durable split journal. Simulate its completed record.
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        assert await (await c.post(path, json=body, headers=headers)).json() == first
        assert case.split.await_args_list[0] == case.split.await_args_list[1]
        assert completion.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("bearer", [True, False])
async def test_shared_tender_and_change_replay(case, bearer, monkeypatch):
    from acorn.token_codec import cashub_to_bech32m

    async with case.start() as c:
        h = await offer(c)
        shared = cashub_to_bech32m(TENDER)
        tender = dict(h)
        if bearer:
            tender["Authorization"] = "Bearer " + shared.upper()
        else:
            del tender["Authorization"]
            tender["X-Cashu"] = shared
        fmt = "X-Clear-Token-Format"
        assert (
            await c.post(ROUTE, json=CHAT, headers={**tender, fmt: "bad"})
        ).status == 400
        bad = {KEY: h[KEY], CHANGE: h[CHANGE], "X-Cashu": shared[:-1]}
        r = await c.post(ROUTE, json=CHAT, headers=bad)
        assert r.status == 400 and shared[:-1] not in await r.text()
        case.infer.assert_not_awaited()
        case.split.assert_not_awaited()
        r = await c.post(ROUTE, json=CHAT, headers={**tender, fmt: "bech32m"})
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        data = await r.json()
        assert data["payment"]["change_token"] == cashub_to_bech32m(RETURNED)
        assert case.split.await_args.args[2] == TENDER
    async with case.start() as c:
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        replay = await (await c.post(ROUTE, json=CHAT, headers=h)).json()
        assert replay["id"] == data["id"]
        assert replay["payment"]["change_token"] == RETURNED
        case.infer.assert_awaited_once()


@pytest.mark.asyncio
async def test_mixed_format_batch_deduplicates(case):
    from acorn.token_codec import cashub_to_bech32m

    async with case.start() as c:
        h = await offer(c)
        del h["Authorization"]
        h["X-Cashu"] = TENDER + "," + cashub_to_bech32m(TENDER)
        r = await c.post(ROUTE, json=CHAT, headers=h)
        assert r.status == 200 and (await r.json())["payment"]["received"] == 10
        case.infer.assert_awaited_once()


@pytest.mark.asyncio
async def test_cancellation_across_encodings(case):
    from acorn.token_codec import cashub_to_bech32m

    async with case.start() as c:
        h = cancellation(await offer(c))
        shared = {**h, "X-Cashu": cashub_to_bech32m(TENDER)}
        r = await c.post(CANCEL, headers=shared)
        assert r.status == 200
        assert await r.json() == await (await c.post(CANCEL, headers=h)).json()
        case.infer.assert_not_awaited()
        case.split.assert_not_awaited()
