"""Opt-in hosted chat. Only server-configured routes may select this provider."""

import logging
import os
import re
from urllib.parse import urlsplit

from aiohttp import ClientSession, ClientTimeout

from . import conversation

# Only these server-defined endpoints may receive the corresponding credentials.
APIS = {
    "openrouter": "https://openrouter.ai/api/v1",
    "numes": "https://api.numes.ai/api/v1",
    "numes-btc": "https://api.numes.ai/api/v1",
}
CHEAPER_MODEL = "cheaperinference://qwen4-35b-a3b"
MUSE_MODEL = "cheaperinference://muse-spark-1.3"
CHEAPER_ENDPOINT = "https://api.cheaperinference.com/v1"
GEMINI_MODEL = "gemini://gemini-3.1-flash-lite"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai"
NAMES = {
    "cheaperinference": "Cheaper Inference",
    "gemini": "Google Gemini",
    "openrouter": "OpenRouter",
    "numes": "Numes",
    "numes-btc": "Numes (BTC)",
    "ollama": "Ollama",
}


class ProviderUnavailable(ValueError):
    """The upstream service rejected the call before inference settlement."""

    reason = "temporarily_unavailable"
    message = "Provider temporarily unavailable. Please try again later."


class ProviderRateLimited(ProviderUnavailable):
    reason = "rate_limited"
    message = "Provider rate limit reached. Wait before retrying or choose another model."


PROVIDER_REASON = "X-Clear402-Provider-Reason"


def check_availability(provider, status, *, server_errors=False):
    """Keep provider bodies, credentials and arbitrary headers out of diagnostics."""
    if status == 429:
        failure = ProviderRateLimited
    elif status == 503 or (server_errors and 500 <= status < 600):
        failure = ProviderUnavailable
    else:
        return
    logging.getLogger(__name__).warning(
        "Provider failure provider=%s status=%d reason=%s", provider, status, failure.reason
    )
    raise failure(failure.message)


def provider_for(model):
    if model in (CHEAPER_MODEL, MUSE_MODEL):
        return "cheaperinference"
    if model == GEMINI_MODEL:
        return "gemini"
    prefix, sep, _ = model.partition("://")
    return prefix if sep and prefix in APIS else "ollama"


def route_model(provider, model):
    if provider == "ollama" and provider_for(model) == "ollama":
        return model
    if (
        isinstance(provider, str)
        and provider in APIS
        and re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+(?::[a-zA-Z0-9_-]+)?", model)
    ):
        return provider + "://" + model
    raise ValueError(
        "Expected ollama, openrouter, numes or numes-btc with a valid model ID"
    )


def settings(provider):
    prefix = "CLEAR402_" + provider.upper().replace("-", "_")
    key = os.getenv(f"{prefix}_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError(f"Configure {prefix}_API_KEY for hosted routes")
    if (
        provider == "numes-btc"
        and key == os.getenv("CLEAR402_NUMES_API_KEY", "").strip()
    ):
        raise ValueError("Configure a separate Numes BTC inference key")
    if provider in ("gemini", "cheaperinference"):
        return {"Authorization": "Bearer " + key}, 8192
    default = "1024" if provider == "numes-btc" else "384"
    limit = int(os.getenv(f"{prefix}_MAX_TOKENS", default))
    if not 1 <= limit <= 8192:
        raise ValueError(f"{prefix}_MAX_TOKENS must be between 1 and 8192")
    return {"Authorization": "Bearer " + key}, limit


async def verify_btc_key(headers):
    """Check the actual billing currency before forwarding any prompt."""
    async with (
        ClientSession(timeout=ClientTimeout(total=10)) as client,
        client.get(
            APIS["numes-btc"] + "/key", headers=headers, allow_redirects=False
        ) as response,
    ):
        check_availability("numes-btc", response.status)
        if response.status != 200:
            raise ValueError("Numes BTC key check failed")
        data = (await response.json())["data"]
        if (
            not isinstance(data, dict)
            or data.get("billing_currency") != "BTC"
            or data.get("disabled") is not False
            or data.get("is_management_key") is not False
        ):
            raise ValueError("Expected an enabled Numes BTC inference key")


MISTRAL_SMALL = "openrouter://mistralai/mistral-small-3.2-24b-instruct"
MISTRAL_CHAT_LIMIT = 4096


async def _completion(model, messages, *, max_tokens=None, mistral_chat=False):
    provider = provider_for(model)
    api = APIS[provider]
    headers, limit = settings(provider)
    if mistral_chat:
        if model != MISTRAL_SMALL or max_tokens is None:
            raise ValueError("Expected a bounded Mistral Small request")
        limit = MISTRAL_CHAT_LIMIT
    if max_tokens is not None:
        if type(max_tokens) is not int or not 1 <= max_tokens <= limit:
            raise ValueError("Invalid metered output limit")
        limit = max_tokens
    if provider == "numes-btc":
        await verify_btc_key(headers)
    async with (
        ClientSession(timeout=ClientTimeout(total=90)) as client,
        client.post(
            api + "/chat/completions",
            headers=headers,
            json={
                "model": model.partition("://")[2],
                "messages": messages,
                "max_tokens": limit,
                "stream": False,
            },
            allow_redirects=False,
        ) as response,
    ):
        check_availability(provider, response.status)
        if response.status != 200:
            raise ValueError(f"{NAMES[provider]} returned HTTP {response.status}")
        return await response.json()


async def metered_btc(model, messages, max_tokens):
    if provider_for(model) != "numes-btc":
        raise ValueError("Expected Numes BTC model")
    return await metered_chat(model, messages, max_tokens)


async def metered_chat(model, messages, max_tokens, *, mistral_chat=False):
    return await _completion(
        model, messages, max_tokens=max_tokens, mistral_chat=mistral_chat
    )


SONAR_PRO = "openrouter://perplexity/sonar-pro"


def sourced_report(body, message, text):
    """Keep citation numbering and URLs in the same recoverable answer as the report."""
    urls = body.get("citations") or message.get("citations")
    if not urls:
        urls = [
            a["url_citation"].get("url")
            for a in message.get("annotations") or []
            if isinstance(a, dict)
            and a.get("type") == "url_citation"
            and isinstance(a.get("url_citation"), dict)
        ]
    if not isinstance(urls, list):
        raise TypeError("Invalid research source list")
    sources = []
    for index, url in enumerate(urls[:32], 1):
        if (
            not isinstance(url, str)
            or len(url) > 2048
            or re.search(r"[\s\\\x00-\x1f]", url)
        ):
            continue
        try:
            parsed = urlsplit(url)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username is not None
            ):
                continue
            if parsed.port not in (None, 443):
                continue
        except ValueError:
            continue
        sources.append(f"[{index}] {url}")
    if not sources:
        raise ValueError("Missing research sources")
    report = text + "\n\nSources\n" + "\n".join(sources)
    if len(report) > 12000:
        raise ValueError("Research report exceeds the saved answer limit")
    return report


async def generate(model, message, history):
    provider = provider_for(model)
    body = await _completion(model, conversation.messages(message, history))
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
            if model == SONAR_PRO:
                return sourced_report(body, choice["message"], text.strip())
            return text.strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    raise ValueError(f"Incomplete {NAMES[provider]} response")
