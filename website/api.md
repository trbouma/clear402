# HTTP API and retries

For OpenAI-compatible clients, start with the [API reference](api-reference/overview.md).
This guide covers native chat, direct Credit Key payments, QR checkout,
prepaid requests and recovery. For a reusable Prepaid Key, see
[funded Inference Sessions](api-reference/overview.md#use-a-prepaid-key).
A retry identifier such as `Idempotency-Key` is separate from a funder’s
[Recovery Key](concepts.md).

## Request a quote

```sh
curl -i http://127.0.0.1:3341/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"How does the payment work?"}'
```

The unpaid response is HTTP 402. Decode the `X-Cashu` header as a `creqA`
payment request. Compare the mint, unit and amount to trusted local settings.
Check the full keyset and model in `GET /api/terms` before paying.

Send the same JSON and route with a single `X-Cashu` header containing
the exact cashuB token and an `Idempotency-Key` of 16–128 letters, digits,
underscores or dashes. Generate a fresh random ID per purchase. Keep both
values private and available until the result is known. Use a client that
disables redirects. The retry header extends the [NUT-24 flow](https://github.com/cashubtc/nuts/blob/main/24.md).

| Endpoint | Purpose |
| --- | --- |
| GET /v1/models | Model IDs and accepted payment offers |
| POST /v1/chat/completions | One OpenAI-compatible text answer paid with Clear credits or optional Cashu sats |
| GET /rates | Public price comparison with links to each active payment choice |
| GET /admin | Public, read-only overview of accepted CMUs, model routes, prices, confirmed receipts and spendable balances |
| GET /health | Local gateway status and version |
| GET /info | Public capabilities and configured routes |
| GET /api/terms | Price, model, identity and challenge |
| POST /api/chat | One question of up to 500 characters |
| GET /api/free | Free connectivity check |
| GET /api/paid | Paid test returning fixed content |

## Pay for Chat Completions with Clear credits

An agent can buy one answer with an exact-value Clear token.
For direct sat payments, see [Cashu sats with change](#cashu-sats-with-change). Clear402 uses
its own provider credentials for hosted models. An agent can pay with a token
supplied by a sponsor and the address of a trusted gateway. No customer
registration is required.

The [Python Agent SDK](milestone-007.md) handles offers, payments, change
and retries for a funded harness. [Install it from source](https://github.com/trbouma/clear402/blob/main/sdk/README.md).

### Choose an offer before spending

1. Call `GET /v1/models` without credentials. Each model appears once.
   Its `clear402` array lists Clear offers and any enabled Cashu sat offers.
   Use the exact model ID, including any provider prefix.
2. Select a named offer with `?route=...` or supply `mint` and `unit` as
   URL-encoded query parameters. You can omit the query if the model has
   only one Clear offer. Sat offers always require explicit selection.
   Clear402 rejects ambiguous or conflicting selections.
3. Post the intended request without a payment. Expect HTTP 402 with a
   `creqA` challenge in `X-Cashu`. Compare its mint, unit and amount with
   the offer and your spending policy. Verify the full keyset and model
   before exporting an exact-price `cashuB` token. Only use a larger token
   with the explicit [payment with change](#payment-with-change) extension.

For example, on a gateway configured for Inference Credits from Clear
Brazil, check that `inference-mistral` offers one request for one credit
of `cmu-008057f10479383f` at `https://brazil-mint.safebox.dev`.

```sh
curl -i 'https://compute.safebox.dev/v1/chat/completions?route=inference-mistral' \
  -H 'Content-Type: application/json' \
  -d '{"model":"openrouter://mistralai/mistral-small-3.2-24b-instruct","messages":[{"role":"user","content":"What is a funded agent?"}]}'
```

### Pay from the OpenAI Python client

Use a dedicated client for one purchase. The SDK puts the payment in
`Authorization: Bearer <cashuB token>`. Set the trusted base URL explicitly.
Keep the token out of logs, chat history and global SDK configuration.
Anyone with a copy may spend it. Keep a private record until settlement.

```python
from getpass import getpass
from openai import OpenAI

token = getpass("Exact-price Cashu token: ").strip()
with OpenAI(base_url="https://compute.safebox.dev/v1",
            api_key=token, max_retries=0) as client:
    answer = client.chat.completions.create(
        model="openrouter://mistralai/mistral-small-3.2-24b-instruct",
        messages=[{"role": "user", "content": "What is a funded agent?"}],
        extra_query={"route": "inference-mistral"},
    )
    print(answer.choices[0].message.content)
```

Raw HTTP clients can instead send the token in `X-Cashu`. Use exactly
one payment header. The gateway passes the conversation to the model,
keeping the payment headers local. Disable redirects and use HTTPS.
Never supply a wallet private key or an upstream provider key.

### Retries and settlement

For exact payments on this endpoint, an omitted `Idempotency-Key` defaults to a digest
of the token. An explicit key follows the same syntax as `/api/chat`.
On a timeout or uncertain outcome, retry with the **same endpoint, offer,
messages, token and key choice**. A successful retry returns the saved
answer and the same completion ID. A new question needs a fresh payment.
Errors use `error.message`. Check the HTTP status before deciding to retry.

When early replies are enabled, the response also includes top-level
`ticket` and `settlement` fields. Keep the ticket private and check
`GET /api/settlement` with `X-Clear402-Ticket`. An answer can arrive while
settlement is still pending.

### Payment with change

An agent can offer a ten-credit token for a one-credit answer and receive
a new token worth nine. Prefer exact payment when possible. The provider
can see the change token until the wallet refreshes it.

**Check the offer.** Read `GET /api/terms?route=inference-mistral` or the
corresponding offer under `GET /v1/models`. A `change` object contains
`max_tender` (the total you may hand over) and `quote` (an opaque value
bound to the configured offer). If it is missing, pay exactly. The HTTP
402 challenge still quotes the service price. Check the trusted mint,
unit, full keyset, model, price and your own spending cap before paying.

**Request change.** Only `POST /v1/chat/completions` supports it. Use one
plain `cashuB` token worth more than the price and at most `max_tender`.
Keep the original token, messages, route, quote and a new private
`secrets.token_hex(32)` retry key in durable, protected storage before
sending. The key must be 64 lowercase hexadecimal characters. Use the
existing SDK example with the larger token and these additional headers.
Here `terms` is the checked offer and `retry_key` is the saved key.

```python
answer = client.chat.completions.create(
    model=terms["model"],
    messages=[{"role": "user", "content": "What is a funded agent?"}],
    extra_query={"route": terms["route_id"]},
    extra_headers={
        "X-Clear402-Change": terms["change"]["quote"],
        "Idempotency-Key": retry_key,
    },
)
payment = answer.payment
```

**Recover the remainder.** A successful response has `settlement: settled`
and a top-level `payment` object with `mint`, `unit`, `keyset`, `received`,
`charged`, `change` and `change_token`. Verify the asset and amounts,
including `received = charged + change`. Save the token securely. Only pass
`choices` to the agent's language model. Use exact payment if your SDK
drops extra fields.

A wallet can swap the change into fresh proofs. In the
[walletless agent test](milestone-006.md), the client instead used
[Mint-Assisted Token Refresh](https://trbouma.github.io/clear/token-refresh/)
at Clear Brazil. This optional mint operation needs its own private retry
key. Once it succeeds, spend only the replacement. The mint sees the new
token and could retain a copy.

A change request always waits for settlement, including on gateways with
early replies. A lost response or HTTP 503 requires an identical retry.
Never replace the token, regenerate the retry key or fall back to exact
payment after an uncertain result. A conflict or stale quote (409)
requires reconciliation before making a new purchase. The gateway
replays the saved answer and original change. A retry after wallet import
can therefore return an already spent token.

**Operator setup.** Leave `CLEAR402_CHANGE_LIMITS` empty to disable the
feature. Set one maximum per route in a comma-separated list and restart.
Use the route ID for a named offer. For an offer without a route ID, use
`default:` followed by its full unit. For example, the setting below enables
two offers when both are configured.

```dotenv
CLEAR402_CHANGE_LIMITS=inference-mistral=1000,default:cmu-00e2540cd47e5c91=1000
```

An unnamed offer must be unique for that unit across mints. The prefix only
applies to configuration. Keep using the model, mint and unit in API requests.
Each limit must exceed its price. Exact payments need no change header.
Finish pending purchases first. Changing a limit changes the quote for
chat, Decisions and World Brief when they share the same offer.
Use a single gateway process and a dedicated receiving wallet. Confirm
one active zero-fee keyset, mint proof-state checks and restore support
before enabling an offer. The gateway checks those conditions on payment.

On first enablement Clear402 adds retry and journal metadata to its
receipt database. Acorn creates an encrypted SQLite journal alongside it
(e.g. `receipts.sqlite3.splits`). Its key depends on both the receiver
secret and the salt in the receipt database. Back up both files consistently
with the service stopped, and protect the receiver key separately. Retain
the same receiver, relay, offer and cap through the recovery window.
A disabled or changed offer cannot serve the original change request.

There is no automatic purge or separate public recovery endpoint. Keep
claims private. If the mint cannot confirm the original swap, the claim
stays pending for review. Never delete the journal to clear a pending
payment. See [the pilot and its trade-offs](milestone-005.md).

### Cashu sats with change

[See the live 77-sat test](milestone-008.md) for a worked example with Gemma 3.

A sponsor can fund an agent with a single sat-denominated `cashuB` token.
The gateway swaps its proofs at `https://mint.safebox.dev` and credits the
service price to its Cash balance. No Lightning invoice is created.
The payer covers the mint input fee and receives a fresh change token.

| Example using three proofs worth 64, 32 and 4 sats | Sats |
| --- | ---: |
| Tender | 100 |
| Answer | 21 |
| Mint input fee at 100 parts per thousand per proof | 1 |
| Spendable face value returned | **78** |

**Selecting an offer.** Look for `unit: "sat"` in a model’s `clear402`
array at `GET /v1/models`. Select the named route explicitly, for example
`GET /api/terms?route=cash-gemma`. The HTTP 402 challenge quotes the
service price. Verify the mint, full keyset, model, price and `change`
fields before sending funds. The fee in sats is
`(input_fee_ppk * proof_count + 999) // 1000` using integer division.
Require it to fit both the advertised `max_fee` and the sponsor’s cap.
The tender must fit `max_tender` and exceed price plus fee.

**Paying.** Use the same Chat Completions JSON and private retry rules
as for Clear change. Send `POST /v1/chat/completions?route=cash-gemma`
with one bearer token, a fresh 64-character lowercase hex `Idempotency-Key`
and `X-Clear402-Change` set to the offer’s `change.quote`. Only plain
proofs from one active sat keyset qualify. The gateway waits for settlement.
Verify `payment.fee` and `received = charged + fee + change`, then validate
the returned `payment.change_token` and save it privately. A subsequent
swap may cost another fee. The gateway can retain a copy of the change.
The [Python SDK](https://github.com/trbouma/clear402/blob/main/sdk/README.md#pay-in-cashu-sats)
supports direct reuse and sponsor recovery of a small remainder.

**Operator setup.** Leave `CLEAR402_CASHU_SATS` empty by default. To enable
a model, pin the active sat keyset and fee rate from the trusted mint’s
`/v1/keysets` and verify NUT-09 restore support. Replace the placeholder
and example rate with the verified values before starting the service.

```dotenv
CLEAR402_CASHU_SATS='{"routes":{"cash-gemma":"gemma3:1b"},"keyset":"REPLACE_WITH_FULL_SAT_KEYSET","input_fee_ppk":100,"max_fee":1,"max_tender":100}'
```

Map each new route ID to an existing exact model ID. The service reuses
the model’s configured `lightning_sats` price. Credit-only models remain
ineligible. This switch works independently of browser Lightning, QR,
prepaid chat and `CLEAR402_CHANGE_LIMITS`. Price, keyset, fee or cap
changes invalidate the quote. Keep the original settings through recovery.

Run one gateway process with a dedicated receiving wallet. Back up
the receipt database and its adjacent encrypted `.cash.splits` journal
together while stopped. Include the Clear `.splits` file if enabled.
Protect the original receiver key separately. A pending payment requires
the original request, retry ID, token and quote. Never start a new purchase
to recover one whose outcome is uncertain.

### Supported subset

The adapter implements [Chat Completions](https://platform.openai.com/docs/api-reference/chat/create)
for one non-streaming text answer. Send alternating plain-text `user` and
`assistant` messages ending with `user`. Each message has exactly `role` and
`content`. The conversation limits below apply. The gateway sets the system
instruction. Optional fields are `stream: false` and `n: 1`. Unsupported
options, including tools, sampling parameters, system messages and images,
are rejected before payment. The gateway charges per request and omits
token usage. Preview and scripted test modes do not register these endpoints.
QR, Lightning and prepaid chat continue to use their existing APIs.

## Select an offer

Read `routes` from `GET /api/terms`. Group entries by the exact `model`
value, including any provider prefix. Show each credit price and, if
present, the model’s `lightning_sats`. Request terms for the chosen entry
before paying. For an entry with `route_id: imagineif-nano`, use
`GET /api/terms?route=imagineif-nano`. Carry that same query through
chat, prepaid and QR creation requests, including retries. Use the
checkout header for QR status and recovery.

With no selector, the first route is the default. Existing `unit` and
URL-encoded `mint` queries still select the original unnamed entry when
additional models share that pair. An ambiguous match without a default,
an unknown ID, duplicate selectors or conflicting mint/unit fields return
400. A query cannot supply an arbitrary provider or model.

Send the quoted `model` in `X-Clear402-Model` on browser chat requests.
Hosted browser requests require it. A stale model header returns 409.
A 402 challenge conveys credit terms. Check the selected model separately
because different models may share a credit price.

## Conversation history

For a follow-up, add an optional `history` array to the JSON body of
`POST /api/chat`, `POST /api/qr` or `POST /api/qr/lightning`. Keep the
usual pricing and model fields for QR orders. For example, a direct token
request could use this body.

```json
{
  "message": "Which country is it in?",
  "history": [
    {"question": "Name a city on the Rideau Canal.", "answer": "Ottawa."}
  ]
}
```

Send complete pairs, oldest first. Each question is limited to 500 characters.
`GET /api/terms` advertises `history_turns` (default 4) and `history_chars`
(6,000 across previous questions and answers). Only the gateway sets the
system instruction and assigns user and assistant roles. History is
client-supplied context and carries no proof of payment.

Omit history or send an empty array to preserve the original retry identity.
On a paid retry keep the same pairs in the same order. A changed history
conflicts with an already bound token or checkout. QR orders save the
original prompt and context together under encryption until completion
or expiry. Checkout status never returns the history. The gateway does
not look up previous chats to supply context.

## Payment timing

Clear402 verifies the route and exact amount, derives each Cashu proof’s
Y locally and sends only those identifiers to the configured mint’s
`/v1/checkstate`. Every proof must be reported UNSPENT. The gateway asks
the model for a complete answer. By default it checks the proofs again
and waits for a matching Acorn receipt before releasing the answer.

For ordinary payments when `/api/terms` reports `early_reply: true`, chat saves the answer and
queues the token in a single database transaction. HTTP 200 returns
`detail`, `ticket` and `settlement`. Only `settled` confirms payment.
Poll `GET /api/settlement` with the ticket in the `X-Clear402-Ticket`
header. Keep the ticket private. A `pending` result means the gateway is
still processing the payment. For `review`, keep the retry ID and contact
the operator. Do not submit another payment. The paid GET still waits for
settlement.

The spent list cannot authenticate or reserve a proof. Invalid or competing
payments may consume model time without producing a sale. Apply rate limits
at the proxy. Protect pending answers like completed answers because both
may contain prompt content.

## Decide whether to retry

| HTTP | Action |
| --- | --- |
| 200 | Read the answer in `detail`. Identical retries return the stored result. |
| 400 | Check the request and route before submitting a token. |
| 402 | Review the quoted price before paying. |
| 409 | Check the existing purchase or wallet receipt before spending again. |
| 502 | If the gateway reports a model failure before payment, keep the token and retry. Treat an unexpected proxy error as uncertain. |
| 503 or timeout | Retry with the identical route, message, token and ID. Reconcile unresolved receipts in Acorn. |

A saved answer lets the same request resume settlement after a restart.
When Acorn already has a receipt ID, the gateway resumes that receipt
directly because its own successful swap may have spent the original proofs.
A crash before saving the answer can require generating it again. Older
unresolved paid requests require operator reconciliation. No automatic
refund is available.

## Optional OakGate QR checkout

When terms include `"qr": true`, the chat can follow the existing HTTP 402
quote with a separate QR checkout. The original `X-Cashu` challenge, paid
endpoints and idempotency keys are unchanged. QR always waits for settlement,
including when early replies are enabled.

Generate a fresh random 16-byte secret per question. Send it as 32 lowercase
hex characters in `X-Clear402-Checkout` on each call. This secret grants access
to the question and answer. Keep it out of URLs, QR codes and logs. The chat
stores it in tab session storage while the order is open.

| Request | Behavior |
| --- | --- |
| `POST /api/qr` | Use the same route query as the quote. Send JSON with the trimmed `message` and the quoted `model`, `price` and `keyset`. A changed quote or conflicting reuse returns 409. |
| `GET /api/qr` | Poll for `state` and `reference`. Add `X-Clear402-Show: 1` to recover the question and active QR after a reload. |
| `POST /api/qr/retry` | Resume a paid order in `retry` after a model connection failure. Other states are unchanged. |

Creation returns a single-use NUT-18 Clear request as a square `matrix` of
binary strings. Render each 1 as black and each 0 as white. Hide the code
when `seconds` reaches zero or the order leaves `waiting`. Scanning alone
does nothing. Clear402 matches the request reference, exact price, mint,
unit and keyset, then checks the Acorn receipt and incoming transaction
history. The order moves through `accepting`, `paid` and `running`. Read
`detail` on `complete`. Polling does not repeat inference.

After a timeout, query the same checkout. After a restart the worker
reconciles the bound receipt or resumes a queued paid question. An interrupted
model call has an uncertain outcome and goes to `review`. For `review` or
`expired` after sending funds, keep the reference and follow the
[operator guidance](deployment.md#oakgate-qr-checkout).

## Optional Lightning payments

When Lightning is enabled globally, a credit-only model omits
`lightning_sats` from its terms and rejects Lightning checkout with HTTP 403
before creating an invoice. This also applies to prepaid purchases.

When terms include `lightning_sats`, send `POST /api/qr/lightning`
with the selected route query and a fresh private `X-Clear402-Checkout`
header as above. For example, send the following JSON for the default model.

```json
{"message":"Write a short haiku","model":"gemma3:1b","sats":21}
```

Use the exact model and sat price from terms. Multiply the sat price by the request count for a pack. The server fixes the amount, mint and
recipient. The response matrix encodes the BOLT11 invoice. Render it with
the same QR rules and use the same status and retry endpoints. Only a
confirmed wallet credit starts inference. Keep using the original payment
method and checkout secret for recovery.

## Prepaid requests

When terms advertise `prepay_max`, buy 2 through that many requests before
submitting a question. Use the same route query throughout. Generate a
random 16-byte secret encoded as 32 lowercase hex characters and send it
in `X-Clear402-Pass`. Anyone with this secret can spend the balance.
The chat keeps it in tab session storage. Keep it out of URLs and logs.

| Request | Behavior |
| --- | --- |
| `GET /api/prepay` | Read `remaining` for this pass, route and model. |
| `POST /api/prepay` | Send `requests`, total `price`, `keyset` and `model`. Without a token this quotes the total via HTTP 402. To pay, include `X-Cashu` and a fresh 32-character lowercase hex `Idempotency-Key`. |
| `POST /api/qr` or `POST /api/qr/lightning` | Use a fresh checkout secret as usual. Replace the question and history with `requests` and multiply the quoted price or sats by that count. Poll the original checkout. On completion fetch the balance. |
| `POST /api/prepay/chat` | Send `message`, `model` and optional `history` with a fresh 32-character lowercase hex `Idempotency-Key`. Returns `detail` and `remaining`. |

For example, a five-request Lightning purchase on the default route uses
`{"requests":5,"model":"gemma3:1b","sats":105}`. Prepayment waits for
settlement even when early replies are enabled. It does not call the model.
A pass is scoped to the route ID when present, mint, unit, keyset, prices and model.

For a lost reply retry with the same ID, question and history. A saved
answer can be retrieved even at zero balance. A conflicting or concurrent
request returns 409. A model failure without a saved answer leaves the
balance unchanged. An empty balance returns 402. Refill or use the normal
single-question endpoint.
