from datetime import date, timedelta

import pytest
from test_agent_sdk import CHANGE, START
from test_briefings import pilot as daily_pilot  # noqa: F401
from test_service import headers

from clear402 import change, daily

PATH = "/v1/collections?route=daily-mix"


def test_catalog():
    day = date(2026, 12, 1)
    cards = daily.collection(day)["cards"]
    assert len(set(cards)) == 64
    assert set(cards).isdisjoint(daily.collection(day + timedelta(days=1))["cards"])
    for deck in daily.DECKS:
        assert len(set(deck)) == 40
        for card in deck:
            assert card.isascii() and card.isprintable()
            fields = card.split("|")
            assert len(fields) in (2, 3) and fields[0]
            assert max(map(len, fields[:2])) <= 42
            assert len(fields[-1]) <= 60
            assert (len(fields) == 3) == (deck is daily.DECKS[2])


@pytest.mark.asyncio
async def test_collection(request, monkeypatch):
    start, w = request.getfixturevalue("daily_pilot")
    async with start() as c:
        assert (await c.post(PATH, json={})).status == 404
    async with start(daily_mix=True, price="2") as c:
        info = await (await c.get("/info")).json()
        service = info["services"]["collections"]
        assert service["catalogue"] == "/api/terms?route=daily-mix"
        assert service["post"] == "/v1/collections"
        assert "Daily Mix" in await (await c.get("/services")).text()
        offer = await c.post(PATH, json={})
        assert offer.status == 402 and offer.headers["X-Cashu"]
        data = await offer.json()
        assert data["price"] == 1 and data["change"]["max_tender"] == 10
        assert data["operation"] == "daily-mix" and "cards" not in data
        assert (await c.post(PATH, json={}, headers=headers())).status == 400
        assert (
            await c.post(PATH, json={"edition_id": "a" * 64}, headers=headers())
        ).status == 410
        w.accept_pending_clear_receipt.assert_not_called()
        body = {"edition_id": data["edition_id"]}
        result = await (await c.post(PATH, json=body, headers=headers())).json()
        assert result["settlement"] == "settled" and len(result["cards"]) == 64
        tomorrow = daily.today() + timedelta(days=1)
        monkeypatch.setattr(daily, "today", lambda: tomorrow)
    async with start(daily_mix=True, price="2") as c:
        assert await (await c.post(PATH, json=body, headers=headers())).json() == result
        w.accept_pending_clear_receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_change_recovery(request, monkeypatch):
    start, _ = request.getfixturevalue("daily_pilot")
    async with start(daily_mix=True) as c:
        data = await (await c.post(PATH, json={})).json()
        body = {"edition_id": data["edition_id"]}
        h = {
            "X-Cashu": START,
            "Idempotency-Key": "a" * 64,
            "X-Clear402-Change": data["change"]["quote"],
        }
        assert (
            await c.post(PATH, json=body, headers={**h, "X-Clear402-Change": "0" * 64})
        ).status == 409
        result = await (await c.post(PATH, json=body, headers=h)).json()
        assert result["payment"]["change_token"] == CHANGE
        assert result["payment"]["charged"] == 1
        monkeypatch.setattr(change.ClearSplitJournal, "status", lambda *_: "complete")
        tomorrow = daily.today() + timedelta(days=1)
        monkeypatch.setattr(daily, "today", lambda: tomorrow)
        assert await (await c.post(PATH, json=body, headers=h)).json() == result
