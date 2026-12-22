# Chat completions

<span class="api-method api-post">POST</span> `/v1/chat/completions`

Buy one plain-text answer or [request a free quote](overview.md#quickstart) by omitting payment. The gateway uses its own provider credentials. Your token pays for this request only.

## Request

Use `Content-Type: application/json`. Select an [offer](models.md) with `?route=...` or a URL-encoded mint and unit. A model with a single Clear offer can use that offer by default. Explicitly select a route or `unit=sat` for Cashu sats. Duplicate or conflicting selectors fail.

| JSON field | Type | Rules |
| --- | --- | --- |
| `model` | string, required | Exact `id` from `/v1/models`. |
| `messages` | array, required | Alternate `user` and `assistant`, beginning and ending with `user`. Each item contains only `role` and plain-text `content`. |
| `stream` | boolean, optional | Only `false`. |
| `n` | integer, optional | Only `1`. |

Include prior turns in each request. The default is four previous exchanges with up to 6,000 characters of history in total. Check `/api/terms` for the configured limits. Each question must contain 1–500 characters. Keep the JSON body below 96 KiB.

## Exact Clear payment

After [verifying the quote](models.md#verify-an-offer), supply one exact-price `cashuB` token. The OpenAI client puts it in the Bearer header. Raw HTTP clients may use `X-Cashu` instead. Sending both fails.

!!! warning "This example spends a token"
    Install the Python `openai` and `httpx` packages. Keep a private copy of the original token and request for recovery. The example assumes the route still offers one answer for one Inference Credit.

```python
from getpass import getpass

import httpx
from openai import OpenAI

token = getpass("Exact-price Cashu token: ").strip()
with OpenAI(
    base_url="https://compute.safebox.dev/v1",
    api_key=token,
    max_retries=0,
    http_client=httpx.Client(follow_redirects=False),
) as client:
    answer = client.chat.completions.create(
        model="openrouter://mistralai/mistral-small-3.2-24b-instruct",
        messages=[{"role": "user", "content": "What is a funded agent?"}],
        extra_query={"route": "inference-mistral"},
    )
    print(answer.choices[0].message.content)
    ticket = getattr(answer, "ticket", None)
    settlement = getattr(answer, "settlement", None)
```

For an exact payment, Clear402 derives a retry ID from the token when you omit `Idempotency-Key`. An explicit key must contain 16–128 ASCII letters, digits, underscores or hyphens. If you receive a ticket, save it privately and [check settlement](../api.md#payment-timing).

## Payment with change

Send a larger token only when the selected offer advertises `change`. Keep the same JSON body, choose the corresponding route and include all three headers below. Generate a private retry key with `secrets.token_hex(32)` in Python and persist it **before** the first attempt.

```http
X-Cashu: <cashuB-token>
X-Clear402-Change: <change.quote>
Idempotency-Key: <64-lowercase-hex-characters>
```

[Try the cURL example with a token from OakGate](overview.md#try-it-with-an-oakgate-token) or see the [full X-Cashu request and response](overview.md#pay-with-x-cashu-and-get-change) for a two-credit purchase with one credit returned.

| Example offer | Tender | Price | Mint fee | Returned |
| --- | ---: | ---: | ---: | ---: |
| `inference-mistral` · Inference Credits | 10 | 1 | 0 | **9 credits** |
| `cash-gemma` · Gemma 3 (`gemma3:1b`) | 100 | 21 | 1 | **78 sats** |

Both examples assume current terms permit the tender. The sat example uses three proofs at 100 parts per thousand per proof. Compute the fee as `(input_fee_ppk * proof_count + 999) // 1000`. The fee must fit `max_fee` and your own cap.

- **Clear credits** require a tender above `price` and at most `max_tender` for change. Omit the change header when paying exactly.
- **Cashu sats** always require a change quote and a tender above `price + fee` and at most `max_tender`. Use plain proofs from the approved active keyset.

## Response and recovery

The [full response](overview.md#response-format) includes the answer, `settlement` and `payment`. This excerpt shows the ten-credit example above with a non-spendable placeholder for the returned token.

```json
{
  "settlement": "settled",
  "payment": {
    "mint": "https://brazil-mint.safebox.dev",
    "unit": "cmu-008057f10479383f",
    "keyset": "01cce3f3…",
    "received": 10,
    "charged": 1,
    "change": 9,
    "change_token": "cashuB...NINE_CREDIT_CHANGE_TOKEN"
  }
}
```

Verify the asset and `received = charged + change`. For sats, include `payment.fee` on the right. Save the validated change privately before using the answer. A wallet can refresh the change to prevent reuse of a copy retained by the gateway.

!!! danger "Lost response"
    Retry with the same endpoint, route, body, token, quote and retry key. A replay returns the original answer and change, even if that change has already been spent. On HTTP 409, reconcile the existing purchase before attempting another payment.

See [error handling](overview.md#errors-and-retries), the [payment recovery guide](../api.md#payment-with-change) and the [Python Agent SDK](https://github.com/trbouma/clear402/blob/main/sdk/README.md).
