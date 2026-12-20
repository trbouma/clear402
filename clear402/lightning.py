"""Model-priced BOLT11 invoices settled into the gateway's dedicated Acorn."""

import asyncio
import re
import time
from contextlib import closing

import bolt11
from aiohttp import ClientSession, ClientTimeout

from . import prepaid
from .routes import DEFAULT_SATS as SATS

MINT = "https://mint.safebox.dev"


def order_amount(row):
    policy, pack = prepaid.unpack(row)
    return policy.lightning_sats * (pack["requests"] if pack else 1)


async def new_invoice(mint, amount=SATS):
    # Acorn's async_deposit polls until paid. Only request the quote here.
    async with (
        ClientSession(timeout=ClientTimeout(total=10)) as client,
        client.post(
            mint + "/v1/mint/quote/bolt11",
            json={"amount": amount, "unit": "sat"},
            allow_redirects=False,
        ) as response,
    ):
        if response.status not in (200, 201):
            raise ValueError("Quote unavailable")
        return await response.json()


def validate(data, amount=SATS):
    code, quote = data["request"], data["quote"]
    if (
        not isinstance(code, str)
        or len(code) > 2048
        or not re.fullmatch(r"[A-Za-z0-9_=-]{1,512}", quote)
        or data.get("state", "UNPAID") != "UNPAID"
        or data.get("paid", False) is not False
        or data.get("unit", "sat") != "sat"
        or data.get("amount", amount) != amount
    ):
        raise ValueError("Invalid quote")
    invoice = bolt11.decode(code)
    expiry = data.get("expiry")
    deadline = (
        invoice.expiry_time if expiry is None else min(invoice.expiry_time, expiry)
    )
    if (
        invoice.currency != "bc"
        or invoice.amount_msat != amount * 1000
        or type(deadline) is not int
        or deadline <= time.time() + 15
    ):
        raise ValueError("Invalid invoice")
    return code, quote, "ln-" + invoice.payment_hash, deadline


class Lightning:
    def __init__(self, checkout, mint):
        self.checkout = checkout
        self.mint = mint
        self.creating = asyncio.Lock()
        with closing(checkout.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS lightning_quotes (
                id TEXT PRIMARY KEY REFERENCES qr_orders(id),
                mint TEXT NOT NULL, quote BLOB NOT NULL, deadline INTEGER NOT NULL
            )""")

    async def collect(self):
        c = self.checkout
        now = int(time.time())
        with closing(c.connect()) as db:
            row = db.execute(
                """SELECT o.*, l.mint,l.quote,l.deadline
                FROM lightning_quotes l JOIN qr_orders o USING(id)
                WHERE o.state IN ('waiting','accepting') AND o.due<=?
                AND l.mint=? ORDER BY o.due,o.created LIMIT 1""",
                (now, self.mint),
            ).fetchone()
            if not row:
                return False
            key = row["id"]
            delay = 3
            attempts = row["attempts"]
            state = row["state"]
            try:
                quote = c.read("quote:" + key, row["quote"])
                status = await c.wallet.get_quote_state(quote, self.mint)
                if (
                    status.quote != quote
                    or status.request.lower() != row["code"].lower()
                ):
                    state = "review"
                elif (
                    status.state.upper() in ("PAID", "ISSUED")
                    or status.paid
                    or state == "accepting"
                ):
                    state = "accepting"
                    with db:
                        db.execute(
                            "UPDATE qr_orders SET state='accepting' WHERE id=?", (key,)
                        )
                    async with c.lock, asyncio.timeout(60):
                        await self.claim(row, quote, status.state.upper() == "ISSUED")
                    state = "paid"
                elif status.state.upper() == "UNPAID" and now >= row["deadline"] + 120:
                    state = "expired"
                elif status.state.upper() != "UNPAID":
                    state = "review"
                elif now > row["created"] + 300:
                    delay = 30
            except Exception:  # noqa: BLE001 - preserve uncertain deposits without exposing quote secrets
                attempts += 1
                delay = min(60, 2 ** min(attempts, 6))
                if (state == "accepting" and attempts >= 5) or now > row[
                    "deadline"
                ] + 3600:
                    state = "review"
            else:
                attempts = 0
            with db:
                db.execute(
                    """UPDATE qr_orders SET state=?,attempts=?,due=?,
                    payload=CASE WHEN ?='expired' THEN NULL ELSE payload END WHERE id=?""",
                    (state, attempts, int(time.time()) + delay, state, key),
                )
            if state == "paid":
                c.wake.set()
            return True

    async def claim(self, row, quote, issued):
        amount = order_amount(row)
        wallet = self.checkout.wallet
        expected = {
            "quote": quote,
            "invoice": row["code"],
            "mint": self.mint,
            "amount": amount,
        }
        marker = f"cashu-mint:{self.mint}:{quote}"
        pending = next(
            (p for p in await wallet.get_pending_deposits() if p["quote"] == quote),
            None,
        )
        if pending is None and not issued:
            pending = await wallet.register_pending_deposit(**expected)
        if pending is not None:
            if any(pending.get(k) != v for k, v in expected.items()):
                raise ValueError("Deposit mismatch")
            result = await wallet.finalize_pending_deposit(quote)
            if result.get("status") != "COMPLETE" or any(
                result.get(k) != v for k, v in expected.items()
            ):
                raise ValueError("Deposit unconfirmed")
        # An ISSUED quote alone cannot identify which wallet received the funds.
        if not any(
            item.get("description_hash") == marker
            and item.get("tx_type") == "C"
            and item.get("amount") == amount
            and item.get("invoice") == row["code"]
            for item in await wallet.get_tx_history()
        ):
            raise ValueError("Missing Lightning credit")
