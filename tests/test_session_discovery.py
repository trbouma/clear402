"""Phase 2 uses the regular OpenAI surface and synthetic mint receipts."""

from types import SimpleNamespace

import pytest
import test_funding as mint
import test_metered_sheet as sheet
from test_qwen_coding import ROW
from test_sessions import BALANCE, BODY, CLOSE, CREATE, HEADERS, OWNER, SPEND

from clear402 import hosted, metered
from clear402.availability import Boumster
from clear402.sessions import coding_models

case = mint.case
setup = sheet.setup
pytestmark = pytest.mark.asyncio
MODELS = "/v1/models"
CHAT = "/v1/chat/completions"
QWEN = dict(ROW, source=sheet.MISTRAL.route_id)
LOCAL = sheet.LOCAL_CODING


def client(setup, case, **options):
    start, _, _ = setup
    return start(
        [QWEN, LOCAL, sheet.MISTRAL_ROW],
        {sheet.MISTRAL: hosted.MISTRAL_SMALL},
        funding_socket=case.path,
        funding_tokens=True,
        coding_source=sheet.MISTRAL.route_id,
        **options,
    )


async def test_goose_catalogue_and_no_spending(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    async with client(setup, case, sessions=True) as c:
        public = await (await c.get(MODELS)).json()
        assert (await c.get(MODELS, headers=SPEND)).status == 401
        assert (await c.post(CREATE, json=BODY, headers=HEADERS)).status == 200
        assert await (await c.get(MODELS)).json() == public
        r = await c.get(MODELS, headers=SPEND)
        assert r.status == 200 and "no-store" in r.headers["Cache-Control"]
        assert r.headers["Vary"] == "Authorization"
        content = await r.text()
        for secret in (
            mint.OLD,
            case.exchange["token"],
            "a" * 64,
            "b" * 64,
            case.keys[0],
            "localhost",
        ):
            assert secret not in content
        result = await r.json()
        assert result["object"] == "list"
        models = {item["id"]: item for item in result["data"]}
        assert set(models) == {hosted.MISTRAL_SMALL, metered.QWEN_MODEL, LOCAL["model"]}
        assert models[LOCAL["model"]]["context_length"] == 8192
        for item in models.values():
            assert item["object"] == "model"
            assert item["supported_api_endpoints"] == ["chat.completions"]
            assert "tools" in item["supported_parameters"]
            assert item["architecture"]["input_modalities"] == ["text"]
            (offer,) = item["clear402"]
            assert offer["coding"]["tools"] and not offer["coding"]["stream"]
        assert models[hosted.MISTRAL_SMALL]["clear402"][0]["price"] == 1
        native = await (await c.get(MODELS + "?operation=metered-coding")).json()
        for offer in native["data"]:
            assert models[offer["model"]]["clear402"] == [offer]
        assert (await c.get(MODELS + "?operation=metered", headers=SPEND)).status == 400
        for path in (CHAT, CHAT + "?route=" + metered.QWEN_ROUTE):
            r = await c.post(
                path, headers=SPEND, json={"model": metered.QWEN_MODEL, "stream": True}
            )
            assert r.status == 400
            assert (await r.json())["error"]["code"] == "session_inference_disabled"
        assert (await (await c.get(BALANCE, headers=OWNER)).json())["available"] == 75
        assert (await c.post(CLOSE, headers=OWNER)).status == 200
        assert (await c.get(MODELS, headers=SPEND)).status == 401
        assert len(case.keys) == 1
        assert not setup[1].method_calls


async def test_pending_invalid_and_mixed_keys(case):
    case.fail = "/v1/token/refresh"
    async with case.start(tokens=True, sessions=True) as c:
        assert (await c.post(CREATE, json=BODY, headers=HEADERS)).status == 503
        for headers in [
            OWNER,
            SPEND,
            {"Authorization": "Bearer sk-bad"},
            {"Authorization": "Bearer sk-" + "1" * 64},
            [*SPEND.items(), *OWNER.items()],
        ]:
            r = await c.get(MODELS, headers=headers)
            assert r.status == 401 and r.headers["WWW-Authenticate"] == "Bearer"
            assert (await r.json())["error"]["code"] == "invalid_api_key"
            assert (await c.post(CHAT, headers=headers, json={})).status == 401
        mixed = {**SPEND, "X-Cashu": mint.OLD}
        assert (await c.get(MODELS, headers=mixed)).status == 400
        assert (await c.post(CHAT, headers=mixed, json={})).status == 400
        assert len(case.keys) == 1


async def test_default_and_restart(case):
    async with case.start(tokens=True) as c:
        assert (
            await (await c.get(MODELS, headers=SPEND)).json()
            == await (await c.get(MODELS)).json()
        )
    async with case.start(tokens=True, sessions=True) as c:
        assert (await c.post(CREATE, json=BODY, headers=HEADERS)).status == 200
    async with case.start(tokens=True, sessions=True) as c:
        # Only chat is configured. Never fall back to public models.
        assert await (await c.get(MODELS, headers=SPEND)).json() == {
            "object": "list",
            "data": [],
        }
        assert (
            await c.post(
                CHAT,
                json={
                    "model": "gemma3:1b",
                    "messages": [{"role": "user", "content": "hello"}],
                },
            )
        ).status == 402


async def test_eligibility():
    item = SimpleNamespace(
        policy=sheet.MISTRAL,
        model="demo",
        structured=True,
        available=True,
        describe=lambda: {"coding": {"tools": True}},
    )

    def catalogue(*items, retired=()):
        return coding_models(None, {}, dict(enumerate(items)), retired)

    assert len(catalogue(item)) == 1
    assert not catalogue(item, retired={"demo"})
    assert not catalogue(item, item)
    for field in ("mint", "unit", "keyset"):
        item.policy = SimpleNamespace(**(vars(sheet.MISTRAL) | {field: "other"}))
        assert not catalogue(item)
    item.policy = sheet.MISTRAL
    item.available = False
    assert not catalogue(item)


async def test_live_inventory_filters_local(setup, case, monkeypatch):
    monkeypatch.setenv("CLEAR402_BOUMSTER_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("CLEAR402_BOUMSTER_MONITOR", "1")

    async def no_network(self, app):
        yield

    monkeypatch.setattr(Boumster, "lifecycle", no_network)
    async with client(setup, case, sessions=True) as c:
        assert (await c.post(CREATE, json=BODY, headers=HEADERS)).status == 200
        for status in ("Offline", "Checking", "Online"):
            monkeypatch.setattr(
                Boumster, "status", lambda self, model, state=status: state
            )
            data = await (await c.get(MODELS, headers=SPEND)).json()
            ids = {item["id"] for item in data["data"]}
            assert (LOCAL["model"] in ids) == (status == "Online")
            assert metered.QWEN_MODEL in ids
