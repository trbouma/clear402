"""Check the configured Ollama server from the gateway's own network."""

import argparse
import asyncio

from aiohttp import ClientError, ClientSession, ClientTimeout

from . import generate, load_routes, ollama_url


async def check_models(probe=False):
    required = set(load_routes().values())
    async with (
        ClientSession(timeout=ClientTimeout(total=10)) as client,
        client.get(ollama_url() + "/api/tags", allow_redirects=False) as response,
    ):
        if response.status != 200:
            raise SystemExit(f"Ollama model list returned HTTP {response.status}")
        available = {item["name"] for item in (await response.json())["models"]}
    missing = required - available
    if missing:
        raise SystemExit("Missing Ollama tags: " + ", ".join(sorted(missing)))
    for model in sorted(required):
        if probe:
            await generate(model, "Reply with OK.")
        print(model, "answered" if probe else "listed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--probe", action="store_true", help="send one test question per model"
    )
    try:
        asyncio.run(check_models(parser.parse_args().probe))
    except (ClientError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(
            f"Model check failed ({type(exc).__name__}). Check VPN access, server API and tags."
        ) from None


if __name__ == "__main__":
    main()
