"""Opaque, authenticated DeepSeek tool-turn context for the dedicated coding pilot."""

import base64
import hashlib
import json
from copy import deepcopy

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import coding

FIELD = "clear402_continuation"
MAX_BYTES = 96 * 1024


def cipher(key):
    secret = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"clear402/deepseek/tool-context/v1",
    ).derive(key)
    return Fernet(base64.urlsafe_b64encode(secret))


def binding(call):
    fn = call["function"]
    raw = json.dumps(
        [call["id"], fn["name"], json.loads(fn["arguments"])], sort_keys=True
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def seal(answer, body, key):
    choice = json.loads(answer)
    if choice["finish_reason"] != "tool_calls":
        return answer
    msg = body["choices"][0]["message"]
    context = msg.get("reasoning_content") or msg.get("reasoning")
    if not isinstance(context, str) or not context or len(context.encode()) > MAX_BYTES:
        return answer
    first = choice["message"]["tool_calls"][0]
    raw = json.dumps(
        [binding(first), context], ensure_ascii=False, separators=(",", ":")
    ).encode()
    first[FIELD] = cipher(key).encrypt(raw).decode()
    # Optional metadata must never prevent settlement of a valid answer.
    try:
        return coding.canonical(choice, max_chars=coding.EXTENDED_CHARS)
    except ValueError:
        return answer


def restore(payload, key):
    """Validate before quoting. Keep the original envelope intact for hashing/retry."""
    result = deepcopy(payload)
    result.pop("clear402_context", None)
    for message in result["messages"]:
        calls = message.get("tool_calls")
        if not calls or FIELD not in calls[0]:
            continue
        first = calls[0]
        envelope = first.pop(FIELD)
        try:
            expected, context = json.loads(cipher(key).decrypt(envelope.encode()))
        except (InvalidToken, ValueError) as exc:
            raise ValueError("Invalid continuation") from exc
        coding.require(binding(first) == expected)
        message["reasoning_content"] = context
    return result
