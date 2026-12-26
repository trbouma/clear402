# Chat completions

<span class="api-method api-post">POST</span> `/v1/chat/completions`

Buy one text answer or [coding turn](#coding-conversations) or [request a free quote](overview.md#quickstart) by omitting payment. The gateway uses its own provider credentials. Your token pays for this request only.

## Request

Use `Content-Type: application/json`. Select an [offer](models.md) with `?route=...` or a URL-encoded mint and unit. A model with a single Clear offer can use that offer by default. Explicitly select a route or `unit=sat` for Cashu sats. Duplicate or conflicting selectors fail.

| JSON field | Type | Rules |
| --- | --- | --- |
| `model` | string, required | Exact `id` from `/v1/models`. |
| `messages` | array, required | Alternate `user` and `assistant`, beginning and ending with `user`. Each item contains only `role` and plain-text `content`. |
| `stream` | boolean, optional | Only `false`. |
| `n` | integer, optional | Only `1`. |

Include prior turns in each request. The default is four previous exchanges with up to 6,000 characters of history in total. Check `/api/terms` for the configured limits. Each question must contain 1–500 characters. Keep the JSON body below 96 KiB.

## Coding conversations

This optional pilot uses the same endpoint, payment headers, unpaid HTTP 402 challenge and change recovery as ordinary chat. Select an offer advertising `coding.version = 1`. For example, send this body to `POST /v1/chat/completions?route=inference-mistral` if that offer is enabled.

```json
{
  "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
  "messages": [
    {"role": "system", "content": "Inspect the game before proposing a fix."},
    {"role": "user", "content": "Why does the score increase twice?"}
  ],
  "tools": [{
    "type": "function",
    "function": {
      "name": "read_score",
      "description": "Read the scoring function",
      "parameters": {"type": "object", "properties": {}},
      "strict": false
    }
  }],
  "tool_choice": "auto",
  "stream": false
}
```

A settled response can include this `choices[0]` in place of a final text answer.

```json
{
  "index": 0,
  "finish_reason": "tool_calls",
  "message": {
    "role": "assistant",
    "content": null,
    "tool_calls": [
      {"id": "call_1", "type": "function", "function": {"name": "read_score", "arguments": "{}"}}
    ]
  }
}
```

Save the payment result and any change first. Clear402 checks the function name, call ID and JSON object encoding. The harness must validate arguments against its schema, enforce permissions and record local execution. A recovered response must never trigger a second execution of a completed tool.

For the next turn, keep the same tools and append the returned assistant message followed by one result per call to `messages`. A result looks like this.

```json
{"role": "tool", "tool_call_id": "call_1", "content": "score++; score++;"}
```

**Each new turn is a separate purchase**, including the turn that interprets a tool result. A final text answer has `finish_reason: "stop"`. For a retry, preserve the entire request, original tender, quote and idempotency key where supplied. Changing even a tool definition or result changes the payment binding.

### Pilot limits

- Include a leading `system` or `developer` message or a `tools` array to select coding mode. Use text content only. An assistant requesting tools can omit content or send null. End with a user message or the last outstanding tool result.
- The gateway accepts up to 128 messages, 64 function definitions, 16 calls per assistant message and 65,536 characters of compact JSON within the 96 KiB HTTP body limit. Keep tool names and IDs unique within their respective lists and use a fresh ID for each call across the conversation.
- Use `tool_choice` of `auto` or `none` with declared tools, optional `temperature` from 0 to 2 and either `max_tokens` or `max_completion_tokens` from 1 to 8,192. The gateway uses the lower of the requested limit and the selected offer’s `coding.max_tokens` (default 4,096). This counts generated model tokens. The separate `change.max_tokens` counts payment tokens. Only one complete response is supported. Streaming and early replies are disabled for coding turns.
- Instructions, code and tool results go to the upstream provider. Keep credentials and bearer tokens out of the conversation. The gateway saves the validated answer for payment recovery.

### When a coding response fails

The coding offer advertises `coding.timeout_seconds` (180 seconds).
For the hosted pilot, send `X-Clear402-Coding: 1` on both the unpaid
challenge and the paid POST to `/v1/chat/completions?route=inference-mistral`.
This selects a 240-second proxy read timeout. Goose waits up to 270 seconds.
The header does not authorize payment or enable coding on other routes.

On HTTP 504, check `X-Clear402-Failure` or `error.code`. The value
`coding_timeout` means the inference deadline elapsed or the upstream
returned HTTP 408 or 504. The value `coding_proxy_timeout` means the proxy
timed out waiting for Clear402. A client timeout may leave no HTTP response.
After submission, recover or verify cancellation before using the token again.
An unpaid challenge never sends the token.

For HTTP 502, inspect `error.code` or the matching `X-Clear402-Failure` header.
Only `coding_output_limit` means the provider explicitly reported a length
cutoff. A smaller edit may fit. `coding_invalid_response` means Clear402
could not validate a complete answer or tool call. `provider_unavailable`
indicates temporary provider unavailability. A generic 502 leaves the cause unknown.

Keep the original payment reserved. Recover the same request or use
[verified cancellation](#provider-busy-and-verified-cancellation) before
submitting a revised prompt. Never execute partial tool output.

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

## Multiple tokens, one change token

A device with **75 active credits and 50 reserve credits** can spend them
together on a one-credit answer. If the route allows a tender of 125, the
device receives one new token worth **124 credits**. It can retire both
originals after it verifies and saves the replacement.

Check the selected offer for `change.max_tokens` and `change.max_payment_bytes`.
If either is missing, use the single-token workflow. Send one comma-separated
`X-Cashu` header with the existing change quote and a fresh private retry key.
Keep the chat JSON unchanged. These placeholders are not spendable.

```http
X-Cashu: cashuB...ACTIVE,cashuB...RESERVE
X-Clear402-Change: <change.quote>
Idempotency-Key: <64-lowercase-hex-characters>
```

The same request in Python can build the header with `",".join(tokens)`.
Use a trusted HTTPS endpoint, disable redirects and never log these headers.
Do not repeat the header, use a Bearer list or put tokens in the prompt.

- Send **2–9 tokens** with a combined header value of at most **8,192 bytes**,
  including commas and spaces. The combined Cashu token must also fit 8,192
  bytes. Some proxies enforce smaller limits.
- Every token must match the selected mint, unit (the same CMU for Clear)
  and keyset. Clear402 checks these fields even on duplicate entries.
- Identical tokens count once, including copies with different memos or
  proof order. For example, sending 46, 32 and a copy of the first 46
  still tenders 78. Two independent tokens of the same value both count.
  Conflicting copies or partial proof overlap reject the entire request.
- After deduplication, the payment is limited to 128 proofs and the advertised
  `max_tender`. It must leave positive change after the price and any fees.
- For sats, calculate the fee once across all input proofs. Two tokens with
  six proofs each at 100 parts per thousand cost two sats in total.
- Clear402 validates the whole payment before inference. The response contains
  the same single `payment.change_token` as a one-token purchase. There is no
  separate consolidation call. Exact payments still take one token.

Save the ordered list, request, quote and retry key privately before sending.
If delivery is uncertain, lock **all** inputs and retry the same request in
the same order, including any duplicates. Never retry a subset or spend one of the inputs separately.
After settlement, replace the submitted tokens with the validated change in
one durable update. Leave any unsubmitted reserves alone.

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
    Retry with the same endpoint, route, body, token or ordered token list, quote and retry key. A replay returns the original answer and change, even if that change has already been spent. On HTTP 409, reconcile the existing purchase before attempting another payment.

See [error handling](overview.md#errors-and-retries), the [payment recovery guide](../api.md#payment-with-change) and the [Python Agent SDK](https://github.com/trbouma/clear402/blob/main/sdk/README.md).


## Provider busy and verified cancellation

A hosted model returning HTTP 429 or 503 before settlement results in
HTTP 502 with error code and `X-Clear402-Failure` header
`provider_unavailable`. Keep the token reserved. Retry the identical
purchase later or request cancellation for a single Clear token.
An error alone never releases the token.

Send `POST /v1/payments/cancel` with the original route query, the
original tender in `X-Cashu` and the same private `Idempotency-Key`
(64 lowercase hex characters). Use an empty JSON object.
For an exact payment, omit `X-Clear402-Change`. For an overpayment,
include the original change quote. Both require a Clear route with
change enabled. Multiple tokens and sats are excluded.

The gateway checks for existing receipts, retry bindings and proof claims,
checks that all proofs are unspent at the mint, and durably blocks that
retry key. Verify HTTP 200, `status` equal to `cancelled`, `charged`
equal to zero and the matching `binding` before returning the original
token to the working balance. For the binding, hash the UTF-8 bytes of
the following Python expression with SHA-256 and use lowercase hex.
Both inner digests are also SHA-256 hex over UTF-8 text.

```python
# Exact payment. Use the unit as route when there is no route ID.
json.dumps(["cancel-exact-v1", digest(retry_key), digest(token),
            route, mint, unit, keyset, price])

# Overpayment
json.dumps(["cancel-v1", digest(retry_key), digest(token), change_quote])
```

On a lost cancellation response, repeat the same cancellation. A rejected
or unverifiable response keeps funds reserved. If a purchase already
settled, recover its original answer and change. A late purchase using
a cancelled key returns HTTP 409 with `purchase_cancelled`. Never treat
that error alone as the cancellation receipt.

Back up the receipt database including `cancelled_changes` together with
the split journals. A rollback that loses cancellation records or runs
code that ignores them can permit old retries.
