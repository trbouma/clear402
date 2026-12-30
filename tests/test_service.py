import base64
from unittest.mock import AsyncMock

import cbor2
import pytest
from aiohttp.test_utils import TestClient, TestServer

from clear402 import Policy, create_app
from clear402.routes import load_routes

policy = Policy("https://mint.example", "cmu-0011223344556677", "01" + "ab" * 32)


@pytest.fixture(autouse=True)
def mint_check(monkeypatch):
    check = AsyncMock(return_value=True)
    monkeypatch.setattr("clear402.unspent", check)
    return check


def headers(secret="test", amount=1, keyset=policy.keyset, **changes):
    body = {
        "m": policy.mint,
        "u": policy.unit,
        "t": [
            {
                "i": bytes.fromhex(keyset),
                "p": [{"a": amount, "s": secret, "c": b"\x02" + b"x" * 32}],
            }
        ],
        **changes,
    }
    return {
        "Idempotency-Key": "a" * 32,
        "X-Cashu": "cashuB" + base64.urlsafe_b64encode(cbor2.dumps(body)).decode(),
    }


def wallet():
    w = AsyncMock()
    w.stage_pasted_clear_token.return_value = {"event_id": "abc", "status": "pending"}
    w.accept_pending_clear_receipt.return_value = {
        "accepted": True,
        "event_id": "abc",
        "amount": 1,
        "unit": policy.unit,
        "mint": policy.mint,
        "status": "OK",
        "already_accepted": False,
    }
    return w


def client(w, tmp_path):
    return TestClient(
        TestServer(
            create_app(
                policy, w, tmp_path / "db", infer=AsyncMock(return_value="HTTP 402")
            )
        )
    )


@pytest.mark.asyncio
async def test_challenge_and_policy(tmp_path):
    w = wallet()
    async with client(w, tmp_path) as c:
        assert (await c.get("/api/free")).status == 200
        r = await c.get("/api/paid")
        assert r.status == 402
        assert cbor2.loads(base64.urlsafe_b64decode(r.headers["X-Cashu"][5:])) == {
            "a": 1,
            "m": [policy.mint],
            "u": policy.unit,
        }
        for h in [
            headers(u="sat"),
            headers(m="https://wrong.example"),
            headers(amount=2),
            headers(keyset="01" + "cd" * 32),
            {**headers(), "X-Cashu": "cashuBbroken"},
        ]:
            assert (await c.get("/api/paid", headers=h)).status == 400
        w.stage_pasted_clear_token.assert_not_called()


@pytest.mark.asyncio
async def test_retry_and_binding(tmp_path):
    w = wallet()
    async with client(w, tmp_path) as c:
        assert (await c.get("/api/paid", headers=headers())).status == 200
    async with client(w, tmp_path) as c:
        assert (await c.get("/api/paid", headers=headers())).status == 200
        for h in [headers("other"), {**headers(), "Idempotency-Key": "b" * 32}]:
            assert (await c.get("/api/paid", headers=h)).status == 409
    w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_uncertain_result(tmp_path):
    w = wallet()
    w.accept_pending_clear_receipt.side_effect = TimeoutError()
    async with client(w, tmp_path) as c:
        assert (await c.get("/api/paid", headers=headers())).status == 503
    w.accept_pending_clear_receipt.side_effect = None
    w.accept_pending_clear_receipt.return_value["already_accepted"] = True
    async with client(w, tmp_path) as c:
        assert (await c.get("/api/paid", headers=headers())).status == 200
    w.stage_pasted_clear_token.assert_awaited_once()


@pytest.mark.asyncio
async def test_existing_receipt_is_not_a_new_purchase(tmp_path):
    w = wallet()
    w.stage_pasted_clear_token.return_value["status"] = "accepted"
    async with client(w, tmp_path) as c:
        assert (await c.get("/api/paid", headers=headers())).status == 409
    w.accept_pending_clear_receipt.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("qr", [False, True])
