"""Check the configured model providers from the gateway's own network."""

import argparse
import asyncio

from aiohttp import ClientError, ClientSession, ClientTimeout

from . import generate, hosted, load_routes, ollama_url


async def check_ollama(required):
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


async def check_models(probe=False):
    required = set(load_routes().values())
    groups = {}
    for model in required:
        groups.setdefault(hosted.provider_for(model), set()).add(model)
    for provider, models in groups.items():
        if provider == "ollama":
            await check_ollama(models)
            continue
        headers, _ = hosted.settings(provider)
        name = hosted.NAMES[provider]
        if provider == "numes-btc":
            await hosted.verify_btc_key(headers)
        async with (
            ClientSession(timeout=ClientTimeout(total=10)) as client,
            client.get(
                hosted.APIS[provider] + "/models",
                headers=headers,
                allow_redirects=False,
            ) as response,
        ):
            if response.status != 200:
                raise SystemExit(f"{name} model list returned HTTP {response.status}")
            available = {
                provider + "://" + item["id"]
                for item in (await response.json())["data"]
                if provider != "numes-btc" or item.get("billing_currency") == "BTC"
            }
        missing = models - available
        if missing:
            raise SystemExit(f"Missing {name} models: " + ", ".join(sorted(missing)))
    for model in sorted(required):
        if probe:
            await generate(model, "Reply with OK.")
        print(model, "answered" if probe else "listed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--probe",
        action="store_true",
        help="send one test question per model (hosted requests may incur charges)",
    )
    try:
        asyncio.run(check_models(parser.parse_args().probe))
    except (ClientError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(
            f"Model check failed ({type(exc).__name__}). Check provider access, API key and model IDs."
        ) from None


if __name__ == "__main__":
    main()
