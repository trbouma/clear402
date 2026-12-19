"""Opt-in hosted chat. Only server-configured routes may select this provider."""

import os
import re

from aiohttp import ClientSession, ClientTimeout

from . import conversation

API = "https://openrouter.ai/api/v1"
# Keep the provider in the existing model identity for receipts, QR and passes.
PREFIX = "openrouter://"


def route_model(provider, model):
    if provider == "ollama" and not model.startswith(PREFIX):
        return model
    if provider == "openrouter" and re.fullmatch(
        r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+(?::[a-zA-Z0-9_-]+)?", model
    ):
        return PREFIX + model
    raise ValueError("Expected ollama or openrouter with a valid model ID")


def settings():
    key = os.getenv("CLEAR402_OPENROUTER_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError("Configure CLEAR402_OPENROUTER_API_KEY for hosted routes")
    limit = int(os.getenv("CLEAR402_OPENROUTER_MAX_TOKENS", "384"))
    if not 1 <= limit <= 8192:
        raise ValueError("CLEAR402_OPENROUTER_MAX_TOKENS must be between 1 and 8192")
    return {"Authorization": "Bearer " + key}, limit


async def generate(model, message, history):
    headers, limit = settings()
    async with (
        ClientSession(timeout=ClientTimeout(total=90)) as client,
        client.post(
            API + "/chat/completions",
            headers=headers,
            json={
                "model": model.removeprefix(PREFIX),
                "messages": conversation.messages(message, history),
                "max_tokens": limit,
                "stream": False,
            },
            allow_redirects=False,
        ) as response,
    ):
        if response.status != 200:
            raise ValueError(f"OpenRouter returned HTTP {response.status}")
        body = await response.json()
    try:
        choice = body["choices"][0]
        text = choice["message"]["content"]
        if (
            not body.get("error")
            and not choice.get("error")
            and choice["finish_reason"] == "stop"
            and isinstance(text, str)
            and text.strip()
        ):
            return text.strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    raise ValueError("Incomplete OpenRouter response")