async def test_chat_binds_paid_message(tmp_path, qr):
    from clear402.settlement import receiver_cipher

    w = wallet()
    app = create_app(
        policy,
        w,
        tmp_path / "db",
        infer=AsyncMock(return_value="HTTP 402"),
        cipher=receiver_cipher("test") if qr else None,
        qr=qr,
    )
    async with TestClient(TestServer(app)) as c:
        assert "Agent chat" in await (await c.get("/")).text()
        first = {"message": "How does 402 work?"}
        other = {"message": "Which mint?"}
        for msg in [first, other]:
            assert (await c.post("/api/chat", json=msg)).status == 402
        w.stage_pasted_clear_token.assert_not_called()
        assert (
            await c.post("/api/chat", json={"message": " "}, headers=headers())
        ).status == 400
        for _ in range(2):
            r = await c.post("/api/chat", json=first, headers=headers())
            assert r.status == 200 and "HTTP 402" in (await r.json())["detail"]
        assert (await c.post("/api/chat", json=other, headers=headers())).status == 409
        assert (await c.get("/api/paid", headers=headers())).status == 409
        w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_release_only_after_matching_receipt(tmp_path):
    other = Policy(policy.mint, "cmu-0022222222222222", "01" + "cd" * 32)
    w = wallet()
    infer = AsyncMock(return_value="test answer")
    app = create_app(
        policy, w, tmp_path / "db", routes={policy: "a", other: "b"}, infer=infer
    )
    async with TestClient(TestServer(app)) as c:
        url = "/api/chat?unit=" + other.unit
        msg = {"message": "hi"}
        h = headers(u=other.unit, keyset=other.keyset)
        assert (await c.post(url, json=msg)).status == 402
        assert (await c.post(url, json=msg, headers=headers())).status == 400
        assert (await c.post(url, json={**msg, "model": "a"}, headers=h)).status == 400
        assert (await c.post(url, json=msg, headers=h)).status == 503
        infer.assert_awaited_once()
        w.accept_pending_clear_receipt.return_value["unit"] = other.unit
        for _ in range(2):
            assert (await c.post(url, json=msg, headers=h)).status == 200
        infer.assert_awaited_once_with("b", "hi")


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [TimeoutError, ConnectionRefusedError])
@pytest.mark.parametrize("early", [False, True])
async def test_asleep_before_payment(tmp_path, failure, early):
    from clear402.settlement import receiver_cipher

    w = wallet()
    infer = AsyncMock(side_effect=failure())
    for _ in range(2):
        app = create_app(
            policy,
            w,
            tmp_path / "db",
            infer=infer,
            early=early,
            cipher=receiver_cipher("test") if early else None,
        )
        async with TestClient(TestServer(app)) as c:
            r = await c.post("/api/chat", json={"message": "hi"}, headers=headers())
            assert r.status == 502
            assert (await r.json())["detail"] == (
                "The AI model is asleep. Clear402 didn’t consume your token. "
                "You can copy it back into your wallet."
            )
    assert infer.await_count == 2
    w.stage_pasted_clear_token.assert_not_awaited()
    w.accept_pending_clear_receipt.assert_not_awaited()
    async with client(w, tmp_path) as c:
        assert (
            await c.post("/api/chat", json={"message": "different"}, headers=headers())
        ).status == 200


@pytest.mark.asyncio
async def test_labels_require_exact_identity():
    from aiohttp import web

    from clear402 import load_names

    rows = [
        {"unit": policy.unit, "id": "01" + "ff" * 32, "friendly_name": "Wrong"},
        {"unit": "cmu-ffffffffffffffff", "id": policy.keyset, "friendly_name": "Wrong"},
    ]

    async def keysets(request):
        return web.json_response({"keysets": rows})

    app = web.Application()
    app.router.add_get("/v1/keysets", keysets)
    async with TestServer(app) as server:
        route = Policy(
            str(server.make_url("/")).rstrip("/"), policy.unit, policy.keyset
        )
        assert await load_names([route]) == {}
        rows.append(
            {
                "unit": route.unit,
                "id": route.keyset,
                "friendly_name": "Inference credits",
            }
        )
        names = await load_names([route])
        assert names == {route: "Inference credits"}
        rows.append(rows[-1])
        assert await load_names([route]) == {}


@pytest.fixture
def route_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CLEAR402_ROUTES", raising=False)
    return tmp_path / "routes.yaml"


def route_entry(**kwargs):
    return {**policy.terms(), "model": "first", **kwargs}


def write_routes(path, *entries):
    import yaml

    path.write_text(yaml.safe_dump({"routes": list(entries)}))


@pytest.mark.parametrize(
    "changes",
    [
        {"price": True},
        {"price": 0},
        {"price": -1},
        {"price": 1.5},
        {"price": "3"},
        {"price": 2**53},
        {"model": "  "},
        {"provider": "other"},
        {"provider": "openrouter", "model": "https://other.example"},
        {"model": "openrouter://vendor/model"},
        {"model": "numes://vendor/model"},
        {"provider": "numes", "model": "https://other.example"},
        {"keyset": 123},
        {"unit": "Credits"},
        {"mint": "http://example.org"},
        {"extra": 1},
    ],
)
def test_bad_entry(route_file, changes):
    write_routes(route_file, route_entry(**changes))
    with pytest.raises(ValueError):
        load_routes()


def test_yaml_precedence_and_fail_closed(route_file, monkeypatch):
    monkeypatch.setenv("CLEAR402_MINT", policy.mint)
    monkeypatch.setenv("CLEAR402_UNIT", policy.unit)
    monkeypatch.setenv("CLEAR402_KEYSET", policy.keyset)
    assert load_routes() == {policy: "gemma3:1b"}
    write_routes(route_file, route_entry())
    assert load_routes() == {policy: "first"}
    write_routes(route_file, route_entry(), route_entry(price=2, model="second"))
    with pytest.raises(ValueError, match="Duplicate"):
        load_routes()
    for content in [
        "routes: []",
        "routes: [",
        "routes: []\nroutes: []",
        "routes: [{}]",
        "routes: !!python/object:bad {}",
    ]:
        route_file.write_text(content)
        with pytest.raises(ValueError):
            load_routes()
    monkeypatch.setenv("CLEAR402_ROUTES", "custom.yaml")
    with pytest.raises(FileNotFoundError):
        load_routes()
    write_routes(route_file.with_name("custom.yaml"), route_entry())
    assert load_routes() == {policy: "first"}


