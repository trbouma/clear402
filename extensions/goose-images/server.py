"""Local stdio MCP client. Only the configured Clear402 gateway sees the spending key."""

import base64
import hashlib
import hmac
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing
from pathlib import Path
from typing import Annotated

import httpx
from cryptography.fernet import Fernet
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

ORIGIN = "https://compute.safebox.dev"
MODEL = "openrouter://openai/gpt-image-2"
ASSET = {
    "mint": "https://brazil-mint.safebox.dev",
    "unit": "cmu-008057f10479383f",
    "keyset_id": "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
}
CAP = 5000
MAX_BYTES = 6 * 1024 * 1024
HEX = re.compile("[0-9a-f]{64}")
PNG = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\x04\0\0\0\x04\0"
mcp = FastMCP("Clear402 Images", log_level="WARNING")


class Problem(Exception):
    """Only fixed local messages may cross the tool boundary."""


def check(ok):
    if not ok:
        raise Problem("Clear402 response did not pass verification.")


def canonical(value):
    return json.dumps(value, sort_keys=True).encode()


def verify_offer(row):
    tender = row["max_tender"]
    check(type(tender) is int and CAP <= tender <= 100000)
    expected = dict(
        **ASSET,
        model=MODEL,
        provider="openrouter",
        max_tender=tender,
        n=1,
        size="1024x1024",
        quality="low",
        output_format="png",
        response_format="b64_json",
        download_seconds=86400,
        max_prompt_chars=1500,
    )
    if "price" in row:
        expected.update(price=CAP)
    else:
        rate = row["output_per_million"]
        check(type(rate) is int and 0 < rate <= 25000000)
        expected.update(
            pricing="metered-v2",
            input_per_million=0,
            cached_input_per_million=0,
            output_per_million=rate,
            max_charge=CAP,
            denominator=1000000,
            rounding="ceil_total",
        )
    expected["rate_version"] = hashlib.sha256(
        canonical(["session-image-v1", expected])
    ).hexdigest()
    check(canonical(row) == canonical(expected))
    return expected


