"""Local pilot client. Never follow redirects with bearer credentials."""

import asyncio
import secrets
from getpass import getpass

from aiohttp import ClientSession

from .routes import load_routes
from .sharing import standard


async def run():
    policy = next(iter(load_routes()))
    url = "http://127.0.0.1:3341/api/paid"
    async with ClientSession(trust_env=False) as session:
        async with session.get(url, allow_redirects=False) as response:
            if (
                response.status != 402
                or response.headers.get("X-Cashu") != policy.challenge()
            ):
                raise SystemExit("Unexpected challenge")
        print(
            f"Price {policy.price} {policy.unit} at {policy.mint}, keyset {policy.keyset}"
        )
        operation = input(
            "Prior retry ID or Enter for new purchase: "
        ).strip() or secrets.token_hex(16)
        print("Retain retry ID", operation)
        token = getpass("Exact-price cashuB or cashub1 token: ").strip()
        try:
            token = standard(token)
            policy.validate(token)
        except (ValueError, TypeError, IndexError, AttributeError):
            raise SystemExit("Token does not match") from None
        async with session.get(
            url,
            headers={"X-Cashu": token, "Idempotency-Key": operation},
            allow_redirects=False,
        ) as response:
            print(response.status, (await response.json())["detail"])


def main():
    asyncio.run(run())