@pytest.mark.asyncio
async def test_priced_route(route_file, tmp_path):
    mint = "https://second.example"
    write_routes(
        route_file, route_entry(), route_entry(mint=mint, price=3, model="second")
    )
    routes = load_routes()
    w = wallet()
    infer = AsyncMock(return_value="ok")
    app = create_app(policy, w, tmp_path / "db", routes=routes, infer=infer)
    async with TestClient(TestServer(app)) as c:
        assert (await c.get("/api/terms", params={"unit": policy.unit})).status == 400
        assert (await (await c.get("/api/terms")).json())["price"] == 1
        query = {"mint": mint, "unit": policy.unit}
        terms = await (await c.get("/api/terms", params=query)).json()
        assert [r["price"] for r in terms["routes"]] == [1, 3]
        assert terms["model"] == "second" and terms["price"] == 3

        async def post(h=None):
            return await c.post(
                "/api/chat", params=query, json={"message": "hi"}, headers=h
            )

        challenge = await post()
        assert challenge.status == 402
        assert challenge.headers["X-Cashu"] == terms["challenge"]
        assert cbor2.loads(base64.urlsafe_b64decode(terms["challenge"][5:])) == {
            "a": 3,
            "m": [mint],
            "u": policy.unit,
        }

        def group(amount, secret, key=policy.keyset):
            return {
                "i": bytes.fromhex(key),
                "p": [{"a": amount, "s": secret, "c": b"\x02" + b"x" * 32}],
            }

        a, b = group(1, "a"), group(2, "b")
        for h in [
            headers(m=mint),
            headers(m=mint, amount=4),
            headers(t=[a, b]),
            headers(m=mint, t=[a, group(2, "b", "01" + "cd" * 32)]),
            headers(m=mint, t=[a, group(2, "a")]),
        ]:
            assert (await post(h)).status == 400
        w.stage_pasted_clear_token.assert_not_awaited()
        h = headers(m=mint, t=[{"i": a["i"], "p": a["p"] + b["p"]}])
        receipt = w.accept_pending_clear_receipt.return_value
        receipt.update(mint=mint)
        assert (await post(h)).status == 503
        infer.assert_awaited_once()
        receipt.update(amount=3)
        for _ in range(2):
            assert (await post(h)).status == 200
        infer.assert_awaited_once_with("second", "hi")


@pytest.mark.asyncio
async def test_family_endpoints(tmp_path):
    w = wallet()
    async with client(w, tmp_path) as c:
        health = await c.get("/health")
        assert health.headers["X-Content-Type-Options"] == "nosniff"
        assert (await health.json())["service"] == "clear402"
        info = await (await c.get("/info")).json()
        assert info["routes"][0]["price"] == 1
        assert (await c.get("/logo.svg")).status == 200
        w.stage_pasted_clear_token.assert_not_called()


def test_receiver_binding(tmp_path):
    from clear402 import bind_receiver

    database = tmp_path / "receipts"
    bind_receiver(database, "first")
    bind_receiver(database, "first")
    with pytest.raises(ValueError, match="different receiving wallet"):
        bind_receiver(database, "second")
    bind_receiver(database, "first")


def test_deployment_config(monkeypatch, tmp_path):
    from pathlib import Path

    from clear402 import ollama_url, receiver_key

    monkeypatch.setenv(
        "CLEAR402_ROUTES",
        str(Path(__file__).resolve().parents[1] / "deploy/routes.yaml"),
    )
    routes = load_routes()
    assert len(routes) == 4
    assert len({p.keyset for p in routes}) == 4
    satellite = Policy(
        "https://clear.safebox.dev",
        "cmu-0026af866936b7f9",
        "0148b2005de0e4ba8226867f4dc03bb3aedd08562c41de9e174eb1ee0d605ca851",
        price=1,
    )
    assert routes[satellite] == "gemma3:1b"
    assert next(iter(routes)).unit == "cmu-00e2540cd47e5c91"
    assert all(p.mint == "https://clear.safebox.dev" for p in routes)
    monkeypatch.setenv("CLEAR402_OLLAMA_URL", "http://ollama:11434/")
    assert ollama_url() == "http://ollama:11434"
    monkeypatch.setenv("CLEAR402_OLLAMA_URL", "file:///tmp")
    with pytest.raises(ValueError):
        ollama_url()
    path = tmp_path / "receiver"
    path.write_text("nsec1fixture\n")
    monkeypatch.setenv("CLEAR402_NSEC_FILE", str(path))
    monkeypatch.delenv("CLEAR402_NSEC", raising=False)
    assert receiver_key() == "nsec1fixture"
    monkeypatch.setenv("CLEAR402_NSEC", "conflict")
    with pytest.raises(ValueError):
        receiver_key()


@pytest.mark.asyncio
async def test_preview_never_accepts_payments_or_calls_model(tmp_path):
    w = wallet()
    infer = AsyncMock()
    app = create_app(policy, w, ":memory:", infer=infer, preview=True)
    async with TestClient(TestServer(app)) as c:
        terms = await (await c.get("/api/terms")).json()
        assert terms["preview"] and terms["challenge"] is None
        info = await (await c.get("/info")).json()
        assert "fixed" not in info["services"] and "/v1/models" not in str(info)
        assert "Preview only" in await (await c.get("/services")).text()
        msg = {"message": "How does 402 work?"}
        quote = await c.post("/api/chat", json=msg)
        assert quote.status == 402 and "X-Cashu" not in quote.headers
        marker = {"X-Clear402-Preview": "1"}
        response = await c.post("/api/chat", json=msg, headers=marker)
        assert response.status == 200 and "Acorn" in (await response.json())["detail"]
        assert (
            await c.post("/api/chat", json=msg, headers={**marker, **headers()})
        ).status == 400
        assert (await c.get("/api/paid", headers=headers())).status == 400
    async with client(w, tmp_path) as c:
        assert (await c.post("/api/chat", json=msg, headers=marker)).status == 402
    w.stage_pasted_clear_token.assert_not_awaited()
    infer.assert_not_awaited()


