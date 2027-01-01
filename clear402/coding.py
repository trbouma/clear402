"""Optional, non-streaming coding turns. Only the client executes tools."""

import json
import re

from aiohttp import ClientSession, ClientTimeout

from . import hosted, lingsante

NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
CALL_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
MAX_MESSAGES = 128
MAX_TOOLS = 64
MAX_CALLS = 16
MAX_CHARS = 65536
EXTENDED_CHARS = 262144
EXTENDED_BYTES = 384 * 1024
DEFAULT_MAX_TOKENS = 4096
DEEPSEEK_OUTPUT_LIMITS = (1024, 4096, 8192, 16384)
CODING_TIMEOUT_SECONDS = 180


class CodingTimeout(TimeoutError):
    """The coding backend timed out before settlement."""


class OutputLimit(ValueError):
    """The provider explicitly reported a length cutoff."""


class InvalidResponse(ValueError):
    """The provider returned an unusable coding choice."""


def requested(data):
    if not isinstance(data, dict):
        return False
    messages = data.get("messages")
    return "tools" in data or (
        isinstance(messages, list)
        and bool(messages)
        and isinstance(messages[0], dict)
        and messages[0].get("role") in ("system", "developer")
    )


def require(ok):
    if not ok:
        raise ValueError("Invalid coding conversation")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def canonical(data, *, max_chars=MAX_CHARS):
    raw = json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    raw.encode("utf-8")
    require(len(raw) <= max_chars)
    return raw


def tool_names(tools):
    require(isinstance(tools, list) and len(tools) <= MAX_TOOLS)
    names = set()
    for tool in tools:
        require(
            isinstance(tool, dict)
            and set(tool) == {"type", "function"}
            and tool["type"] == "function"
        )
        fn = tool["function"]
        require(
            isinstance(fn, dict)
            and not set(fn) - {"name", "description", "parameters", "strict"}
        )
        name = fn.get("name")
        require(text(name) and NAME.fullmatch(name) and name not in names)
        require(fn.get("description") is None or isinstance(fn["description"], str))
        require(type(fn.get("strict", False)) is bool)
        params = fn.get("parameters")
        require(isinstance(params, dict) and params.get("type") == "object")
        require(isinstance(params.get("properties", {}), dict))
        names.add(name)
    return names


def calls(items, names, seen, *, continuity=False):
    require(isinstance(items, list) and 1 <= len(items) <= MAX_CALLS)
    pending = set()
    for i, item in enumerate(items):
        if (
            continuity
            and i == 0
            and isinstance(item, dict)
            and "clear402_continuation" in item
        ):
            item = item.copy()
            require(text(item.pop("clear402_continuation")))
        require(isinstance(item, dict) and set(item) == {"id", "type", "function"})
        ident, fn = item["id"], item["function"]
        require(text(ident) and CALL_ID.fullmatch(ident) and ident not in seen)
        require(
            item["type"] == "function"
            and isinstance(fn, dict)
            and set(fn) == {"name", "arguments"}
        )
        require(text(fn["name"]) and fn["name"] in names and text(fn["arguments"]))
        args = json.loads(fn["arguments"])
        require(isinstance(args, dict))
        canonical(args)
        seen.add(ident)
        pending.add(ident)
    return pending


def conversation(payload, *, vision=False):
    image_seen = False
    names = tool_names(payload.get("tools", []))
    require(
        "tool_choice" not in payload
        or (names and payload["tool_choice"] in ("auto", "none"))
    )
    messages = payload.get("messages")
    require(isinstance(messages, list) and 1 <= len(messages) <= MAX_MESSAGES)
    pending, seen = set(), set()
    previous = None
    for i, msg in enumerate(messages):
        require(isinstance(msg, dict))
        role, content = msg.get("role"), msg.get("content")
        if pending:
            require(role == "tool" and set(msg) == {"role", "content", "tool_call_id"})
            ident = msg["tool_call_id"]
            require(isinstance(content, str) and text(ident) and ident in pending)
            pending.remove(ident)
        elif role == "assistant" and "tool_calls" in msg:
            require(
                previous in ("user", "tool")
                and not set(msg) - {"role", "content", "tool_calls"}
            )
            require(content is None or isinstance(content, str))
            pending = calls(
                msg["tool_calls"],
                names,
                seen,
                continuity=payload.get("clear402_context") is True,
            )
        else:
            require(set(msg) == {"role", "content"})
            if vision and role == "user" and isinstance(content, list):
                require(not image_seen)
                lingsante.validate_parts(content)
                image_seen = True
            else:
                require(text(content))
            if role in ("system", "developer"):
                require(i == 0)
            elif role != "user":
                require(role == "assistant" and previous in ("user", "tool"))
        previous = role
    require(not pending and previous in ("user", "tool"))
    return names, seen


def parse(data, *, request_limit=8192, extended=False, vision=False):
    if "clear402_context" in data:
        require(extended and data["clear402_context"] is True)
    require(
        not set(data)
        - {
            "clear402_context",
            "model",
            "messages",
            "tools",
            "tool_choice",
            "stream",
            "n",
            "temperature",
            "max_tokens",
            "max_completion_tokens",
        }
    )
    require(text(data.get("model")) and data.get("stream", False) is False)
    require(type(data.get("n", 1)) is int and data.get("n", 1) == 1)
    require(not ("max_tokens" in data and "max_completion_tokens" in data))
    limit = data.get("max_tokens", data.get("max_completion_tokens", 1))
    require(type(limit) is int and 1 <= limit <= request_limit)
    temp = data.get("temperature", 1)
    require(type(temp) in (int, float) and 0 <= temp <= 2)
    conversation(data, vision=vision)
    # Use canonical JSON as the existing journal's message, including the full
    # tool definitions, call IDs, arguments, results and sampling options.
    return (
        data["model"],
        canonical(
            data,
            max_chars=lingsante.REQUEST_BYTES
            if vision
            else EXTENDED_CHARS
            if extended
            else MAX_CHARS,
        ),
        [],
    )


