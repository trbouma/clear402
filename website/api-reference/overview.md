---
title: API reference
description: Choose direct payment with a Credit Key or a Prepaid Key for a compatible OpenAI client.
---

# API reference

## Choose an access method

| | Direct payment | Funded Inference Session |
| --- | --- | --- |
| What the client sends | A **Credit Key** (Cashu token) for one purchase | A reusable **Prepaid Key**, also called a Proof-Backed API Key (PBAK) |
| Who holds the change | The client saves the replacement token when change is due | Clear402 keeps the remaining proofs in the session |
| Where to start | [Request a free quote](#quickstart) | [Use a Prepaid Key](#use-a-prepaid-key) |

The operator keeps any upstream provider API key private. See [Concepts and Terminology](../concepts.md) for the difference between spending and recovery authority.

[Get a free quote](#quickstart){ .md-button .md-button--primary }
[Try a paid cURL request](#try-it-with-an-oakgate-token){ .md-button }
[Browse live rates](https://compute.safebox.dev/rates){ .md-button }

Need credits first? The optional [funding gateway](funding.md) lets
a harness collect a Clear Brazil top-up and save the token for later use.

The optional [image generation pilot](images.md) uses a Prepaid Key
funded with Clear Brazil Inference Credits. Check `/info` for availability.

## Base URL

```text
https://compute.safebox.dev/v1
```

Use this base URL with an OpenAI client. Native endpoints such as `/api/terms` use the gateway root, `https://compute.safebox.dev`.

!!! info "OpenAI compatibility"
    Clear402 supports a subset of Chat Completions. Use a coding offer for system instructions and structured tool calls. Check the offer before sending a request.

<a id="use-a-session-api-key"></a>

## Use a Prepaid Key

On a gateway with sessions enabled, [fund a session](../milestone-029.md#choose-a-key) and save the two credentials separately. Configure the client with the base URL above and **only** the Prepaid Key (`sk-…`). Keep the Recovery Key (`rk-…`) out of inference clients, prompts and logs.

1. Call `GET /v1/models` with `Authorization: Bearer <prepaid-key>` to see compatible models. Omit public catalogue selectors.
2. Send the same authorization header to `POST /v1/chat/completions` with the selected model and messages. Omit direct payment headers and route selectors. Clear402 returns the completion and retains any change in the session.
3. Check `GET /v1/session/balance` with either session credential. A 402 for insufficient credits means the session needs funds. Check available and reserved amounts before topping up.
4. Where enabled, either credential can initiate `POST /v1/session/topup`. Only the Recovery Key can reconcile a pending payment through `POST /v1/session/recover` or close and collect the remainder through `POST /v1/session/close`.

An `Idempotency-Key` identifies a request for retries. When supplied, reuse it with the identical request after an interruption. A new purchase needs its own identifier. The Prepaid Key stays the same.

### Retrieve a completed chat answer after a timeout

Send only `{"clear402_lookup":"<binding>"}` to `POST /v1/chat/completions` with the same active Prepaid Key and `Idempotency-Key`. The binding is the lowercase SHA-256 hex digest of the normalized request. For Taskwell’s non-streaming JSON requests, compute it with `hashlib.sha256(json.dumps([payload], sort_keys=True).encode()).hexdigest()` in Python. Include `stream: false`. Other clients must account for server normalization before hashing.

A match returns `binding` and `answer` with HTTP 200. A missing answer returns 404 and a different binding returns 409. Neither proves that the original purchase failed. Keep the original recovery information. This lookup never runs inference, initiates payment or continues a pending settlement.

Successful chat responses carry `X-Clear402-Delivery: completion` for the standard request path (including idempotent retries) or `X-Clear402-Delivery: lookup` for a read-only retrieval. Each successful lookup gets a fresh random `X-Clear402-Lookup-ID`. The `completed_answer_found` log event contains only this reference. It means the gateway found an answer. Only the client can confirm that it saved the answer or distinguish an automatic lookup from a manual one.

### Muse Spark 1.3 with ClearCare

This optional Cheaper Inference offer accepts ClearCare from `https://clear.safebox.dev` (unit `cmu-000f9493cb4bc7f6` and the configured ClearCare keyset). Check the authenticated model list for `cheaperinference://muse-spark-1.3`. A funded ClearCare key can exist even when the offer is offline.

**Use synthetic examples only.** OpenRouter and the upstream provider receive prompts, tool results and any attached image, including embedded metadata. Keep personal health information out of this pilot. Clinical performance has not been evaluated.

Use the usual chat endpoint with a text message or send one image with a question. Replace the placeholder with standard base64 data for a synthetic chart.

```json
{
  "model": "cheaperinference://muse-spark-1.3",
  "messages": [
    {
      "role": "user",
      "content": [
        {"type": "text", "text": "Which day has the highest step count in this sample chart?"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,<base64>"}}
      ]
    }
  ],
  "max_tokens": 400
}
```

The entire conversation can include one static PNG or JPEG, up to 2 MiB decoded and 1,024 pixels on each side. External links and file paths are rejected. Clear402 allows a 3 MiB JSON request and 3,145,728 canonical characters, including the base64 image. Allow 3 MiB at both the chat endpoint and its session proxy. Other models retain their existing application limits. The gateway estimates text conservatively and reserves 8,192 context tokens for an image within the 131,072-token window.

Structured function calls use the usual `tools` array. The client decides whether to execute a tool. Return the assistant call and a matching `role: tool` message with its `tool_call_id` on the next request. Each completed turn is metered separately.

Input, cached input and image input are free. The pilot charges 5,000 ClearCare credits per million output tokens, rounding up per call. The example allows at most two credits. A 4,096-token reply costs 21 credits. The 8,192-token profile allows up to 41 credits per answer. Reported completion tokens include reasoning. Truncated or over-limit responses do not settle. A 1,000-credit tender limit controls how much can be presented for payment.

Operators can enable the Muse Spark row in `rates.example.yaml` with the Cheaper Inference key, durable Clear change journal and matching ClearCare funding backend. This also publishes the direct metered route `metered-cheaperinference-muse-spark-1-3`. Clear402 requests low reasoning effort and zero data retention on every Muse call. Use synthetic examples only. Keep any previous LingSante row with `paused: true` to stop new requests while preserving recovery.

## Discover services

Open [Services](https://compute.safebox.dev/services) for a human-readable guide.
Applications can start with one free request at the gateway root.

```sh
curl -fsS https://compute.safebox.dev/info
```

In `discovery_version` 1, read `services` for enabled operations and `links`
for browser pages and health. Resolve paths against the same gateway origin.
Skip missing services and ignore unknown fields.

| Service key | What to read |
| --- | --- |
| `fixed`, `metered`, `metered-coding` | GET the `catalogue` for models, payment options and rates. Use `post` for inference. |
| `images`, `vectors` | Use the authenticated `catalogue` for PNG or SVG offers and the advertised `post` path for a funded purchase. |
| `decisions`, `briefings`, `collections` | GET the `catalogue` for the packaged service. Collections returns Daily Mix terms directly. |
| `funding` | Follow the local JSON pointer `#/funding_credits`. Check the mint, unit, keyset, limits and supported operations on the individual credit. |
| `chat`, `prepaid`, `checkout`, `payments`, `resources` | Read each method and path in `endpoints`. Only invoke an operation when needed. |

For example, a coding assistant can follow `services["metered-coding"].catalogue`
to compare input and output prices. The count in `offers` includes different
ways to pay for the same model. Always obtain current terms before paying.
The original `routes`, `funding` and `funding_credits` fields retain their existing meanings.

## Endpoints

| Method | Path | What it does |
| --- | --- | --- |
| <span class="api-method">GET</span> | [`/v1/models`](models.md) | Lists models, accepted assets and prices. Free. |
| <span class="api-method">GET</span> | [`/api/terms`](models.md#route-terms) | Returns the selected offer, challenge and limits. Free. |
| <span class="api-method api-post">POST</span> | [`/v1/chat/completions`](chat-completions.md) | Quotes a request or returns one paid answer. |
| <span class="api-method">GET</span> | [`/api/settlement`](../api.md#payment-timing) | Checks a private settlement ticket after an early reply. |

The [World Brief pilot](briefings.md) sells a sourced summary using Clear tokens or OakGate QR.

See the [opt-in decisions pilot](decisions.md) for a structured yes/no assessment paid in Clear credits.

For browser chat, Lightning invoices, OakGate QR checkout and prepaid requests, see the [native HTTP API](../api.md).

## Quickstart

The remaining examples cover **direct payment**. A Cashu token in an SDK’s
API key field still represents one payment. For a reusable credential, follow
[the session instructions](#use-a-prepaid-key).

This example requests a quote for Mistral using Inference Credits from Clear Brazil. It sends no funds and runs no inference. Check the [live catalog](https://compute.safebox.dev/v1/models) for current model and route IDs.

=== "cURL"

    ```bash
    curl -i 'https://compute.safebox.dev/v1/chat/completions?route=inference-mistral' \
      -H 'Content-Type: application/json' \
      -d '{
        "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
        "messages": [{"role": "user", "content": "What is a funded agent?"}]
      }'
    ```

=== "Python"

    ```python
    import httpx

    response = httpx.post(
        "https://compute.safebox.dev/v1/chat/completions",
        params={"route": "inference-mistral"},
        json={
            "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
            "messages": [{"role": "user", "content": "What is a funded agent?"}],
        },
        follow_redirects=False,
    )
    if response.status_code == 402:
        print(response.json()["error"]["message"])
        challenge = response.headers["X-Cashu"]
    else:
        response.raise_for_status()
    ```

**HTTP 402 Payment Required** is the expected response. The `X-Cashu` response header carries a `creqA` payment request. The JSON body describes the price.

```json
{
  "error": {
    "message": "1 CMU required",
    "type": "invalid_request_error",
    "param": null,
    "code": "payment_required"
  }
}
```

## Token formats

Use a standard `cashuB` token or OakGate’s alphanumeric Bech32m
`cashub1` token in the same payment header. Both represent **the same funds**.
The QR version can be uppercase. Mixed case is invalid for Bech32m.
Check for `cashub1` in the gateway’s `/info` capabilities before using it.
Keep tokens out of URLs, logs and prompts.

Responses use `cashuB` by default. To receive Bech32m change, add this
optional header to the usual paid request, keeping the quote and payment
headers in place.

```http
X-Clear-Token-Format: bech32m
```

This changes only the representation of returned tokens. Exact payments
still return no change. The existing 8,192-character payment limit applies
to the entire tender. Use standard Cashu if the longer spelling will not fit.
For recovery, keep the same private key, request body, quote and original
tokens in the same order. Retrying with the default response format can
recover the same change in standard form.

## Authentication and payment

For direct payment, the Credit Key itself carries spendable value. Check the [offer and challenge](models.md#verify-an-offer) before paying. Repeat the same request with **one** of these headers.

=== "OpenAI client"

    ```http
    Authorization: Bearer <cashuB-token>
    ```

=== "Native HTTP"

    ```http
    X-Cashu: <cashuB-token>
    ```

For exact Clear payments, the token must match the quoted price. Larger Clear tokens and all direct Cashu sat payments require the [change headers](chat-completions.md#payment-with-change).

!!! warning "Protect the payment"
    Anyone holding a token can spend it. Keep tokens, change and retry keys out of URLs, logs, browser source and prompts. Use a trusted HTTPS gateway, disable redirects and save the original purchase securely before sending.

## Pay with X-Cashu and get change

Suppose you have a **2-credit token** from OakGate and the answer costs **1 Inference Credit**. Repeat the quickstart request with the token in the `X-Cashu` request header. Clear402 returns the answer and a **new 1-credit token** in the JSON response.

### Paid request

The two `cashuB...` strings below are illustrative and cannot be spent. Use the raw token from OakGate, the current `change.quote` from [route terms](models.md#route-terms) and a fresh private key generated with Python’s `secrets.token_hex(32)`. Save all three before sending.

```http
POST /v1/chat/completions?route=inference-mistral HTTP/1.1
Host: compute.safebox.dev
Content-Type: application/json
X-Cashu: cashuB...TWO_CREDIT_TOKEN
X-Clear402-Change: <change.quote>
Idempotency-Key: <64-lowercase-hex-characters>

{
  "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
  "messages": [{"role": "user", "content": "What is a funded agent?"}]
}
```

Use only one payment header. When sending `X-Cashu`, omit `Authorization`.

## Response format

**HTTP 200 OK** · The answer is in `choices[0].message.content`. For a direct payment with change, save **`payment.change_token`** as the replacement Credit Key. A session completion leaves the change with Clear402.

```json
{
  "id": "chatcmpl-2c4ad3cb5fb548c0a7b0808988bf7eca",
  "object": "chat.completion",
  "created": 1797897600,
  "model": "openrouter://mistralai/mistral-small-3.2-24b-instruct",
  "choices": [{
    "index": 0,
    "message": {"role": "assistant", "content": "A funded agent spends a budget supplied by its sponsor."},
    "finish_reason": "stop"
  }],
  "settlement": "settled",
  "payment": {
    "mint": "https://brazil-mint.safebox.dev",
    "unit": "cmu-008057f10479383f",
    "keyset": "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
    "received": 2,
    "charged": 1,
    "change": 1,
    "change_token": "cashuB...ONE_CREDIT_CHANGE_TOKEN"
  }
}
```

### Redeem the change

Check the mint, unit and keyset against the approved offer. Here, `payment.change` is the **amount** left over. Copy only the **string** in `payment.change_token`, without the JSON quotes. In OakGate, choose **Scan → Paste from clipboard → Review Code**, verify the one credit and mint, then tap **Accept**.

Keep the change private and pass only the answer to the model. If the response is lost, [retry the original purchase](chat-completions.md#response-and-recovery) with the same token, quote, key and request body.

Exact Clear payments omit the `payment` object. If an early reply includes a `ticket` and pending `settlement`, [check the ticket](../api.md#payment-timing).

### Try it with an OakGate token

This example uses **Terminal on macOS** with zsh, cURL and Python 3. It buys one Mistral answer with two Inference Credits and puts the one-credit change on your clipboard.

!!! warning "This spends real credits"
    Use a private Mac. The example saves the payment headers in a private folder on your Mac for retries. The file is unencrypted. Anyone who can read that file or your clipboard may be able to spend the funds.

**1. Prepare the payment.** In OakGate, choose **Send payment → Issue token → Inference Credits** from Clear Brazil. Issue exactly **2 credits** and keep the token page open. Copy the block below into Terminal first. When the prompt appears, tap the QR code in OakGate, paste the raw `cashub1` or `cashuB` token into Terminal and press Return. The token stays hidden.

```zsh
prepare_oakgate_payment() {
  setopt localoptions pipefail
  unset purchase
  local quote token
  quote=$(curl -qfsS 'https://compute.safebox.dev/api/terms?route=inference-mistral' |
    python3 -c '
import json, re, sys
t = json.load(sys.stdin)
c = t.get("change") or {}
if not (t["model"] == "openrouter://mistralai/mistral-small-3.2-24b-instruct"
        and t["mint"] == "https://brazil-mint.safebox.dev"
        and t["unit"] == "cmu-008057f10479383f"
        and t["keyset"] == "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7"
        and t["price"] == 1 and not t["preview"] and not t["paid_stub"]
        and c.get("max_tender", 0) >= 2 and re.fullmatch("[0-9a-f]{64}", c.get("quote", ""))):
    sys.exit("Offer changed. Stop and check the current terms.")
print(c["quote"])') || return 1

  read -rs 'token?Paste the 2-credit cashub1 or cashuB token: ' || return 1
  echo
  [[ $token =~ '^(cashuB[A-Za-z0-9_-]+={0,2}|cashub1[a-z0-9]+|CASHUB1[A-Z0-9]+)$' ]] || { echo 'Check the token format.'; return 1; }
  local key
  key=$(python3 -c 'import secrets; print(secrets.token_hex(32))') || return 1
  purchase=$(mktemp -d "$HOME/.clear402-payment.XXXXXXXX") || return 1
  printf '%s\n' "X-Cashu: $token" "X-Clear402-Change: $quote" \
    "Idempotency-Key: $key" > "$purchase/headers" || return 1
  echo "Ready. Keep this folder for recovery: $purchase"
}
prepare_oakgate_payment
```

**2. Buy one answer.** Run this block in the same Terminal window only after you see **Ready**. The `-H` option reads all three payment headers from the file. The command displays the answer and replaces the clipboard contents with the returned token.

```zsh
curl -qsS --max-time 120 \
  'https://compute.safebox.dev/v1/chat/completions?route=inference-mistral' \
  -H 'Content-Type: application/json' -H "@${purchase:?Prepare the payment first}/headers" \
  -d '{
    "model":"openrouter://mistralai/mistral-small-3.2-24b-instruct",
    "messages":[{"role":"user","content":"Explain Bitcoin in three sentences."}]
  }' | python3 -c '
import json, subprocess, sys
try:
    r = json.load(sys.stdin)
except ValueError:
    sys.exit("No valid reply. Keep the payment folder and retry step 2 only.")
if "error" in r:
    sys.exit(r["error"]["code"])
p = r["payment"]
if (r.get("settlement") != "settled" or p["mint"] != "https://brazil-mint.safebox.dev"
        or p["unit"] != "cmu-008057f10479383f"
        or p["keyset"] != "01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7"
        or (p["received"], p["charged"], p["change"]) != (2, 1, 1)
        or not p["change_token"].startswith("cashuB")):
    sys.exit("Unexpected receipt. Keep the payment folder and check settlement.")
subprocess.run(["pbcopy"], input=p["change_token"].encode(), check=True)
print(r["choices"][0]["message"]["content"])
print("1 Inference Credit copied to the clipboard.")
'
```

**3. Return the change.** In OakGate select **Scan → Paste from clipboard → Review Code**. Verify **1 Inference Credit** from Clear Brazil, then tap **Accept**. After confirming the deposit, remove the private payment folder and clear the clipboard.

!!! tip "If the reply is lost"
    Repeat **step 2 only**, unchanged. In a new Terminal window, first set `purchase` to the saved folder path. A retry returns the same change token. Redeem it only once. If you see a conflict, [check the original purchase](chat-completions.md#response-and-recovery) before spending again.

## Errors and retries

| HTTP | Meaning | Client action |
| --- | --- | --- |
| 400 | Invalid request, selector or payment | Read `error.code` and `error.message`. Check the model, offer and body. |
| 402 | Payment required | Verify the price and mint in the challenge before paying. |
| 404 | Model or endpoint unavailable | Refresh the catalog and check the base URL. |
| 409 | Conflict, stale quote or payment already submitted | Reconcile the original purchase before spending again. |
| 413 | Request too large | Reduce the request body or conversation history. |
| 502 | Model or upstream failure | Check whether payment was attempted. Treat an unclear result as uncertain. |
| 503 or timeout | Outcome uncertain | Recover using the identical purchase. Never send a second token to recover the first. |

## Limits and SDKs

One request buys one answer. The last question can contain up to 500 characters. Metered Mistral Small and Boumster chat allow up to 2,304 characters per question, including prior questions. The 6,000-character history limit and model context limits still apply. The gateway advertises [history and payment limits](models.md#route-terms) per offer. Network rate limits depend on the deployment.

- **[OpenAI Python client](chat-completions.md#exact-clear-payment)** — pay for one answer with an exact-value Clear token.
- **[Clear402 Python Agent SDK](https://github.com/trbouma/clear402/blob/main/sdk/README.md)** — manage a funded budget, payment checks, encrypted recovery and change.
- **[HTTP API and retries](../api.md)** — integrate native chat, prepaid packs or a wallet-assisted checkout.