@pytest.mark.asyncio
async def test_paid_stub_settles_once_without_inference(tmp_path):
    w = wallet()
    infer = AsyncMock()
    app = create_app(policy, w, tmp_path / "db", paid_stub=True, infer=infer)
    async with TestClient(TestServer(app)) as c:
        terms = await (await c.get("/api/terms")).json()
        assert terms["paid_stub"] and not terms["preview"]
        msg = {"message": "How does 402 work?"}
        quote = await c.post("/api/chat", json=msg, headers={"X-Clear402-Preview": "1"})
        assert quote.status == 402 and quote.headers["X-Cashu"] == policy.challenge()
        for _ in range(2):
            r = await c.post("/api/chat", json=msg, headers=headers())
            assert r.status == 200 and "Acorn" in (await r.json())["detail"]
        assert (
            await c.post("/api/chat", json={"message": "other"}, headers=headers())
        ).status == 409
    w.accept_pending_clear_receipt.assert_awaited_once()
    infer.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "states,code,calls",
    [
        ([False], 409, 0),
        ([TimeoutError()], 503, 0),
        ([True, False], 409, 1),
        ([True, TimeoutError()], 503, 1),
    ],
)
async def test_check_before_and_after_generation(
    tmp_path, mint_check, states, code, calls
):
    mint_check.side_effect = states
    w = wallet()
    infer = AsyncMock(return_value="private answer")
    app = create_app(policy, w, tmp_path / "db", infer=infer)
    async with TestClient(TestServer(app)) as c:
        r = await c.post("/api/chat", json={"message": "hi"}, headers=headers())
        assert r.status == code and "private answer" not in await r.text()
    assert infer.await_count == calls
    w.stage_pasted_clear_token.assert_not_awaited()
    w.accept_pending_clear_receipt.assert_not_awaited()


@pytest.mark.asyncio
async def test_restart_resumes_without_rechecking_accepted_proofs(tmp_path, mint_check):
    w = wallet()
    infer = AsyncMock(return_value="private answer")
    receipt = w.accept_pending_clear_receipt.return_value
    w.accept_pending_clear_receipt.side_effect = [
        TimeoutError(),
        dict(receipt, already_accepted=True),
    ]
    mint_check.side_effect = [True, True]
    for status in (503, 200, 200):
        app = create_app(policy, w, tmp_path / "db", infer=infer)
        async with TestClient(TestServer(app)) as c:
            r = await c.post("/api/chat", json={"message": "hi"}, headers=headers())
            assert r.status == status
            assert ("private answer" in await r.text()) == (status == 200)
    infer.assert_awaited_once()
    w.stage_pasted_clear_token.assert_awaited_once()
    assert mint_check.await_count == 2


@pytest.mark.asyncio
async def test_checkstate_wire_protocol():
    from types import SimpleNamespace

    from acorn.b_dhke import hash_to_curve
    from aiohttp import web

    from clear402.states import unspent

    proofs = [SimpleNamespace(secret=s) for s in ("alpha", "beta")]
    ys = [hash_to_curve(p.secret.encode()).serialize().hex() for p in proofs]
    rows = [{"Y": y, "state": "UNSPENT"} for y in reversed(ys)]

    async def check(request):
        assert await request.json() == {"Ys": ys}
        return web.json_response({"states": rows})

    app = web.Application()
    app.router.add_post("/v1/checkstate", check)
    async with TestServer(app) as server:
        url = str(server.make_url("/")).rstrip("/")
        assert await unspent(url, proofs)
        for state in ("SPENT", "PENDING"):
            rows[0]["state"] = state
            assert not await unspent(url, proofs)
        for bad in (
            [rows[1]],
            [rows[1], rows[1]],
            [rows[1], {"Y": "wrong", "state": "UNSPENT"}],
        ):
            original = rows
            rows = bad
            with pytest.raises(ValueError):
                await unspent(url, proofs)
            rows = original