async def generate(
    model,
    payload,
    limit,
    *,
    ollama_base=None,
    btc_coding_limit=None,
    connect_timeout=None,
    total_timeout=None,
):
    provider = hosted.provider_for(model)
    if provider == "ollama":
        require(bool(ollama_base))
        endpoint = ollama_base + "/v1"
        headers = {}
        upstream = model
    else:
        headers, provider_limit = hosted.settings(provider)
        if btc_coding_limit is not None:
            require(
                provider == "numes-btc"
                and (
                    btc_coding_limit == provider_limit
                    or btc_coding_limit in DEEPSEEK_OUTPUT_LIMITS
                )
            )
            provider_limit = btc_coding_limit
        if provider in ("numes", "numes-btc"):
            require(1 <= limit <= provider_limit)
        if provider == "numes-btc":
            await hosted.verify_btc_key(headers)
        if provider == "cheaperinference":
            endpoint = hosted.CHEAPER_ENDPOINT
            require(
                model in (hosted.CHEAPER_MODEL, hosted.MUSE_MODEL)
                and 1 <= limit <= provider_limit
            )
        elif provider == "gemini":
            endpoint = hosted.GEMINI_ENDPOINT
        else:
            endpoint = hosted.APIS[provider]
        upstream = model.partition("://")[2]
    body = dict(payload, model=upstream, stream=False)
    if model == hosted.MUSE_MODEL:
        body.update(zdr=True, reasoning={"effort": "low"})
    requested_limit = body.pop("max_completion_tokens", body.get("max_tokens", limit))
    body["max_tokens"] = min(limit, requested_limit)
    async with (
        ClientSession(
            timeout=ClientTimeout(
                total=CODING_TIMEOUT_SECONDS
                if total_timeout is None
                else total_timeout,
                connect=connect_timeout,
            )
        ) as client,
        client.post(
            endpoint + "/chat/completions",
            headers=headers,
            json=body,
            allow_redirects=False,
        ) as response,
    ):
        if response.status in (408, 504):
            raise CodingTimeout
        hosted.check_availability(
            provider,
            response.status,
            server_errors=provider in ("numes-btc", "gemini", "cheaperinference"),
        )
        require(response.status == 200)
        return await response.json()


def capabilities(max_tokens):
    return {
        "version": 1,
        "tools": True,
        "stream": False,
        "early_reply": False,
        "max_messages": MAX_MESSAGES,
        "max_tools": MAX_TOOLS,
        "max_calls_per_message": MAX_CALLS,
        "max_chars": MAX_CHARS,
        "max_tokens": max_tokens,
        "timeout_seconds": CODING_TIMEOUT_SECONDS,
    }


class Pilot:
    capability = "coding-v1"

    def __init__(self, source, routes, max_tokens=DEFAULT_MAX_TOKENS):
        if (
            not str(max_tokens).isascii()
            or not str(max_tokens).isdigit()
            or not 1 <= int(max_tokens) <= 8192
        ):
            raise ValueError("CLEAR402_CODING_MAX_TOKENS must be between 1 and 8192")
        self.max_tokens = int(max_tokens)
        matches = [p for p in routes if p.route_id == source]
        if len(matches) != 1 or hosted.provider_for(routes[matches[0]]) != "openrouter":
            raise ValueError("CLEAR402_CODING_SOURCE requires a named OpenRouter route")
        self.policy = matches[0]
        self.route = source
        self.model = routes[self.policy]

    def describe(self):
        return capabilities(self.max_tokens)

    async def infer(self, message):
        payload = json.loads(message)
        names, seen = conversation(payload)
        try:
            result = await generate(self.model, payload, self.max_tokens)
        except TimeoutError:
            raise CodingTimeout from None
        try:
            return self.validate_choice(result, payload, names, seen)
        except OutputLimit:
            raise
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
            RecursionError,
        ):
            raise InvalidResponse from None

    @staticmethod
    def validate_choice(result, payload, names, seen):
        require(not result.get("error") and len(result["choices"]) == 1)
        choice = result["choices"][0]
        if choice.get("finish_reason") == "length":
            raise OutputLimit
        msg, finish = choice["message"], choice["finish_reason"]
        require(not choice.get("error") and msg["role"] == "assistant")
        content = msg.get("content")
        clean = {"role": "assistant", "content": content}
        if finish == "tool_calls":
            require(
                payload.get("tool_choice") != "none"
                and (content is None or isinstance(content, str))
            )
            # Some upstream implementations number even non-streamed calls.
            items = msg["tool_calls"]
            require(isinstance(items, list))
            for i, item in enumerate(items):
                require(isinstance(item, dict))
                index = item.pop("index", i)
                require(type(index) is int and index == i)
            calls(items, names, seen)
            clean["tool_calls"] = msg["tool_calls"]
        else:
            require(
                finish == "stop"
                and text(content)
                and msg.get("tool_calls") in (None, [])
            )
        # Persist only the validated choice, never upstream diagnostics or reasoning.
        return canonical({"index": 0, "message": clean, "finish_reason": finish})
