"""Local prompt sizing for Boumster's non-thinking Qwen3 8B session route."""

import gzip
import hashlib
import json
import logging
from functools import cache
from pathlib import Path

TOKENIZER_SHA256 = "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"


@cache
def tokenizer():
    from tokenizers import Tokenizer

    raw = gzip.decompress(
        Path(__file__)
        .with_name("qwen3_data")
        .joinpath("tokenizer.json.gz")
        .read_bytes()
    )
    if hashlib.sha256(raw).hexdigest() != TOKENIZER_SHA256:
        raise ValueError("Unexpected Qwen3 tokenizer")
    return Tokenizer.from_str(raw.decode())


def _json(value):
    # Ollama's Go template serializes functions and arguments as JSON.
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    for ch in "<>&\u2028\u2029":
        text = text.replace(ch, f"\\u{ord(ch):04x}")
    return text


def render(data):
    """Approximate Ollama's /api/show template for sizing only, never dispatch."""
    messages = data["messages"]
    tools = data.get("tools", [])
    last_user = max(
        (i for i, m in enumerate(messages) if m["role"] == "user"), default=-1
    )
    parts = []
    if messages[0]["role"] in ("system", "developer") or tools:
        parts.append("<|im_start|>system\n")
        if messages[0]["role"] in ("system", "developer"):
            parts.append(messages[0]["content"])
        if tools:
            parts.append(
                "\n\n# Tools\n\nYou may call one or more functions to assist with the user query.\n\n"
                "You are provided with function signatures within <tools></tools> XML tags:\n<tools>"
            )
            for tool in tools:
                parts.append(
                    '\n{"type": "function", "function": '
                    + _json(tool["function"])
                    + "}"
                )
            parts.append(
                '\n</tools>\n\nFor each function call, return a json object with function name and arguments within <tool_call></tool_call> XML tags:\n<tool_call>\n{"name": <function-name>, "arguments": <args-json-object>}\n</tool_call>'
            )
        parts.append("<|im_end|>\n")
    for i, message in enumerate(messages):
        role = message["role"]
        content = message.get("content") or ""
        if role == "user":
            parts.append("<|im_start|>user\n" + content)
            if i == last_user:
                parts.append(" /no_think")
        elif role == "assistant":
            parts.append("<|im_start|>assistant\n" + content)
            if message.get("tool_calls"):
                parts.append("<tool_call>\n")
                for call in message["tool_calls"]:
                    fn = call["function"]
                    parts.append(
                        '{"name": "'
                        + fn["name"]
                        + '", "arguments": '
                        + _json(json.loads(fn["arguments"]))
                        + "}\n"
                    )
                parts.append("</tool_call>")
        elif role == "tool":
            parts.append(
                "<|im_start|>user\n<tool_response>\n" + content + "\n</tool_response>"
            )
        else:
            continue
        parts.append("<|im_end|>\n")
    parts.append("<|im_start|>assistant\n<think>\n\n</think>\n\n")
    return "".join(parts)


def count(data):
    return len(tokenizer().encode(render(data), add_special_tokens=False).ids)


def estimate(data):
    try:
        return count(data)
    except Exception:  # noqa: BLE001 - preserve legacy sizing on tokenizer failure
        logging.getLogger(__name__).warning(
            "Qwen3 tokenizer unavailable, using byte limit"
        )
        return None
