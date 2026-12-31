"""Native Recraft vectors. Meter the delivered file, never invented model usage."""

import asyncio
import base64
import re

from aiohttp import ClientSession, ClientTimeout
from defusedxml import ElementTree

from . import change, funding, hosted, qwen3

MODEL = "cheaperinference://recraft-v4"
MEDIA = "image/svg+xml"
STYLE = "vector_illustration"
MAX_BYTES = 512 * 1024
SVG = "{http://www.w3.org/2000/svg}"
MANIFEST = "{http://c2pa.org/manifest}manifest"
SCALE = 1_000_000


def terms(limit, window, cap, rate):
    if not cap and not rate:
        return None
    if not (
        re.fullmatch(r"[1-9][0-9]{0,4}", cap)
        and int(cap) <= min(10000, limit)
        and re.fullmatch(r"[1-9][0-9]{0,8}", rate)
    ):
        raise ValueError("Recraft requires an SVG rate and a valid image charge cap")
    hosted.settings("cheaperinference")
    qwen3.tokenizer()  # Fail before accepting orders if the pinned asset is missing.
    offer = dict(
        **funding.TERMS,
        model=MODEL,
        provider="cheaperinference",
        style=STYLE,
        output_format="svg",
        response_format="b64_json",
        n=1,
        pricing="metered-svg-v1",
        max_charge=int(cap),
        output_per_million=int(rate),
        denominator=SCALE,
        rounding="ceil_total",
        max_tender=limit,
        tokenizer="qwen3",
        tokenizer_sha256=qwen3.TOKENIZER_SHA256,
        token_basis="delivered_svg_utf8",
        add_special_tokens=False,
        max_bytes=MAX_BYTES,
        download_seconds=window,
        max_prompt_chars=1500,
    )
    offer["rate_version"] = change.digest("session-image-v1", offer)
    return offer


def charge(offer, usage):
    count = usage["svg_tokens"]
    if type(count) is not int or not 0 < count <= offer["max_bytes"]:
        raise ValueError("Invalid SVG token count")
    return min(
        offer["max_charge"], (count * offer["output_per_million"] + SCALE - 1) // SCALE
    )


def valid_path(data):
    # Require complete coordinate groups for the supported SVG commands.
    arity = {
        "M": 2,
        "L": 2,
        "H": 1,
        "V": 1,
        "C": 6,
        "S": 4,
        "Q": 4,
        "T": 2,
        "A": 7,
        "Z": 0,
    }
    if not data.startswith(("M", "m")):
        return False
    drawing = False
    command = None
    count = 0
    for token in re.findall(
        r"[a-zA-Z]|[-+]?(?:[0-9]+[.]?[0-9]*|[.][0-9]+)(?:[eE][-+]?[0-9]+)?|[^,\s]", data
    ):
        if token.upper() in arity:
            if command and count % arity[command] != 0:
                return False
            if command and not count:
                return False
            command = token.upper()
            if command == "Z":
                command = None
            elif command != "M":
                drawing = True
            count = 0
        elif not command or token.isalpha() or token in ("-", "+", "."):
            return False
        else:
            count += 1
            if command == "M" and count > 2:
                drawing = True
    return drawing and (not command or (count > 0 and count % arity[command] == 0))


def validate(raw):
    # Accept the observed path-only Recraft profile, including inert C2PA
    # provenance. Do not rewrite the signed file or permit active SVG content.
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError
    text = raw.decode("utf-8")
    if (
        not text.lstrip().startswith("<svg")
        or "<?" in text
        or "<!" in text
        or "\x00" in text
    ):
        raise ValueError
    root = ElementTree.fromstring(text, forbid_dtd=True)
    if (
        root.tag != SVG + "svg"
        or (root.text or "").strip()
        or set(root.attrib)
        - {"version", "width", "height", "viewBox", "style", "preserveAspectRatio"}
        or root.get("style", "").replace(" ", "")
        not in ("", "display:block;", "display:block")
        or root.get("width") != "1024"
        or root.get("height") != "1024"
        or not re.fullmatch(
            r"0 0 [1-9][0-9]{0,4} [1-9][0-9]{0,4}", root.get("viewBox", "")
        )
    ):
        raise ValueError
    paths = 0
    for child in root:
        if (child.tail or "").strip() or (child.text or "").strip():
            raise ValueError
        if child.tag == SVG + "metadata":
            (manifest,) = child
            if (
                child.attrib
                or manifest.tag != MANIFEST
                or manifest.attrib
                or len(manifest)
                or (manifest.tail or "").strip()
                or not re.fullmatch(r"[A-Za-z0-9+/=\s]+", manifest.text or "")
            ):
                raise ValueError
            continue
        if (
            child.tag != SVG + "path"
            or len(child)
            or set(child.attrib) - {"d", "fill", "transform", "fill-rule"}
            or child.get("fill-rule", "nonzero") not in ("nonzero", "evenodd")
            or not re.fullmatch(
                r"#[0-9a-fA-F]{6}|rgb\([0-9 ,]+\)", child.get("fill", "#000000")
            )
            or not re.fullmatch(
                r"translate\([-0-9., ]+\)", child.get("transform", "translate(0,0)")
            )
            or not re.fullmatch(
                r"[Mm][0-9., +\-MmLlHhVvCcSsQqTtAaZzEe]+", child.get("d", "")
            )
            or not valid_path(child.get("d", ""))
        ):
            raise ValueError
        paths += 1
    if not paths:
        raise ValueError
    return {
        "svg_tokens": len(qwen3.tokenizer().encode(text, add_special_tokens=False).ids)
    }


async def generate(prompt):
    headers, _ = hosted.settings("cheaperinference")
    payload = {
        "model": MODEL.split("://")[1],
        "prompt": prompt,
        "style": STYLE,
        "n": 1,
        "response_format": "b64_json",
    }
    async with (
        ClientSession(timeout=ClientTimeout(total=150, connect=10)) as client,
        client.post(
            hosted.CHEAPER_ENDPOINT + "/images/generations",
            headers=headers,
            json=payload,
            allow_redirects=False,
        ) as response,
    ):
        if response.status != 200:
            raise ValueError
        body = await funding.read(response.content, MAX_BYTES * 4 // 3 + 65536)
    if (
        body.get("error")
        or body.get("model", payload["model"]) != payload["model"]
        or not isinstance(body.get("data"), list)
    ):
        raise ValueError
    (item,) = body["data"]
    if item.get("media_type", MEDIA) != MEDIA or "url" in item:
        raise ValueError
    raw = base64.b64decode(item["b64_json"], validate=True)
    return raw, await asyncio.to_thread(validate, raw)
