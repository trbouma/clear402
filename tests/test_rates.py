from pathlib import Path

import pytest
import yaml
from aiohttp.test_utils import TestClient, TestServer

from clear402 import create_app
from clear402.routes import load_routes

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sheet(tmp_path, monkeypatch):
    path = tmp_path / "rates.yaml"
    config = yaml.safe_load((ROOT / "rates.example.yaml").read_text())
    monkeypatch.setenv("CLEAR402_ROUTES", str(path))

    def load():
        path.write_text(yaml.safe_dump(config, sort_keys=False))
        return load_routes()

    return config, load


def test_sheet_preserves_pilot_routes(sheet, monkeypatch):
    _, load = sheet
    routes = load()
    monkeypatch.setenv("CLEAR402_ROUTES", str(ROOT / "deploy/routes.yaml"))
    old = load_routes()
    assert list(routes)[:-1] == list(old)
    brazil = list(routes)[-1]
    assert brazil.mint == "https://brazil-mint.safebox.dev"
    assert brazil.unit == "cmu-0021d2d6267eec95"
    assert brazil.keyset == (
        "01340db02a2c4e5a08056b788f3462898d676e58f7b37c5032c503fb2ccc3fb793"
    )
    assert list(routes.values()) == [
        "gemma3:1b",
        "gemma3:1b",
        "openrouter://openai/gpt-4.1-nano",
        "gemma3:1b",
        "openrouter://mistralai/mistral-small-3.2-24b-instruct",
    ]
    assert all(p.price == 1 and p.lightning_sats == 21 for p in old)
    assert brazil.price == 1 and brazil.lightning_sats is None


@pytest.mark.parametrize(
    "bad",
    [
        {"prices": {"missing": 1}},
        {"prices": {}},
        {"prices": {"compute": 0}},
        {"prices": {"compute": True}},
        {"prices": {"compute": 1.5}},
        {"prices": {"compute": {"price": 1, "unknown": "id"}}},
        {"lightning_sats": -1},
        {"model": "gemma3:1b", "provider": "ollama"},
        {"unknown": 2},
        {"prices": {"compute": 3}},
    ],
)
def test_bad_sheet(sheet, bad):
    config, load = sheet
    config["rates"][1].update(bad)
    with pytest.raises(ValueError):
        load()


@pytest.mark.asyncio
async def test_rate_page_and_checkout(sheet, tmp_path):
    config, load = sheet
    row = config["rates"][1]
    row["prices"]["compute"] = {"price": 3, "route_id": "nano"}
    row["lightning_sats"] = 42
    routes = load()
    default = next(iter(routes))
    app = create_app(
        default, None, tmp_path / "db", routes=routes, names={default: "<Compute>"}
    )
    async with TestClient(TestServer(app)) as c:
        assert 'href="services"' in await (await c.get("/")).text()
        directory = await (await c.get("/info")).json()
        assert directory["discovery_version"] == 1
        assert directory["services"]["fixed"]["catalogue"] == "/v1/models"
        assert "metered" not in directory["services"]
        assert "funding" not in directory["services"]
        response = await c.get(directory["links"]["services"])
        assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
        assert "default-src 'none'" in response.headers["Content-Security-Policy"]
        page = await response.text()
        assert "&lt;Compute&gt;" in page and "<Compute>" not in page
        assert "Metered coding" not in page and "QR checkout" not in page
        assert (await c.post("/services")).status == 405
        response = await c.get("/rates")
        page = await response.text()
        assert (
            response.status == 200 and response.headers["Cache-Control"] == "no-store"
        )
        assert "&lt;Compute&gt;" in page and "<Compute>" not in page
        assert "OpenRouter" in page and "Ollama" in page and "42 sats" not in page
        assert 'route=nano">3 CMU</a>' in page
        assert (await c.post("/rates")).status == 405
        terms = await (await c.get("/api/terms?route=nano")).json()
        assert terms["model"] == "openrouter://openai/gpt-4.1-nano"
        assert terms["price"] == 3 and "lightning_sats" not in terms
        r = await c.post("/api/chat?route=nano", json={"message": "hello"})
        assert r.status == 402 and r.headers["X-Cashu"] == terms["challenge"]
        assert (await (await c.get("/api/terms")).json())["price"] == 1


def test_numes_brazil_only_offer(sheet):
    config, load = sheet
    original = load()
    config["rates"].append(
        {
            "provider": "numes",
            "model": "deepseek/deepseek-v4.1-flash:free",
            "lightning_sats": None,
            "prices": {"brazil": {"price": 1, "route_id": "brazil-deepseek"}},
        }
    )
    offers = load()
    assert original.items() <= offers.items()
    (offer,) = offers.keys() - original.keys()
    assert offers[offer] == "numes://deepseek/deepseek-v4.1-flash:free"
    assert offer.mint == "https://brazil-mint.safebox.dev"
    assert offer.price == 1 and offer.lightning_sats is None


def test_optional_numes_btc_rates(sheet):
    config, load = sheet
    original = load()
    example = (ROOT / "rates.example.yaml").read_text()
    start = example.index("  # - provider: numes-btc")
    end = example.index("# Trusted payment identities.")
    credit = example.index("  # inference:")
    enabled = (example[:start] + example[start:end].replace("  # ", "  ")
               + example[end:credit] + example[credit:].replace("  # ", "  "))
    config.update(yaml.safe_load(enabled))
    routes = load()
    assert original.items() <= routes.items()
    added = routes.keys() - original.keys()
    assert {p.route_id: routes[p] for p in added} == {
        "inference-numes-mistral-24b": "numes-btc://mistralai/mistral-small-24b-instruct-2501",
        "inference-numes-llama-8b": "numes-btc://meta-llama/llama-3.1-8b-instruct",
        "inference-numes-deepseek-1017": "numes-btc://deepseek/deepseek-v4.1-flash-1017",
    }
    for p in added:
        assert p.price == 1 and p.lightning_sats is None
        assert p.unit == "cmu-008057f10479383f"
        assert p.mint == "https://brazil-mint.safebox.dev"
