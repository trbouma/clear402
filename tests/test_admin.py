from unittest.mock import AsyncMock

import pytest
from aiohttp.test_utils import TestClient, TestServer

from clear402 import Policy, create_app
from clear402.admin import aggregate

policy = Policy("https://mint.example", "cmu-0000000000000001", "01" + "ab" * 32)
receipt = {
    "mint": policy.mint,
    "unit": policy.unit,
    "amount": 7,
    "keyset_ids": [policy.keyset],
    "status": "accepted",
    "event_id": "secret-id",
    "comment": "private text",
    "token": "cashuBprivate",
}
balance = {
    "mint": policy.mint,
    "unit": policy.unit,
    "keysets": [
        {"keyset": policy.keyset, "amount": 3},
        {"keyset": "other", "amount": 200},
    ],
    "event_ids": ["private-event"],
}


def test_receipt_isolation():
    other = Policy("https://second.example", policy.unit, policy.keyset)
    rows = [
        receipt,
        receipt,
        dict(receipt, event_id="pending", status="pending"),
        dict(receipt, event_id="wrong", keyset_ids=["other"]),
        dict(receipt, event_id="other", unit="cmu-0000000000000002"),
        dict(receipt, event_id="second", mint=other.mint, amount=2),
    ]
    assert aggregate([policy, other], rows, [balance]) == {
        (policy.mint, policy.unit, policy.keyset): [1, 7, 3],
        (other.mint, other.unit, other.keyset): [1, 2, 0],
    }


@pytest.mark.asyncio
async def test_public_admin_only_discloses_aggregates(tmp_path):
    wallet = AsyncMock()
    wallet.get_clear_receipts.return_value = [receipt]
    wallet.get_clear_balances.return_value = [balance]
    app = create_app(policy, wallet, tmp_path / "db", names={policy: "<b>Credits</b>"})
    async with TestClient(TestServer(app)) as client:
        assert 'href="admin"' in await (await client.get("/")).text()
        r = await client.get("/admin")
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        page = await r.text()
        for value in (
            "&lt;b&gt;Credits&lt;/b&gt;",
            policy.unit,
            policy.keyset,
            policy.mint,
            "gemma3:1b",
            "1 CMU",
            'data-label="Collected">7<',
            'data-label="Spendable">3<',
        ):
            assert value in page
        for value in (
            "secret-id",
            "private-event",
            "cashuBprivate",
            "private text",
            "<b>Credits</b>",
        ):
            assert value not in page
        assert (await client.post("/admin")).status == 405
        assert (await client.get("/admin")).status == 200
        wallet.get_clear_receipts.assert_awaited_once_with(
            status="accepted", include_tokens=False
        )
        wallet.get_clear_balances.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("preview", [True, False])
async def test_admin_unavailable(tmp_path, preview):
    wallet = AsyncMock()
    wallet.get_clear_receipts.side_effect = RuntimeError("private error")
    app = create_app(
        policy, None if preview else wallet, tmp_path / "db", preview=preview
    )
    async with TestClient(TestServer(app)) as client:
        page = await (await client.get("/admin")).text()
        assert ("Payments disabled" if preview else "Wallet unavailable") in page
        assert "private error" not in page
        assert 'data-label="Collected">—<' in page


@pytest.mark.asyncio
async def test_shared_credit_has_one_wallet_total(tmp_path):
    from dataclasses import replace

    wallet = AsyncMock()
    wallet.get_clear_receipts.return_value = [receipt]
    wallet.get_clear_balances.return_value = [balance]
    second = replace(policy, route_id="second", price=2)
    app = create_app(
        policy, wallet, tmp_path / "db", routes={policy: "local", second: "hosted"}
    )
    async with TestClient(TestServer(app)) as c:
        page = await (await c.get("/admin")).text()
        assert page.count('data-label="Collected">7<') == 1
        assert page.count('data-label="Spendable">3<') == 1
        assert "local<br>hosted" in page and "1 CMU<br>2 CMU" in page
