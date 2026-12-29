"""Token representation at the HTTP boundary, outside settlement and journals."""

import json

from acorn.token_codec import bech32m_to_cashub, cashub_to_bech32m
from aiohttp import web

from .change import MAX_PAYMENT_BYTES, MAX_TOKENS

FORMAT = "X-Clear-Token-Format"
PAYMENTS = {
    "/api/paid",
    "/api/chat",
    "/api/prepay",
    "/v1/payments/cancel",
    "/v1/chat/completions",
    "/v1/decisions",
    "/v1/briefings",
    "/v1/collections",
}
FUNDING = {"/v1/funding/refresh", "/v1/funding/split", "/v1/funding/claim", "/v1/session/close"}


def standard(value):
    """Keep legacy strings byte-for-byte, including their original padding."""
    if isinstance(value, str) and value.startswith(("cashub1", "CASHUB1")):
        if len(value) > MAX_PAYMENT_BYTES or value != value.strip():
            raise ValueError("Invalid sharing token")
        return bech32m_to_cashub(value)
    return value


def normalize_headers(request):
    # Do not collapse duplicate credentials or change the existing Bearer policy.
    headers = request.headers.copy()
    tokens = headers.getall("X-Cashu", [])
    auth = headers.getall("Authorization", [])
    if len(tokens) == 1 and not auth:
        value = tokens[0]
        if len(value) <= MAX_PAYMENT_BYTES:
            parts = value.split(",")
            if len(parts) <= MAX_TOKENS and any(
                p.strip(" \t").startswith(("cashub1", "CASHUB1")) for p in parts
            ):
                if len(parts) > 1:
                    parts = [p.strip(" \t") for p in parts]
                headers["X-Cashu"] = ",".join(standard(p) for p in parts)
                return request.clone(headers=headers)
    elif len(auth) == 1 and not tokens:
        scheme, _, value = auth[0].partition(" ")
        if scheme.lower() == "bearer" and value.startswith(("cashub1", "CASHUB1")):
            headers["Authorization"] = scheme + " " + standard(value)
            return request.clone(headers=headers)
    return request


@web.middleware
async def token_format(request, handler):
    path = request.path
    if path not in PAYMENTS and path not in FUNDING:
        return await handler(request)
    formats = request.headers.getall(FORMAT, [])
    if formats not in ([], ["cashuB"], ["bech32m"]):
        return web.json_response({"error": "invalid_token_format"}, status=400)
    if path in PAYMENTS:
        try:
            request = normalize_headers(request)
        except ValueError:
            return web.json_response({"error": "invalid_token"}, status=400)
    response = await handler(request)
    if formats != ["bech32m"] or response.status != 200:
        return response
    # Only convert known outbound token fields. Never traverse model output.
    try:
        result = json.loads(response.body)
        if path == "/v1/session/close" and result.get("refund") == 0:
            return response
        if path in FUNDING:
            legs = (
                [result] if "token" in result else [result["payment"], result["change"]]
            )
            for leg in legs:
                leg["token"] = cashub_to_bech32m(leg["token"])
        else:
            payment = result.get("payment")
            if not isinstance(payment, dict) or not payment.get("change_token"):
                return response
            payment["change_token"] = cashub_to_bech32m(payment["change_token"])
        response.body = json.dumps(result).encode()
        return response
    except (ValueError, TypeError, KeyError, AttributeError):
        # Settlement might already be durable. Never suggest another purchase.
        return web.json_response({"error": "retry_same_request"}, status=503)
