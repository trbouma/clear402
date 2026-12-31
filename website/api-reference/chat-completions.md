# Chat completions

<span class="api-method api-post">POST</span> `/v1/chat/completions`

This endpoint supports two payment paths.

- **Funded session.** Send the [Prepaid Key](overview.md#use-a-prepaid-key) as a bearer credential without query parameters or direct payment headers. Choose a model from authenticated discovery. The key stays the same across calls. Clear402 keeps change in the session.
- **Direct payment.** [Request a free quote](overview.md#quickstart) by omitting payment, then pay for one answer or [coding turn](#coding-conversations) with a Credit Key.

The request rules, quotes and change examples below describe **direct payment**. Session clients follow the [session guide](../milestone-029.md).

## Request

For fixed or metered payments, use standard `cashuB` or the equivalent
OakGate `cashub1` token. Set `X-Clear-Token-Format: bech32m` for Bech32m
change. This header does not select or authorize a change offer. Keep the
original payment terms. See [token formats](overview.md#token-formats).

Use `Content-Type: application/json`. Select an [offer](models.md) with `?route=...` or a URL-encoded mint and unit. A model with a single Clear offer can use that offer by default. Explicitly select a route or `unit=sat` for Cashu sats. Duplicate or conflicting selectors fail.

| JSON field | Type | Rules |
| --- | --- | --- |
| `model` | string, required | Exact `id` from `/v1/models`. |
| `messages` | array, required | Alternate `user` and `assistant`, beginning and ending with `user`. Each item contains only `role` and plain-text `content`. |
| `stream` | boolean, optional | Only `false`. |
| `n` | integer, optional | Only `1`. |

Include prior turns in each request. The default is four previous exchanges with up to 6,000 characters of history in total. Check `/api/terms` for the configured limits. Each question must contain 1–500 characters. Metered Mistral Small and Boumster chat allow up to 2,304 characters per question, including prior questions. The 6,000-character history limit and model context limits still apply. Keep the JSON body below 96 KiB.

## Metered inference

**019 has separate opt-in text and [coding](#metered-coding-conversations) offers.** For text, check `GET /v1/models?operation=metered`
for a `data` entry with `pricing` equal to `metered-v1` or `metered-v2` and the desired
model and credit identity. Use its exact `route_id` for quoting, paying and
cancelling. The DeepSeek examples below illustrate the protocol for all
[configured metered offers](../deployment.md#metered-rate-sheet). An empty list or absent marker means unavailable.
The regular catalogue and fixed-price route are unchanged.

For [Mistral Small metered chat](../deployment.md#mistral-small-metered-chat-through-openrouter),
use `?route=metered-openrouter-mistral-small` if advertised. The example
rate sheet charges one Inference Credit per output token. With 1,000
credits tendered, a 350-token reply returns 650 in change. Verify the
published rates and quote before each purchase. Include previous user
and assistant messages in order for a follow-up, ending with a new user
message. Each follow-up needs its own quote and retry key.

Request a quote without a token or retry key on an enabled gateway.

```http
POST /v1/chat/completions?route=metered-numes-deepseek-1017
Content-Type: application/json

{
  "model": "numes-btc://deepseek/deepseek-v4.1-flash-1017",
  "messages": [{"role":"user","content":"Explain the difference between input and output tokens."}],
  "max_charge": 10
}
```

The HTTP 402 JSON body contains an opaque `quote` and `terms`. The
`X-Cashu` challenge amount is the **authorized ceiling** in whole Inference
Credits. Read the terms before paying. Check the asset identity, model,
rates per million, `rate_version`, `max_tender`, `max_charge`, `input_bound`,
`max_tokens` and `expires_at` (Unix seconds). The quote lasts five minutes.
When an offer includes `max_charge_limit`, keep `max_charge` at or
below that limit even if `max_tender` is larger. The DeepSeek coding pilot
can take a 100,000-credit token with a maximum charge of 10,000 per call.
The input bound includes system text, messages and history. The gateway
reduces the output limit to fit the ceiling or refuses an unaffordable call.

Save the original request and the following private headers before
repeating the POST. Use a fresh random 32-byte key encoded as lowercase hex.

```http
X-Cashu: <one cashuB token covering max_charge within max_tender>
Idempotency-Key: <64 lowercase hex digits>
X-Clear402-Metered: <quote from the HTTP 402 body>
```

Use only these payment headers. The text route does not accept token lists,
Bearer authorization, fixed change quotes, tools or streaming. The gateway
receives the entire token. Send a smaller token to limit exposure.

A successful response adds `usage`, the saved terms in `metering`,
`settlement: settled` and `payment` to the chat completion. Verify the
returned terms against the quote. Compute the charge using integer arithmetic.

```text
# For metered-v1 use cached = 0 and cached_rate = 0.
# For metered-v2 use the receipt fields below.
cached = usage.prompt_tokens_details.cached_tokens
cached_rate = metering.cached_input_per_million
weighted = (usage.prompt_tokens - cached) * metering.input_per_million
         + cached * cached_rate
         + usage.completion_tokens * metering.output_per_million
charge = (weighted + 999999) // 1000000
```

In pass-through mode apply `charge = min(charge, metering.max_charge)`
after rounding. For `metered-v2`, verify that the cached count is an
integer between zero and the full prompt count. Clear402 treats a missing
provider cache count as zero and rejects malformed counts before settlement.
Only cache reads qualify. A prompt with 9,000 cached and 1,000 uncached
tokens plus 500 output tokens costs **3,900 credits** at these example rates.

```yaml
input_per_million: 1000000
cached_input_per_million: 100000
output_per_million: 4000000
```

Require `charge == payment.charged`, `charge <= max_charge` and
`payment.received == charge + payment.change`. Save and validate
`payment.change_token` when change is positive. Exact payment omits it.
See the [live OakGate receipt](../milestone-019.md) for a four-credit cap, two-credit charge and eight credits in change.

If a response is lost, keep the funds reserved and repeat the same request
and headers. Saved purchases can resume after quote expiry or repricing.
Before a valid answer is saved, a retry may contact the provider again.
A 502, 503 or timeout alone never proves that a token is reusable. To
abandon a failed attempt, POST the same three headers without a body to
`/v1/payments/cancel?route=metered-numes-deepseek-1017`. Only a verified
zero-charge cancellation with the matching binding releases the reservation.
The binding is SHA-256 of Python's default `json.dumps` serialization of
`["cancel-metered-v1", sha256_hex(key), sha256_hex(token), quote]` as UTF-8.
A saved purchase must be recovered instead.

### Metered coding conversations

Check `GET /v1/models?operation=metered-coding`. Require a matching
`data[]` offer with supported pricing (`metered-v1` or `metered-v2`), `coding.version: 1` and
`coding.tools: true`. An empty list means no new coding quotes.
Use the metered headers and receipt checks above for each turn.

```http
POST /v1/chat/completions?route=metered-numes-deepseek-1017-coding
Content-Type: application/json

{
  "model": "numes-btc://deepseek/deepseek-v4.1-flash-1017",
  "max_charge": 5,
  "max_tokens": 512,
  "messages": [
    {"role":"system","content":"Inspect the scoring function before suggesting changes."},
    {"role":"user","content":"Why does the score increase twice?"}
  ],
  "tools": [{"type":"function","function":{
    "name":"read_score","description":"Read the scoring function",
    "parameters":{"type":"object","properties":{}}
  }}]
}
```

The example uses the original rates. For the [100× coding experiment](../deployment.md#whole-credit-coding-experiment),
inspect the advertised rates and tender limit first. The same example can
use a 300-credit ceiling at 100× if you approve that amount. Verify that
the funding gateway can refresh the expected change before paying.

The quote covers the whole conversation, including tool definitions and
previous results. Check the offered output limit before paying. A large
history can reduce it or cause `unsupported_budget` before payment.

A `tool_calls` finish is a completed, billable turn. Verify settlement and
save change first. The harness checks arguments and permissions before
running any tool locally. Append the returned assistant message and one
`tool` result per call with its matching `tool_call_id`. Request a fresh
quote and use a new `Idempotency-Key` for the next turn. Stop at the assignment
budget. Clear402 never executes tools.

For an interrupted turn, retry the original payment unchanged or use
`/v1/payments/cancel?route=metered-numes-deepseek-1017-coding` with
the cancellation procedure above. A timeout or malformed provider reply
does not release funds.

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
- By default the gateway accepts up to 128 messages, 64 function definitions, 16 calls per assistant message and 65,536 characters of compact JSON within the 96 KiB HTTP body limit. Keep tool names and IDs unique within their respective lists and use a fresh ID for each call across the conversation.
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

For both fixed-price and metered coding requests, Clear402 reports the
failure in `X-Clear402-Failure` and the JSON field `error.code`. Goose uses
the header first and checks the JSON code if the header is missing.
It displays only recognized codes that match the HTTP status.

For HTTP 502, check which failure Clear402 reported.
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

## Pass-through coding

For an enabled DeepSeek or Qwen coding pilot, send the following header
on both the unpaid quote and the paid request, including retries.

```http
X-Clear402-Metering: pass-through
```

Use the same model, messages, tools, `max_charge` and payment headers as
for conservative coding. Check that the signed terms include
`metering_mode: pass-through` and omit `input_bound`. A missing or
different mode means the client must stop before sending a token.

Clear402 skips the input cost estimate. The output allowance is the
lower of the client’s requested limit and the advertised coding limit.
Each dedicated coding route accepts either output parameter up to 16,384.
At the one-credit rate, 16,384 output tokens alone exceed the 10,000-credit
per-call ceiling. Only pass-through can quote the full output in that case.
The operator covers any excess. The separate 65,536-character validation
limit still applies to the response, including serialized tool calls.
Message, tool, payload and timeout limits still apply. Clear402 validates
the provider’s actual usage and computes the rounded charge as usual,
then charges the smaller of that amount and `max_charge`. The response
preserves actual token counts even when the operator absorbs excess cost.

With a ceiling of 10,000 credits and a rate of one credit per token,
9,800 input and 2,000 output tokens cost the buyer 10,000 credits.
An 80,000-credit tender returns 70,000. A lower ceiling remains binding.
A failed request still requires recovery or verified cancellation.

### Qwen3 Coder 480B

Select `openrouter://qwen/qwen3-coder` from the metered coding catalog.
Use `route=metered-openrouter-qwen3-coder` on both
`/v1/chat/completions` and `/v1/payments/cancel`. Preserve that route,
the exact request, mode, original quote and retry key for recovery.
The original `metered-v1` rate is one Inference Credit per reported input
or output token, including cached input. For `metered-v2`, use the three
rates in the signed quote. The gateway accepts up to 262,144 compact request
characters within 384 KiB. Omit DeepSeek's `clear402_context` field.
Check the unpaid quote before sending funds. Pass-through is optional.

### Optional DeepSeek tool continuity

When the metered coding offer advertises `coding.sealed_tool_context`,
a pass-through client can set `clear402_context` to `true` in the JSON
body. Include it in both the quote and the identical paid request.
The larger conversation allowance is 262,144 compact JSON characters
within a 384 KiB request. The 128-message limit still applies.

Preserve the returned assistant message, including the opaque
`clear402_continuation` on its first tool call, alongside the tool result.
Keep this field out of tool arguments and logs. Clear402 binds it to the
call ID, name and arguments and restores the provider context for the next
inference. Clients cannot supply raw reasoning. A completed text answer,
missing reasoning or more than 96 KiB of reasoning yields no continuation.
The 65,536-character response limit applies before encrypted metadata.

On failed DeepSeek or Qwen coding turns, inspect `X-Clear402-Failure` and the
optional headers `X-Clear402-Coding-Limit`, `X-Clear402-Coding-Input`,
`X-Clear402-Coding-Output` and `X-Clear402-Coding-Finish`. The limit is
the effective output allowance. Token counts come from the provider when
available. These diagnostics never authorize release of reserved funds.
Recover the original payment or request verified cancellation.