@pytest.mark.asyncio
async def test_chat_orders_checks_inference_then_settlement(tmp_path, mint_check):
    from unittest.mock import Mock

    w = wallet()
    events = Mock()
    infer = AsyncMock(return_value="private")
    for name, method in (
        ("state", mint_check),
        ("infer", infer),
        ("stage", w.stage_pasted_clear_token),
        ("accept", w.accept_pending_clear_receipt),
    ):
        events.attach_mock(method, name)
    app = create_app(policy, w, tmp_path / "db", infer=infer)
    async with TestClient(TestServer(app)) as c:
        for _ in range(2):
            r = await c.post("/api/chat", json={"message": "hi"}, headers=headers())
            assert r.status == 200
    assert [call[0] for call in events.mock_calls] == [
        "state",
        "infer",
        "state",
        "stage",
        "accept",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "history", [[], [{"question": "First", "answer": "Prior reply"}]]
)
async def test_early_answer_before_wallet_and_duplicate_proof(
    tmp_path, mint_check, history
):
    import asyncio

    from clear402.settlement import receiver_cipher

    w = wallet()
    release = asyncio.Event()
    started = asyncio.Event()

    async def accept(event):
        started.set()
        await release.wait()
        return wallet().accept_pending_clear_receipt.return_value

    w.accept_pending_clear_receipt.side_effect = accept
    infer = AsyncMock(return_value="answer")
    app = create_app(
        policy,
        w,
        tmp_path / "db",
        infer=infer,
        early=True,
        cipher=receiver_cipher("test"),
    )
    async with TestClient(TestServer(app)) as c:

        async def post(h):
            return await c.post(
                "/api/chat",
                json={"message": "hi", **({"history": history} if history else {})},
                headers=h,
            )

        try:
            response = await asyncio.wait_for(post(headers()), 2)
            data = await response.json()
            assert data["detail"] == "answer" and data["settlement"] == "pending"
            await asyncio.wait_for(started.wait(), 2)
            assert await (await post(headers())).json() == data
            duplicate = headers(d="same proof, different encoding")
            duplicate["Idempotency-Key"] = "c" * 32
            assert (await post(duplicate)).status == 409
            assert (await c.get("/api/settlement")).status == 404
            assert headers()["X-Cashu"].encode() not in (tmp_path / "db").read_bytes()
        finally:
            release.set()
        for _ in range(50):
            state = await (
                await c.get(
                    "/api/settlement", headers={"X-Clear402-Ticket": data["ticket"]}
                )
            ).json()
            if state["settlement"] == "settled":
                break
            await asyncio.sleep(0.01)
        assert state == {"settlement": "settled"}
        assert (await (await post(headers())).json())["settlement"] == "settled"
        infer.assert_awaited_once()
        if history:
            assert infer.await_args.kwargs["history"] == history
        mint_check.assert_awaited_once()
        w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_early_recovery_after_restart(tmp_path, mint_check):
    import asyncio
    import sqlite3
    from contextlib import closing

    from clear402.settlement import receiver_cipher

    w = wallet()
    w.accept_pending_clear_receipt.side_effect = TimeoutError()
    db = tmp_path / "db"
    infer = AsyncMock(return_value="answer")
    cipher = receiver_cipher("test")
    async with TestClient(
        TestServer(create_app(policy, w, db, infer=infer, early=True, cipher=cipher))
    ) as c:
        response = await c.post("/api/chat", json={"message": "hi"}, headers=headers())
        assert (await response.json())["settlement"] == "pending"
    with closing(sqlite3.connect(db)) as con, con:
        assert con.execute("SELECT attempts FROM settlement_jobs").fetchone() == (1,)
        con.execute("UPDATE settlement_jobs SET due=0")
    w.accept_pending_clear_receipt.side_effect = None
    w.accept_pending_clear_receipt.return_value["already_accepted"] = True
    async with TestClient(
        TestServer(create_app(policy, w, db, infer=infer, cipher=cipher))
    ) as c:
        await asyncio.sleep(0.05)
        r = await c.post("/api/chat", json={"message": "hi"}, headers=headers())
        assert (await r.json())["settlement"] == "settled"
    with closing(sqlite3.connect(db)) as con:
        assert con.execute("SELECT payload FROM settlement_jobs").fetchone() == (None,)
    w.stage_pasted_clear_token.assert_awaited_once()
    infer.assert_awaited_once()
    mint_check.assert_awaited_once()


