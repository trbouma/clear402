"""Public, read-only summary of configured routes and the receiving wallet."""

import asyncio
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from string import Template

from aiohttp import web


def aggregate(routes, receipts, balances):
    totals = {(p.mint, p.unit, p.keyset): [0, 0, 0] for p in routes}
    seen = set()
    for receipt in receipts:
        keys = receipt.get("keyset_ids") or []
        if receipt.get("status") != "accepted" or len(keys) != 1:
            continue
        row = totals.get((receipt["mint"], receipt["unit"], keys[0]))
        event = receipt["event_id"]
        if row is not None and event and event not in seen:
            seen.add(event)
            row[0] += 1
            row[1] += int(receipt["amount"])
    for balance in balances:
        for key in balance["keysets"]:
            row = totals.get((balance["mint"], balance["unit"], key["keyset"]))
            if row is not None:
                row[2] += int(key["amount"])
    return totals


def split_receipts(database):
    # Acorn posts only the merchant share to proof state and history. Its
    # ordinary receipt list excludes these splits, including after opt-out.
    if not database or str(database) == ":memory:":
        return []
    with closing(sqlite3.connect(database)) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='split_keys'"
        ).fetchone():
            return []
        return [
            {
                "mint": mint,
                "unit": unit,
                "keyset_ids": [keyset],
                "event_id": event,
                "status": "accepted",
                "amount": price,
            }
            for mint, unit, keyset, event, price in db.execute(
                "SELECT mint,unit,keyset,event,price FROM split_keys JOIN purchases USING(operation) "
                "WHERE event IS NOT NULL AND result IS NOT NULL"
            )
        ]


def admin_handler(routes, describe, wallet, wallet_lock, mode, early, *, database=None):
    template = Template(Path(__file__).with_name("admin.html").read_text())
    cache_lock = asyncio.Lock()
    snapshot = None
    updated = ""
    refresh_at = 0
    stale = False

    async def refresh():
        nonlocal snapshot, updated, refresh_at, stale
        async with cache_lock:
            if time.monotonic() < refresh_at:
                return
            try:
                async with asyncio.timeout(12), wallet_lock:
                    receipts = await wallet.get_clear_receipts(
                        status="accepted", include_tokens=False
                    )
                    balances = await wallet.get_clear_balances()
                    snapshot = aggregate(
                        routes, [*receipts, *split_receipts(database)], balances
                    )
                updated = datetime.now(UTC).strftime("%d %b %Y · %H:%M:%S UTC")
                stale = False
            except Exception:  # noqa: BLE001 - never expose wallet errors
                stale = True
            finally:
                refresh_at = time.monotonic() + 30

    async def admin(request):
        if wallet is not None:
            await refresh()
        if wallet is None:
            status = "Preview mode · No receiving wallet connected"
        elif stale:
            status = "Wallet unavailable" + (
                " · Last successful update " + updated if updated else ""
            )
        else:
            status = "Wallet updated " + updated
        rows = []
        groups = {}
        for p in routes:
            groups.setdefault((p.mint, p.unit, p.keyset), []).append(p)
        for offers in groups.values():
            p = offers[0]
            descriptions = [describe(offer) for offer in offers]
            models = "<br>".join(escape(d["model"]) for d in descriptions)
            prices = "<br>".join(
                f"{d['price']:,} CMU"
                + (f" / {d['lightning_sats']:,} sats" if "lightning_sats" in d else "")
                for d in descriptions
            )
            name = escape(descriptions[0]["friendly_name"] or p.unit)
            values = (
                snapshot[(p.mint, p.unit, p.keyset)]
                if snapshot is not None
                else [None] * 3
            )
            cells = "".join(
                f'<td data-label="{label}">{value:,}</td>'
                if value is not None
                else f'<td data-label="{label}">—</td>'
                for label, value in zip(
                    ("Receipts", "Collected", "Spendable"), values, strict=True
                )
            )
            rows.append(f"""<tr><th scope="row"><details><summary>{name}</summary>
                <small>Mint</small><code>{escape(p.mint)}</code>
                <small>Keyset</small><code>{escape(p.keyset)}</code></details>
                <code>{escape(p.unit)}</code></th>
                <td data-label="Model">{models}</td>
                <td data-label="Per request">{prices}</td>{cells}</tr>""")
        timing = (
            "Payments disabled"
            if wallet is None
            else ("Background settlement" if early else "Settlement before reply")
        )
        return web.Response(
            text=template.substitute(
                rows="".join(rows),
                status=status,
                mode=mode,
                timing=timing,
                count=len(rows),
            ),
            content_type="text/html",
            headers={
                "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            },
        )

    return admin
