"""Read-only Cashu proof state check against the policy mint."""

from acorn.b_dhke import hash_to_curve
from aiohttp import ClientSession, ClientTimeout


async def unspent(mint, proofs):
    ys = [hash_to_curve(p.secret.encode()).serialize().hex() for p in proofs]
    async with (
        ClientSession(timeout=ClientTimeout(total=8)) as client,
        client.post(
            mint + "/v1/checkstate", json={"Ys": ys}, allow_redirects=False
        ) as response,
    ):
        if response.status != 200:
            raise ValueError("Mint state unavailable")
        rows = (await response.json())["states"]
    if not isinstance(rows, list) or len(rows) != len(ys):
        raise ValueError("Incomplete proof states")
    states = {row["Y"]: row["state"] for row in rows}
    if set(states) != set(ys) or any(
        s not in {"UNSPENT", "SPENT", "PENDING"} for s in states.values()
    ):
        raise ValueError("Unexpected proof states")
    return all(s == "UNSPENT" for s in states.values())