@pytest.mark.asyncio
async def test_paid_followup_ollama_messages_and_retry(tmp_path, monkeypatch):
    from aiohttp import web

    calls = []

    async def reply(request):
        calls.append(await request.json())
        return web.json_response({"done": True, "message": {"content": "Edinburgh"}})

    app = web.Application()
    app.router.add_post("/api/chat", reply)
    w = wallet()
    pair = {
        "question": "Who invented the telephone?",
        "answer": "Alexander Graham Bell",
    }
    follow = {"message": "Where was he born?", "history": [pair]}
    async with TestServer(app) as model:
        monkeypatch.setenv("CLEAR402_OLLAMA_URL", str(model.make_url("/")))
        async with TestClient(TestServer(create_app(policy, w, tmp_path / "db"))) as c:
            quote = await c.post("/api/chat", json=follow)
            assert quote.status == 402 and not calls
            for previous in [pair, dict(reversed(list(pair.items())))]:
                r = await c.post(
                    "/api/chat",
                    json=dict(follow, history=[previous]),
                    headers=headers(),
                )
                assert r.status == 200 and (await r.json())["detail"] == "Edinburgh"
            assert (
                await c.post(
                    "/api/chat", json=dict(follow, history=[]), headers=headers()
                )
            ).status == 409
    assert len(calls) == 1
    msgs = calls[0]["messages"]
    assert msgs[0]["role"] == "system"
    assert msgs[1:] == [
        {"role": "user", "content": pair["question"]},
        {"role": "assistant", "content": pair["answer"]},
        {"role": "user", "content": follow["message"]},
    ]
    w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_history_bounds_and_legacy_request(tmp_path, mint_check):
    pair = {"question": "first", "answer": "reply"}
    w = wallet()
    async with client(w, tmp_path) as c:
        for invalid in [
            None,
            "bad",
            [{"role": "system", "content": "bad"}],
            [dict(pair, role="assistant")],
            [pair] * 5,
            [dict(pair, question="a" * 501)],
            [dict(pair, answer="b" * 6000)],
        ]:
            r = await c.post(
                "/api/chat",
                json={"message": "next", "history": invalid},
                headers=headers(),
            )
            assert r.status == 400
        mint_check.assert_not_called()
        for item in [{"message": "hello"}, {"message": "hello", "history": []}]:
            assert (
                await c.post("/api/chat", json=item, headers=headers())
            ).status == 200
        w.accept_pending_clear_receipt.assert_awaited_once()
    async with TestClient(
        TestServer(create_app(policy, w, tmp_path / "db", history_turns=0))
    ) as c:
        assert (await (await c.get("/api/terms")).json())["history_turns"] == 0
        assert (
            await c.post("/api/chat", json={"message": "next", "history": [pair]})
        ).status == 400


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model",
    [
        "gemma3:1b",
        "openrouter://vendor/model",
        "numes://deepseek/deepseek-v4.1-flash:free",
    ],
)
async def test_prepaid_token_retries_refill_and_exhaustion(tmp_path, mint_check, model):
    import asyncio
    from dataclasses import replace

    from clear402.settlement import receiver_cipher

    w = wallet()
    w.accept_pending_clear_receipt.return_value["amount"] = 2
    owner = {"X-Clear402-Pass": "f" * 32}
    purchase = {**owner, **headers(amount=2)}
    pack = {"requests": 2, "model": model, "keyset": policy.keyset, "price": 2}
    question = {"message": "hello", "model": pack["model"]}
    use = {**owner, "Idempotency-Key": "b" * 32}
    infer = AsyncMock(return_value="reply")
    other = replace(policy, unit="cmu-0022222222222222")

    def start():
        return TestClient(
            TestServer(
                create_app(
                    policy,
                    w,
                    tmp_path / "db",
                    infer=infer,
                    early=True,
                    routes={policy: pack["model"], other: pack["model"]},
                    cipher=receiver_cipher("test"),
                )
            )
        )

    async with start() as c:
        for n in [0, 1, 21, True, 1.5, "5"]:
            assert (
                await c.post(
                    "/api/prepay", json=dict(pack, requests=n), headers=purchase
                )
            ).status == 400
        assert (
            await c.post("/api/prepay", json=dict(pack, price=1), headers=purchase)
        ).status == 409
        quote = await c.post("/api/prepay", json=pack, headers=owner)
        assert (
            quote.status == 402
            and quote.headers["X-Cashu"] == replace(policy, price=2).challenge()
        )
        assert (
            await c.post("/api/prepay", json=pack, headers={**owner, **headers()})
        ).status == 400
        mint_check.assert_not_called()
        from acorn.token_codec import cashub_to_bech32m

        shared = cashub_to_bech32m(purchase["X-Cashu"])
        for tender in (purchase, {**purchase, "X-Cashu": shared}):
            res = await c.post("/api/prepay", json=pack, headers=tender)
            assert (await res.json())["remaining"] == 2
        w.accept_pending_clear_receipt.assert_awaited_once()
        infer.assert_not_called()
        assert (
            await c.post(
                "/api/prepay/chat?unit=" + other.unit, json=question, headers=use
            )
        ).status == 402
        foreign = {**use, "X-Clear402-Pass": "e" * 32}
        assert (
            await c.post("/api/prepay/chat", json=question, headers=foreign)
        ).status == 402
        assert (
            await c.post("/api/prepay", json=pack, headers={**purchase, **foreign})
        ).status == 409
        infer.side_effect = RuntimeError()
        assert (
            await c.post("/api/prepay/chat", json=question, headers=use)
        ).status == 502
        assert (await (await c.get("/api/prepay", headers=owner)).json())[
            "remaining"
        ] == 2
        infer.side_effect = None
        for _ in range(2):
            res = await c.post("/api/prepay/chat", json=question, headers=use)
            assert await res.json() == {"detail": "reply", "remaining": 1}
        assert (
            await c.post(
                "/api/prepay/chat", json=dict(question, message="changed"), headers=use
            )
        ).status == 409
    async with start() as c:
        assert (
            await (await c.post("/api/prepay/chat", json=question, headers=use)).json()
        )["remaining"] == 1
        assert infer.await_count == 2
        started = asyncio.Event()
        done = asyncio.Event()

        async def wait(*args, **kwargs):
            started.set()
            await done.wait()
            return "final"

        infer.side_effect = wait

        def spend(letter):
            return c.post(
                "/api/prepay/chat",
                json=question,
                headers={**owner, "Idempotency-Key": letter * 32},
            )

        task = asyncio.create_task(spend("c"))
        try:
            await asyncio.wait_for(started.wait(), 2)
            assert (await spend("d")).status == 409
        finally:
            done.set()
        assert (await (await task).json())["remaining"] == 0
        assert (await spend("d")).status == 402
        w.stage_pasted_clear_token.return_value["event_id"] = "refill"
        w.accept_pending_clear_receipt.return_value["event_id"] = "refill"
        payment = {**owner, **headers("new", amount=2), "Idempotency-Key": "c" * 32}
        assert (await (await c.post("/api/prepay", json=pack, headers=payment)).json())[
            "remaining"
        ] == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider, model",
    [
        ("openrouter", "vendor/model"),
        ("numes", "deepseek/deepseek-v4.1-flash:free"),
        ("numes-btc", "mistralai/mistral-small-24b-instruct-2501"),
        ("numes-btc", "meta-llama/llama-3.1-8b-instruct"),
        ("numes-btc", "deepseek/deepseek-v4.1-flash-1017"),
    ],
)
async def test_hosted_paid_chat(route_file, tmp_path, monkeypatch, provider, model):
    from aiohttp import web

    from clear402 import hosted
    from clear402.check_models import check_models

    identity = provider + "://" + model
    prefix = "CLEAR402_" + provider.upper().replace("-", "_")
    other = "NUMES" if provider == "openrouter" else "OPENROUTER"
    monkeypatch.setenv(f"CLEAR402_{other}_API_KEY", "wrong-key")
    entry = route_entry(provider=provider, model=model)
    write_routes(route_file, entry, route_entry(unit="cmu-0022222222222222"))
    assert list(load_routes().values()) == [identity, "first"]
    write_routes(route_file, entry)
    routes = load_routes()
    assert routes[policy] == identity
    monkeypatch.delenv(f"{prefix}_API_KEY", raising=False)
    with pytest.raises(ValueError, match="API_KEY"):
        hosted.settings(provider)
    monkeypatch.setenv(f"{prefix}_API_KEY", "private-test-key")
    monkeypatch.setenv(f"{prefix}_MAX_TOKENS", "0")
    with pytest.raises(ValueError, match="MAX_TOKENS"):
        hosted.settings(provider)
    monkeypatch.setenv(f"{prefix}_MAX_TOKENS", "256")
    calls = []

    async def models(request):
        assert request.headers["Authorization"] == "Bearer private-test-key"
        return web.json_response({"data": [{"id": model, "billing_currency": "BTC"}]})

    key_data = {"billing_currency": "BTC", "disabled": False, "is_management_key": False}

    async def key(request):
        assert request.headers["Authorization"] == "Bearer private-test-key"
        return web.json_response({"data": key_data})

    async def chat(request):
        assert request.headers["Authorization"] == "Bearer private-test-key"
        assert "X-Cashu" not in request.headers
        calls.append(await request.json())
        if len(calls) == 1:
            return web.json_response({"error": "private-test-key"}, status=429)
        return web.json_response(
            {"choices": [{"finish_reason": "stop", "message": {"content": "Answer"}}]}
        )

    upstream = web.Application()
    if provider == "numes-btc":
        upstream.router.add_get("/key", key)
    upstream.router.add_get("/models", models)
    upstream.router.add_post("/chat/completions", chat)
    w = wallet()
    data = {"message": "next", "history": [{"question": "q", "answer": "a"}]}
    async with TestServer(upstream) as server:
        monkeypatch.setitem(
            hosted.APIS, provider, str(server.make_url("/")).rstrip("/")
        )
        if provider == "numes-btc":
            monkeypatch.setenv("CLEAR402_NUMES_API_KEY", "private-test-key")
            with pytest.raises(ValueError, match="separate"):
                hosted.settings(provider)
            monkeypatch.setenv("CLEAR402_NUMES_API_KEY", "usd-only")
            for field, bad in (("billing_currency", "USD"), ("disabled", True),
                               ("is_management_key", True)):
                previous = key_data[field]
                key_data[field] = bad
                with pytest.raises(ValueError, match="BTC inference key"):
                    await hosted.generate(identity, "hello", [])
                key_data[field] = previous
            assert not calls
        await check_models()
        async with TestClient(
            TestServer(create_app(policy, w, tmp_path / "db", routes=routes))
        ) as c:
            terms = await (await c.get("/api/terms")).json()
            assert terms["provider"] == provider and terms["model"] == routes[policy]
            assert "private-test-key" not in str(terms)
            rates = await (await c.get("/rates")).text()
            assert (
                hosted.NAMES[provider] in rates
                and model in rates
                and identity not in rates
            )
            assert (await c.post("/api/chat", json=data)).status == 402 and not calls
            browser = {**headers(), "Origin": "https://chat.example"}
            stale = await c.post("/api/chat", json=data, headers=browser)
            assert stale.status == 409 and not calls
            browser["X-Clear402-Model"] = terms["model"]
            failed = await c.post("/api/chat", json=data, headers=browser)
            assert (
                failed.status == 502 and "private-test-key" not in await failed.text()
            )
            assert failed.headers["X-Clear402-Failure"] == "provider_unavailable"
            assert failed.headers["X-Clear402-Provider-Reason"] == "rate_limited"
            assert "rate limit" in (await failed.json())["detail"]
            w.accept_pending_clear_receipt.assert_not_called()
            for _ in range(2):
                r = await c.post("/api/chat", json=data, headers=headers())
                assert r.status == 200 and (await r.json())["detail"] == "Answer"
    assert len(calls) == 2
    assert calls[0] == calls[1]
    assert calls[0]["model"] == model
    assert calls[0]["max_tokens"] == 256
    assert [m["content"] for m in calls[0]["messages"][1:]] == ["q", "a", "next"]
    w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.parametrize(
    "fields",
    [
        {"route_id": ""},
        {"route_id": "../bad"},
        {"route_id": 123},
        {"lightning_sats": 0},
        {"lightning_sats": True},
        {"lightning_sats": 1.1},
        {"lightning_sats": -1},
    ],
)
def test_invalid_offering(route_file, fields):
    write_routes(route_file, route_entry(**fields))
    with pytest.raises(ValueError):
        load_routes()


