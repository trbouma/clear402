"""Shared ClearCare vision profiles and bounded inline image input."""

import base64
import io
import json

from PIL import Image

from .routes import Policy

MODEL = "openrouter://inclusionai/lingsante-3.1-air-vl"
ROUTE = "metered-openrouter-lingsante-3-1-air-vl"
MUSE_ROUTE = "metered-cheaperinference-muse-spark-1-3"
ROUTES = (ROUTE, MUSE_ROUTE)
CREDIT = Policy(
    "https://clear.safebox.dev",
    "cmu-000f9493cb4bc7f6",
    "0158adaf66b8f8e007cf4056ec66c02ef1acfba8676fb87c274bc545ed95367ba2",
    route_id="clearcare",
    lightning_sats=None,
)
LEGACY_LIMIT = 4096
LIMIT = 8192
CONTEXT = 131072
MAX_BYTES = 2 * 1024 * 1024
# Base64 expands 2 MiB to 2,796,204 bytes. Leave room for JSON and tools.
REQUEST_BYTES = 3 * 1024 * 1024
SIDE = 1024
FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG"}


def validate_parts(parts):
    """One user instruction and one image, in either order. Never fetch a URL."""
    if len(parts) != 2 or not all(isinstance(p, dict) for p in parts):
        raise ValueError
    text, image = parts if parts[0].get("type") == "text" else reversed(parts)
    if (
        set(text) != {"type", "text"}
        or text["type"] != "text"
        or not isinstance(text["text"], str)
        or not text["text"].strip()
        or set(image) != {"type", "image_url"}
        or image["type"] != "image_url"
        or not isinstance(image["image_url"], dict)
        or set(image["image_url"]) != {"url"}
    ):
        raise ValueError
    url = image["image_url"]["url"]
    if not isinstance(url, str) or not url:
        raise ValueError
    prefix, _, encoded = url.partition(",")
    formats = [fmt for mime, fmt in FORMATS.items() if prefix == f"data:{mime};base64"]
    if not formats or len(encoded) > 4 * ((MAX_BYTES + 2) // 3):
        raise ValueError
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > MAX_BYTES or base64.b64encode(raw).decode() != encoded:
        raise ValueError
    try:
        with Image.open(io.BytesIO(raw), formats=formats) as picture:
            if max(picture.size) > SIDE or getattr(picture, "is_animated", False):
                raise ValueError
            picture.verify()
        with Image.open(io.BytesIO(raw), formats=formats) as picture:
            picture.load()
    except (OSError, SyntaxError, Image.DecompressionBombError, OverflowError) as exc:
        raise ValueError from exc


def input_bound(payload, overhead, output_limit):
    # Charge no input. Exclude base64 from the text estimate only, never the
    # request digest. Reserve 8192 prompt tokens for a bounded image.
    messages = []
    allowance = 0
    for msg in payload["messages"]:
        if isinstance(msg.get("content"), list):
            allowance = 8192
            msg = dict(msg, content=[p for p in msg["content"] if p["type"] == "text"])
        messages.append(msg)
    text = json.dumps(
        dict(payload, messages=messages), ensure_ascii=False, separators=(",", ":")
    )
    bound = len(text.encode()) + overhead + allowance
    if bound + output_limit > CONTEXT:
        raise ValueError("LingSante context exceeded")
    return bound