def verify_result(body, terms, expired):
    r = body["receipt"]
    check(canonical(r["terms"]) == canonical(terms))
    check(
        all(
            type(r[k]) is int for k in ("created", "expires_at", "remaining", "charged")
        )
    )
    check(HEX.fullmatch(r["id"]) and HEX.fullmatch(r["sha256"]))
    check(
        0 < r["created"] <= time.time() + 300
        and r["expires_at"] == r["created"] + 86400
    )
    charge = CAP
    if "price" not in terms:
        usage = r["usage"]
        i, o = usage["prompt_tokens"], usage["completion_tokens"]
        check(
            all(type(n) is int for n in usage.values())
            and 0 <= i <= 1048576
            and 1 <= o <= 1048576
            and i + o == usage["total_tokens"]
        )
        charge = min(CAP, (o * terms["output_per_million"] + 999999) // 1000000)
    else:
        check("usage" not in r)
    limit = 2**31 - 1 if terms["max_tender"] == 100000 else terms["max_tender"]
    check(r["charged"] == charge and 0 <= r["remaining"] <= limit - charge)
    if expired:
        check(
            r["expires_at"] <= time.time() + 300
            and body["error"]["code"] == "image_expired"
        )
        return r, None
    (image,) = body["data"]
    raw = base64.b64decode(image["b64_json"], validate=True)
    check(
        image["media_type"] == "image/png"
        and len(raw) <= MAX_BYTES
        and raw.startswith(PNG)
        and raw.endswith(b"\0\0\0\0IEND\xaeB\x60\x82")
        and hashlib.sha256(raw).hexdigest() == r["sha256"]
    )
    return r, raw


def fetch(client, path, request=None, payload=None):
    args = (
        {}
        if not request
        else {"headers": {"Idempotency-Key": request}, "json": payload}
    )
    with client.stream("POST" if request else "GET", path, **args) as response:
        data = bytearray()
        for block in response.iter_bytes(65536):
            data.extend(block)
            check(len(data) <= (MAX_BYTES * 4 // 3 + 65536 if request else 65536))
        if response.status_code == 401:
            raise Problem("Check the Clear402 Session API Key in Goose.")
        return response.status_code, json.loads(data)


def discover(client):
    status, balance = fetch(client, "/v1/session/balance")
    check(status == 200)
    if any(balance[k] != v for k, v in ASSET.items()):
        raise Problem("This key needs Clear Brazil Inference Credits for GPT Image 2.")
    status, catalogue = fetch(client, "/v1/images/models")
    if status != 200 or catalogue.get("object") != "list" or not catalogue.get("data"):
        raise Problem("No image offer available for this session.")
    (row,) = catalogue["data"]
    terms = verify_offer(row)
    available, reserved = balance["available"], balance["reserved"]
    check(all(type(n) is int and 0 <= n < 2**31 for n in (available, reserved)))
    ready = (
        balance["state"] == "active"
        and not reserved
        and not balance.get("topup_pending")
        and available >= CAP
        and (terms["max_tender"] == 100000 or available <= terms["max_tender"])
    )
    return terms, {
        "model": MODEL,
        "credit": "Inference Credits",
        "available": available,
        "reserved": reserved,
        "maximum_charge": CAP,
        "output_per_million": terms.get("output_per_million"),
        "fixed_price": terms.get("price"),
        "ready": ready,
        "size": terms["size"],
    }


def save_png(folder, rid, raw):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / (rid + ".png")
    with tempfile.NamedTemporaryFile(dir=folder) as tmp:
        tmp.write(raw)
        tmp.flush()
        os.fsync(tmp.fileno())
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            check(
                not path.is_symlink()
                and path.stat().st_size == len(raw)
                and path.read_bytes() == raw
            )
    return str(path)


def open_preview(path):
    """Ask Launch Services to display the saved PNG without inheriting Goose secrets."""
    try:
        result = subprocess.run(
            ["/usr/bin/open", "-b", "com.apple.Preview", path],
            env={"LANG": "en_US.UTF-8"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=8,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def approve(prompt, resume):
    # Pass text on stdin only. No model output enters executable code or argv.
    script = """
    ObjC.import('Foundation');
    const app = Application.currentApplication();
    app.includeStandardAdditions = true;
    const data = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
    const message = ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding));
    const answer = app.displayDialog(message, {
        withTitle: "Clear402 Images", buttons: ["Cancel", "Approve"],
        defaultButton: "Cancel", cancelButton: "Cancel", givingUpAfter: 90
    });
    answer.gaveUp ? "Cancel" : answer.buttonReturned;
    """
    action = "Resume the original" if resume else "Authorize one"
    text = (
        f"{action} GPT Image 2 purchase for up to 5,000 Inference Credits?\n"
        "Clear402 sends this prompt through OpenRouter.\n\n"
        + prompt[:400]
        + ("…" if len(prompt) > 400 else "")
    )
    result = subprocess.run(
        ["/usr/bin/osascript", "-l", "JavaScript", "-e", script],
        input=text,
        text=True,
        capture_output=True,
        timeout=100,
        env={"LANG": "en_US.UTF-8"},
        check=False,
    )
    if result.returncode or result.stdout.strip() != "Approve":
        raise Problem(
            "Approval cancelled or unavailable. No request submitted on this attempt."
        )


def run(client, secret, home, prompt=None, variant=1, recover=None):
    def tag(value):
        return hmac.digest(secret, canonical(value), "sha256")

    cipher = Fernet(base64.urlsafe_b64encode(tag("image-journal-v1")))
    owner = tag("owner").hex()
    root = home / ".clear402-images"
    root.mkdir(mode=0o700, exist_ok=True)
    with closing(sqlite3.connect(root / "requests.sqlite3")) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, owner TEXT, sealed BLOB, state TEXT)"
        )
        pending = [
            row[0]
            for row in db.execute(
                "SELECT id FROM jobs WHERE owner=? AND state='pending'", (owner,)
            )
        ]
        if prompt is None and not recover:
            return dict(discover(client)[1], pending_requests=pending)
        if not recover and (
            not prompt.strip()
            or not prompt.isprintable()
            or len(prompt) > 1500
            or re.search(r"(?:sk|rk)-[0-9a-f]{64}|cashu[ab]", prompt, re.IGNORECASE)
        ):
            raise Problem(
                "Use a single printable prompt of up to 1,500 characters without credentials."
            )
        rid = recover or tag(["goose-image-v1", prompt, variant]).hex()
        row = db.execute(
            "SELECT sealed FROM jobs WHERE id=? AND owner=?", (rid, owner)
        ).fetchone()
        resume = bool(row)
        if not row:
            if recover:
                raise Problem("No matching image request for this key on this Mac.")
            terms, info = discover(client)
            if not info["ready"]:
                raise Problem(
                    "Need 5,000 available Inference Credits and no pending session operation."
                )
            payload = {
                "prompt": prompt,
                "model": MODEL,
                "rate_version": terms["rate_version"],
            }
            approve(prompt, False)
            sealed = cipher.encrypt(canonical([rid, terms, payload]))
            # Commit before sending. Concurrent invocations always use the winning snapshot.
            with db:
                db.execute(
                    "INSERT OR IGNORE INTO jobs VALUES (?,?,?,'pending')",
                    (rid, owner, sealed),
                )
            row = db.execute(
                "SELECT sealed FROM jobs WHERE id=? AND owner=?", (rid, owner)
            ).fetchone()
        saved, terms, payload = json.loads(cipher.decrypt(row[0]))
        check(saved == rid and verify_offer(terms) == terms)
        if resume:
            approve(payload["prompt"], True)
        try:
            status, body = fetch(client, "/v1/images/generations", rid, payload)
            if status not in (200, 410):
                code = body.get("error", {}).get("code")
                if code in (
                    "image_generation_failed",
                    "image_invalid_usage",
                    "image_timeout",
                    "purchase_cancelled",
                    "purchase_not_charged",
                    "stale_image_price",
                ):
                    with db:
                        db.execute(
                            "UPDATE jobs SET state='rejected' WHERE id=? AND state='pending'",
                            (rid,),
                        )
                    return {
                        "request_id": rid,
                        "status": code,
                        "detail": "No image delivered. Check the balance before approving a new variant.",
                    }
                raise ValueError
            receipt, raw = verify_result(body, terms, status == 410)
            path = save_png(home / "Pictures" / "Clear402", rid, raw) if raw else None
            with db:
                db.execute("UPDATE jobs SET state='settled' WHERE id=?", (rid,))
            result = {
                "request_id": rid,
                "status": "saved" if path else "download expired",
                "path": path,
                "charged": receipt["charged"],
                "remaining_at_settlement": receipt["remaining"],
                "credit": "Inference Credits",
                "receipt_id": receipt["id"],
            }
        except Exception:  # noqa: BLE001 - redact provider, key and local storage errors
            return {
                "status": "unconfirmed",
                "request_id": rid,
                "detail": "Do not start another purchase. Use recover_image with this request_id and the same key.",
            }

    # Presentation happens after the settlement transaction and journal have closed.
    if path:
        opened = open_preview(path)
        result["preview"] = "launch requested" if opened else "open manually"
        result["detail"] = (
            (
                "Sent to macOS Preview. "
                if opened
                else "Ask the user to open the saved file manually. "
            )
            + "Report the path as plain text and the charge. Do not call read_image, "
            "inspect or embed the PNG, or retry the purchase."
        )
    return result


def invoke(**kwargs):
    key = os.getenv("CUSTOM_COMPUTE_SAFEBOX_API_KEY", "")
    if not re.fullmatch("sk-[0-9a-f]{64}", key):
        raise ValueError("Connect the existing Clear402 Session API Key in Goose.")
    try:
        with httpx.Client(
            base_url=ORIGIN,
            headers={"Authorization": "Bearer " + key},
            follow_redirects=False,
            trust_env=False,
            timeout=httpx.Timeout(330, connect=8),
        ) as client:
            return run(client, key.encode(), Path.home(), **kwargs)
    except Problem as exc:
        raise ValueError(str(exc)) from None
    except Exception:  # noqa: BLE001 - redact provider, key and local storage errors
        raise ValueError(
            "Image service or private journal unavailable. Check image_offer before continuing."
        ) from None


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def image_offer() -> dict:
    """Check GPT Image 2 pricing, available balance and pending request IDs without spending."""
    return invoke()


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=True, idempotentHint=True
    )
)
def generate_image(
    prompt: Annotated[str, Field(min_length=1, max_length=1500)],
    variant: Annotated[int, Field(ge=1, le=1000000)] = 1,
) -> dict:
    """With explicit user approval spend up to 5,000 Inference Credits for one PNG.
    Opens the saved file in macOS Preview. Report the path as plain text. Do not call read_image or embed the PNG.
    Use variant 1 unless the user approves a new paid variation. Repeat identical arguments for the same purchase."""
    return invoke(prompt=prompt, variant=variant)


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=True, idempotentHint=True
    )
)
def recover_image(request_id: Annotated[str, Field(pattern="^[a-f0-9]{64}$")]) -> dict:
    """Resume only a saved image request. Can complete its original paid purchase. Never change keys or variants.
    Opens the saved file in macOS Preview. Report the path as plain text. Do not call read_image or embed the PNG."""
    return invoke(recover=request_id)


if __name__ == "__main__":
    os.umask(0o077)
    mcp.run(transport="stdio")
