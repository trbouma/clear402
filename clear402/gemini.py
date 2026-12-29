"""Google tool signatures for OpenAI clients that only echo a tool call ID."""

import base64
import json
import secrets
from copy import deepcopy

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import coding, continuation, hosted

ROUTE = "metered-gemini-3-1-flash-lite"
MODEL = hosted.GEMINI_MODEL
LIMIT = 8192
MAX_CONTEXT_BYTES = 96 * 1024


def cipher(key):
    secret = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"clear402/gemini/tool-context/v1",
    ).derive(key)
    return Fernet(base64.urlsafe_b64encode(secret))


def capture(body, key):
    """Replace provider IDs with opaque handles before validation and settlement."""
    records = []
    choice = body["choices"][0]
    if choice.get("finish_reason") != "tool_calls":
        return records
    calls = choice["message"]["tool_calls"]
    coding.require(isinstance(calls, list) and 0 < len(calls) <= coding.MAX_CALLS)
    box = cipher(key)
    seen = set()
    remaining = MAX_CONTEXT_BYTES
    for index, call in enumerate(calls):
        original = call["id"]
        coding.require(coding.CALL_ID.fullmatch(original) and original not in seen)
        seen.add(original)
        extra = call.pop("extra_content", {})
        signature = extra.get("google", {}).get("thought_signature")
        # Gemini signs the first call in a parallel group.
        coding.require((index > 0 and signature is None) or coding.text(signature))
        remaining -= len((signature or "").encode())
        coding.require(remaining >= 0)
        call["id"] = handle = "g_" + secrets.token_hex(16)
        records.append(
            (
                handle,
                box.encrypt(
                    json.dumps(
                        [continuation.binding(call), original, signature]
                    ).encode()
                ),
            )
        )
    return records


def restore(db, payload, key):
    """Only return stored signatures to Google for the original function and arguments."""
    result = deepcopy(payload)
    result["reasoning_effort"] = "minimal"
    box = cipher(key)
    ids = {}
    remaining = coding.EXTENDED_BYTES
    for msg in result["messages"]:
        if msg["role"] == "developer":
            msg["role"] = "system"
        if msg["role"] == "tool":
            msg["tool_call_id"] = ids[msg["tool_call_id"]]
        for call in msg.get("tool_calls", []):
            handle = call["id"]
            row = db.execute(
                "SELECT sealed FROM gemini_tool_context WHERE handle=?", (handle,)
            ).fetchone()
            coding.require(row is not None)
            binding, original, signature = json.loads(box.decrypt(row[0]))
            coding.require(binding == continuation.binding(call))
            ids[handle] = call["id"] = original
            if signature:
                remaining -= len(signature.encode())
                coding.require(remaining >= 0)
                call["extra_content"] = {"google": {"thought_signature": signature}}
    return result