def test_offering_conflicts(route_file):
    named = route_entry(model="other", route_id="other")
    for extra in [
        route_entry(model="third", route_id="other"),
        route_entry(model="other", route_id="duplicate", price=3),
        route_entry(model="other", unit="cmu-1122334455667788", lightning_sats=105),
    ]:
        write_routes(route_file, named, extra)
        with pytest.raises(ValueError):
            load_routes()


@pytest.mark.asyncio
async def test_shared_credit_model_selection_and_retry(route_file, tmp_path):
    write_routes(
        route_file,
        route_entry(),
        route_entry(model="second", route_id="two", price=2),
        route_entry(unit="cmu-1122334455667788", model="second", price=3),
    )
    routes = load_routes()
    w = wallet()
    w.accept_pending_clear_receipt.return_value["amount"] = 2
    infer = AsyncMock(return_value="reply")
    app = create_app(policy, w, tmp_path / "db", routes=routes, infer=infer)
    async with TestClient(TestServer(app)) as c:
        legacy = "?mint=" + policy.mint + "&unit=" + policy.unit
        named = legacy + "&route=two"
        for suffix in ("", legacy):
            terms = await (await c.get("/api/terms" + suffix)).json()
            assert terms["model"] == "first" and terms["price"] == 1
        for suffix in (
            "?route=bad",
            "?route=",
            "?route=two&unit=bad",
            "?route=two&mint=bad",
            "?route=two&route=two",
        ):
            assert (await c.get("/api/terms" + suffix)).status == 400
        terms = await (await c.get("/api/terms?route=two")).json()
        assert terms["price"] == 2 and terms["model"] == "second"
        assert [r["price"] for r in terms["routes"] if r["model"] == "second"] == [2, 3]
        msg = {"message": "hello"}
        quote = await c.post("/api/chat" + named, json=msg)
        assert quote.status == 402 and quote.headers["X-Cashu"] == terms["challenge"]
        assert (
            await c.post("/api/chat" + named, json=msg, headers=headers())
        ).status == 400
        assert (
            await c.post(
                "/api/chat" + named, json=msg, headers={"X-Clear402-Model": "first"}
            )
        ).status == 409
        for _ in range(2):
            assert (
                await c.post("/api/chat" + named, json=msg, headers=headers(amount=2))
            ).status == 200
        infer.assert_awaited_once_with("second", "hello")
        w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_existing_pass_survives_adding_model(tmp_path):
    import sqlite3
    from dataclasses import replace

    from clear402.prepaid import digest
    from clear402.settlement import receiver_cipher

    db = tmp_path / "db"
    w = wallet()
    key = "f" * 32
    owner = {"X-Clear402-Pass": key}
    old = {
        "mint": policy.mint,
        "unit": policy.unit,
        "keyset": policy.keyset,
        "price": 1,
    }
    assert policy.terms() == old
    infer = AsyncMock(return_value="ok")
    named = replace(policy, route_id="premium")
    app = create_app(
        policy,
        w,
        db,
        routes={policy: "local", named: "next"},
        cipher=receiver_cipher("test"),
        infer=infer,
    )
    with sqlite3.connect(db) as con:
        con.execute(
            "insert into prepaid_grants values(?,?,?)",
            ("legacy", digest([key, old, "local"]), 3),
        )
    async with TestClient(TestServer(app)) as c:
        assert (await (await c.get("/api/prepay", headers=owner)).json())[
            "remaining"
        ] == 3
        assert (await (await c.get("/api/prepay?route=premium", headers=owner)).json())[
            "remaining"
        ] == 0
        h = {**owner, "Idempotency-Key": "a" * 32}
        assert (
            await c.post(
                "/api/prepay/chat?route=premium",
                headers=h,
                json={"model": "next", "message": "hi"},
            )
        ).status == 402
        assert (
            await c.post(
                "/api/prepay/chat", headers=h, json={"model": "local", "message": "hi"}
            )
        ).status == 200
        infer.assert_awaited_once_with("local", "hi")


@pytest.mark.asyncio
async def test_exact_payment_across_encodings(tmp_path):
    from acorn.token_codec import cashub_to_bech32m

    w = wallet()
    h = headers()
    token = h["X-Cashu"]
    shared = cashub_to_bech32m(token)
    async with client(w, tmp_path) as c:
        for bad in (shared[:-1], shared[:8].upper() + shared[8:]):
            r = await c.get("/api/paid", headers={**h, "X-Cashu": bad})
            assert r.status == 400 and bad not in await r.text()
        w.stage_pasted_clear_token.assert_not_called()
        r = await c.get("/api/paid", headers={**h, "X-Cashu": shared})
        assert r.status == 200
        assert (await c.get("/api/paid", headers=h)).status == 200
        w.accept_pending_clear_receipt.assert_awaited_once()
