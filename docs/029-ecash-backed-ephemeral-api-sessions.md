# 029 — Ecash-Backed Ephemeral API Sessions

**Live with unmodified Goose Desktop over public HTTPS. Sessions remain disabled by default on new installations.**

[Visitor overview](../website/milestone-029.md) · [Credit Keys](025-credit-keys-and-prepaid-intelligence.md) · [Funding Gateway](016-clear402-funding-gateway.md) · [Model discovery](026-automatic-model-and-rate-discovery.md) · [Self-hosted inference](027-self-hosted-prepaid-intelligence.md)

Can someone give a coding assistant a prepaid allowance by filling in
the two settings it already understands, a base URL and an API key?
Our [Goose integration](018-funded-software-development.md) showed how
a modified client can pay with ecash. In the session pilot, Clear402 holds the change
between purchases. An unmodified client can use its existing OpenAI
provider while the funder retains the right to close the session.

## Live test · Goose Desktop over public HTTPS

The operator confirmed that an unmodified Goose Desktop client received
a model response using a Session API Key from the
[public Sessions page](https://compute.safebox.dev/sessions). The client
connected directly to Clear402 over HTTPS without an SSH tunnel, a
Clear402 plugin or the operator’s OpenRouter credentials.

To reproduce the setup, fund a public session and add a custom provider
in Goose Desktop using the settings shown on the Sessions page.

| Goose Desktop setting | Value |
| --- | --- |
| Provider type | OpenAI Compatible |
| API URL | `https://compute.safebox.dev/v1` |
| Additional base path | Leave blank |
| Model | `openrouter://qwen/qwen3-coder` |
| API key | Session API Key (`sk-…`) |
| Streaming | Enabled |

Goose sends the same bearer credential on each request. Clear402
settles each purchase and retains the change for the next call. Keep
the Recovery Key (`rk-…`) outside Goose so the funder can close the
session and collect the balance.

This test confirmed that the desktop setup works. The call counts,
charges and refunds below come from separate private Goose CLI trials.
We did not measure the Desktop session’s spending.

## Private Goose CLI round trip · 29 December 2026

The private Beelink deployment used a separate receiving wallet and
journal. A loopback listener and SSH tunnel kept the pilot off the public
endpoint. We limited the test to two completion requests, including any
background work. That limit belonged to the test setup.

1. The Sessions page generated separate spending and recovery credentials.
   We saved both in macOS Keychain. OakGate paid the QR request for **100
   Clear Brazil Inference Credits** (`cmu-008057f10479383f`). The mint
   recorded the request via `wss://spurline.safebox.dev` as `CLAIMED`.
   Clear402 showed 100 available and zero reserved.
2. The official, unmodified **Goose CLI 1.64.0** used its built-in
   `openai` provider, the private base URL and only the Session API Key.
   Authenticated `GET /v1/models` returned `openrouter://qwen/qwen3-coder`.
   We asked for 17 × 23 in digits without tools. Goose returned **391**.
3. One prompt generated two `POST /v1/chat/completions` requests. Both
   returned HTTP 200 with buffered `text/event-stream` responses. The
   metered receipts show one credit per output token and free input.

| Qwen3 Coder via OpenRouter | Input tokens | Cached input | Output tokens | Credits charged | Credits left |
| --- | ---: | ---: | ---: | ---: | ---: |
| First call | 419 | 0 | 3 | 3 | 97 |
| Second call | 768 | 0 | 4 | 4 | 93 |
| **Total** | **1,187** | **0** | **7** | **7** | **93** |

The Recovery Key closed the idle session with **93 credits refunded**
and zero available or reserved. Repeating the close returned the identical
Bech32m Credit Key. The former Session API Key then received HTTP 401
from model discovery.

OakGate accepted the refund once. We matched the exact token to the
paying wallet’s accepted receipt and all five refund proofs to Clear
Brazil’s spent records. The mint signed five replacement proofs worth
93 credits. **100 funded = 7 charged + 93 returned**, with no mint fee.

This verifies live funding, discovery, metered settlement, buffered
streaming, closure and repeatable refund retrieval. Tool execution and
interrupted-payment scenarios remain separate synthetic tests. The pilot
does not implement automatic expiry.

## Private Goose CLI top-up

Later on 29 December 2026, the first session was already closed.
We funded a fresh session on the private Beelink pilot to test whether an assistant could keep using
its original key after someone added funds. We verified the official
Goose CLI 1.64.0 binary against the release archive and used its built-in
OpenAI provider. Both runs used the same Session API Key and Clear402
session ID. Only the funder held the Recovery Key.

### Funding and balance inspection

1. OakGate scanned the first QR and paid 100 Clear Brazil Inference
   Credits. Both keys returned the same balance from
   `GET /v1/session/balance` for `cmu-008057f10479383f`.
2. Goose answered **12 × 13 = 156**. Its two calls cost 12 credits.
   Opening the Sessions page with only the Session API Key showed
   88 available, the mint and credit unit. Withdrawal controls were hidden.
3. We requested another 100 credits using **Top up with OakGate**.
   While the second QR was outstanding, the page showed zero available
   and 88 reserved. Clear Brazil marked both distinct payment requests
   `CLAIMED` via `wss://spurline.safebox.dev`. The Funding Gateway
   recorded 100 newly funded and 188 consolidated. Both credentials
   then showed **188 available and zero reserved**.
4. Goose answered **14 × 15 = 210** with the same spending key. Two
   more calls cost seven credits, leaving 181 for withdrawal.

### Settlement and refund

All four Qwen3 Coder requests through OpenRouter returned HTTP 200 with
buffered streaming responses. Clear402 charged one Inference Credit per
output token. Input and cached input were free.

| Session activity | Input tokens | Output tokens | Credits charged | Balance after settlement |
| --- | ---: | ---: | ---: | ---: |
| Initial QR payment | — | — | — | 100 |
| First prompt · call 1 | 420 | 8 | 8 | 92 |
| First prompt · call 2 | 769 | 4 | 4 | 88 |
| OakGate QR top-up | — | — | — | 188 |
| Second prompt · call 1 | 420 | 3 | 3 | 185 |
| Second prompt · call 2 | 769 | 4 | 4 | 181 |
| **Total before closure** | **2,378** | **19** | **19** | **181** |

The funder closed the session with the Recovery Key. A second close
returned the identical Bech32m Credit Key, and the spending key received
HTTP 401 on model discovery. OakGate recorded one accepted receipt for
that exact refund. All five proofs matched Clear Brazil’s spent records.
The mint signed five replacement proofs worth 181 credits.

**100 initial + 100 added = 19 charged + 181 returned.** No mint fees,
open purchases, pending top-ups or reserved credits remained. This run
tested an active session with a positive balance. Replenishment after
depletion and interruption recovery have separate synthetic tests.

## One payment engine, two ways to hold change

| Step | Native Clear402 today | Funded session pilot |
| --- | --- | --- |
| Present authority | Client supplies a Credit Key in `X-Cashu` | Client supplies a Session API Key as a bearer credential |
| Obtain payment proofs | Read the tender from the request | Load the session’s reserved proofs |
| Price and settle | Apply the selected offer, validate the answer and settle the charge | Use the same offer and settlement path |
| Keep the change | Client stores the replacement Credit Key | Clear402 stores the replacement proofs for this session |
| Spend again | Present the replacement key | Present the same Session API Key |

**The session is a temporary custodial ecash wallet.** Clear402 holds
a dedicated set of proofs and can spend them. The funder depends on the
operator to safeguard and return them. Native payment remains available
to clients that want to hold their own change between calls.

No customer account or pooled customer balance is needed. Bind each
session to one mint, unit and keyset. Derive available value from the
session’s spendable proofs, excluding reserved or unresolved proofs.
Receipts and cached totals support reconciliation. They never authorize
a spend independently of the proofs.

## Who holds which key?

A **Credit Key** carries spendable Cashu value. The two session credentials
grant different permissions over that value while Clear402 holds it.

| Operation | Session API Key | Recovery Key |
| --- | :---: | :---: |
| Discover compatible models and buy inference | Yes | No |
| Inspect available and reserved value | Yes | Yes |
| Start or resume an OakGate QR top-up | Yes | Yes |
| Close the session and collect unspent value | No | Yes |

Generate independent, high-entropy credentials and store only their hashes
for authentication. Keep the Recovery Key outside the inference client.
Anyone holding the Session API Key can consume the remaining allowance.
Anyone holding the Recovery Key can close the session and collect the
remainder. Neither credential grants local file or shell permissions.

## Phase 1 pilot

Use an isolated test deployment with synthetic funds. Set `CLEAR402_SESSIONS=1`
only with `CLEAR402_FUNDING_TOKENS=1`, durable encrypted gateway storage
and a pinned Clear Brazil Inference Credit refresh route. Keep the routes
private. The pilot has no public admission policy, automatic expiry or journal
cleanup. Preserve the `.funding` database and the receiver encryption secret.
Enabling the pilot against a real mint would swap real funds.

1. Generate three independent 32-byte random values locally, each encoded
   as 64 lowercase hex characters. Save the spending key (`sk-` plus the
   first value), recovery key (`rk-` plus the second), creation ID (third)
   and original token securely before sending anything.
2. Send `POST /v1/session/create` with `Authorization: Bearer rk-…`,
   `Idempotency-Key: <creation ID>` and an `application/json` body
   `{"token":"<cashuB or Bech32m>","api_key_hash":"<digest>"}`.
   The digest is lowercase SHA-256 hex of the spending key’s 64 ASCII
   characters after `sk-`. The spending secret stays on the client.
   The existing Inference Credit refresh maximum applies.
3. Read `GET /v1/session/balance` with either bearer key. Both creation
   and balance return `session_id`, `state`, `mint`, `unit`, `keyset_id`,
   `available` and `reserved`. Pending deposits have zero available value.
   An active session holds refreshed proofs. Spending requires the separate Phase 3 switch.
4. Send an empty `POST /v1/session/close` with the Recovery Key as bearer.
   Save the returned `token` and `refund` amount. Request
   `X-Clear-Token-Format: bech32m` for sharing or omit it for cashuB.
   Repeating close returns the same proofs. Redeem them only once.

If creation is interrupted, repeat the original request with all the same
values promptly. Clear402 reuses its encrypted mint retry key, even after
restart. There is no background retry. Pending deposits cannot close.
After 24 hours from creation, unresolved deposits require operator review.
Treat `review_required` as uncertain and never submit a second deposit
as a substitute. Completed creation retries cannot reopen a closed session.

## Phase 2 discovery with Goose

With the same private pilot enabled, configure Goose’s built-in `openai`
provider with `OPENAI_BASE_URL` set to the test server’s `/v1` URL and
`OPENAI_API_KEY` set to the Session API Key. Keep the Recovery Key and
deposit outside Goose. Use synthetic credits only.

`GET /v1/models` with `Authorization: Bearer sk-…` returns an OpenAI
`list` with one entry per compatible coding model. Each entry identifies
text and tool support and includes a single `clear402` offer with its
pricing and coding limits. When the served context window is known,
`context_length` reports it in tokens. Discovery does not quote a prompt,
reserve credits or guarantee the balance can pay for a given request.

- Match the session’s mint, unit and keyset. Include fixed coding with
  change and structured metered offers. Exclude chat-only models, retired
  routes, paused offers and monitored models until they are online.
- Omit ambiguous model IDs even when only one of two coding offers is
  currently online. Never infer a pricing preference from availability.
- Invalid, pending or closed Session API Keys and Recovery Keys receive
  HTTP 401. Mixing session and direct payment headers or using catalogue
  selectors with a session returns HTTP 400. Public discovery still works
  without a key.

In a local test, the existing Goose binary used its standard OpenAI
provider and a synthetic spending key. It fetched `/v1/models` (HTTP 200)
and sent `openrouter://qwen/qwen3-coder` to `/v1/chat/completions` with
system and user messages, `stream: true` and `stream_options`. We also
observed `tools` and `tool_choice`. With discovery alone, Phase 2 returns HTTP 400 with
`session_inference_disabled` before dispatch. Goose treats HTTP 403 as
bad credentials, so it would misreport this boundary.

## Phase 3 funded inference across models

For a private test, configure the Phase 1 gateway, durable payment storage,
a change-enabled source and the metered OpenRouter Qwen3 Coder coding route.
Set both `CLEAR402_SESSIONS=1` and `CLEAR402_SESSION_INFERENCE=1`.
The second switch defaults to off. Keep the data volume, encryption secret
and signing secret stable. Use a single host with local SQLite and file
locking. Leave the pilot private until live settlement and operational
recovery have been verified.

Use Goose's standard `openai` provider with the Phase 2 settings.
The same Session API Key draws on one Clear Brazil Inference Credit
balance across both supported coding routes. The OpenRouter route
remains required. Configuring the existing metered Boumster coding
offer also enables it for sessions. Chat-only and fixed-price offers
remain outside funded session inference.

| Model ID | Backend | Maximum output tokens | Maximum credits per call |
| --- | --- | ---: | ---: |
| `openrouter://qwen/qwen3-coder` | OpenRouter | 16,384 | 10,000 |
| `qwen3:8b` | Boumster · Ollama | 4,096 | 2,048 |

Authenticated `GET /v1/models` lists available models with their own
rates, tool capabilities and limits. The `session` field describes
buffered streaming. For Boumster the adapter reserves space for the
conversation and tools in the 8,192-token context, reducing output
space as needed. An oversized prompt fails before reservation. Thinking
is disabled. Five output tokens at 500,000 credits per million cost
three whole credits after rounding.

1. Authenticate the spending key and validate the conversation, including
   system instructions, tool definitions, call IDs and results. The client
   sends no Cashu payment headers, route selector or spending parameters.
2. Reserve the session's current token before dispatch. Only one purchase
   may be in flight. Up to four distinct requests can wait for that
   Session API Key across both models. Each gets a new budget based
   on the change left by earlier purchases.
3. Apply the configured standard rates and cap each purchase at the lesser
   of the remaining allowance and the selected model’s credit limit. Reduce the output limit
   to fit. Reject an unaffordable request before inference. The full token
   can temporarily appear under `reserved` even when the cap is smaller.
4. Use the existing metered receipt and wallet settlement paths. Persist
   the validated answer before spending. Commit the replacement proofs
   and encrypted replay record together before delivering the answer.
   Exact payment leaves a depleted session. Explicit closure at zero returns no refund token.
5. Return an OpenAI completion, or for `stream: true`, buffered server-sent
   events with content or indexed tool calls, a finish reason, optional
   usage and `[DONE]`. The first event waits for settlement. A client
   disconnect does not undo a settled purchase. Keep proofs, change,
   credentials and internal receipts out of the completion.

### Qwen3 8B session context

A fresh Goose Desktop conversation can include more text in its tool
definitions than in the user’s message. For session requests to
`qwen3:8b`, Clear402 approximates the prompt Ollama will build, including
system instructions, tool schemas, prior calls and results, and the
non-thinking assistant prefix. It counts this text locally with the
[bundled Qwen3 tokenizer](../clear402/qwen3_data/README.md). It sends
the original messages and tools to Ollama, never the sizing template.

For example, one previously rejected 18,183-byte request with 17 tools
measured 4,029 tokens in an offline replay. Adding the 256-token margin
leaves 3,907 tokens in the 8,192-token window. With the 4,096-token profile, that leaves room for an answer costing at most 1,954 credits, subject to the available balance and caller limit.
The count is an estimate because Ollama can serialize tools differently.

The signed input bound includes the margin. Actual reported usage still
determines settlement. If sizing fails, the previous conservative byte
check applies. Native metered clients continue to verify byte-based
quotes. Recovery uses the original receipt and requires no tokenizer.

### Concurrent Goose requests

Goose can submit background work while a response is settling. Each
Session API Key has one active turn and four waiting places in the
Clear402 process. Distinct requests enter in arrival order after
authentication and parsing. Waiting requests hold no credits and
expire after 45 seconds. The deadline applies only to waiting. It
cannot interrupt an active purchase.

| Outcome | HTTP response | Payment effect |
| --- | --- | --- |
| Queue full | 429 `session_queue_full` | No new purchase |
| Wait expired | 429 `session_queue_timeout` | No new purchase |
| Duplicate in flight or competing session lock | 409 `purchase_busy` | The original operation may still settle |
| Earlier purchase unresolved | 409 `purchase_pending` | Recover the original purchase before spending again |

Both 429 responses include `Retry-After: 5`. At the front of the queue,
Clear402 checks the connection, session state, outstanding payments
and current balance before starting a new purchase. Closing a session
prevents waiting requests from spending. A restart drops the in-memory
queue. Only purchases that have reached reservation enter the durable
recovery journal. The queue is local to one process. The existing file
lock still protects the balance across processes.

### Recovery and retries

A stable `Idempotency-Key` of 1–128 printable non-space ASCII characters
binds a successful purchase to the session and normalized request. Reuse
it to retrieve the same result after a lost reply. Conflicting reuse
returns HTTP 409. Identical prompts without a key are separate purchases.
In our test Goose sent no such key and made a background request. One
user turn can therefore involve several charges. Check the balance before
repeating an interrupted turn.

Each reservation records its model and route. Older reservations without
these fields belong to Qwen3 Coder on OpenRouter. A missing route keeps
the reservation pending until the operator restores that route. A paused
or offline route can still settle a saved receipt. No purchase fails over
to a different provider.

While payment is unresolved, new spending on either model is blocked. To reconcile a purchase without requesting closure, send
an empty `POST /v1/session/recover` with `Authorization: Bearer rk-…`.
This returns balance metadata only. It can finish a saved purchase at
its original price without rerunning inference. If there is no receipt,
it requires verified unspent proofs before releasing the reservation.
If uncertain, keep the journal and retry recovery. Pause both configured routes
to drain existing purchases before disabling session inference. Keep
the original routes configured for recovery.

### Repeatable offline check

Run `CLEAR402_TEST_GOOSE=/absolute/path/to/goose python -m pytest -q tests/goose_session_smoke.py`
with a trusted local CLI. The test creates a disposable profile and local
greeting fixture. The standard OpenAI provider discovered Qwen, read the
streamed tool call, returned the fixture and displayed the final answer.
The smoke test runs separately for each model with synthetic responses.
A separate shared-balance test starts with 75 credits, spends three on
a Boumster tool call, spends five on an OpenRouter follow-up and
returns 67 on closure.
The regular suite separately exercises a local OpenRouter stand-in,
exact payment, concurrent requests, replay and restart recovery.
No live provider, mint or real funds were used.

## Phase 4 closure and recovery

Use the Recovery Key outside Goose. Closing is irreversible. Send an empty
`POST /v1/session/close` with `Authorization: Bearer rk-…`. The spending
key cannot close or recover a session. Only the close response can contain
a refund.

| Situation | Close response | What the funder should do |
| --- | --- | --- |
| Deposit still pending | HTTP 409, `deposit_pending` | Recover the original deposit using its saved creation request first. |
| Active and idle | HTTP 200, `closed` | Save the returned Credit Key. A zero refund has no token. |
| Purchase reserved | HTTP 202, `closing` | Spending has stopped. Wait for the reserved call to finish, then repeat close. |
| Already closed | HTTP 200, `closed` | Retrieve the same refund again if the first response was lost. |

The first authorized close during a purchase commits `closing` before
responding. The Session API Key immediately loses access to discovery,
balance, inference and answer replay. A queued turn cannot spend the
change. The reserved call may still finish and incur a charge.
`GET /v1/session/balance` with the Recovery Key shows the reserved
amount and zero available credits while closing.

Settlement records the final proofs and closes the session in one
transaction in the encrypted session journal. If interrupted, send an
empty `POST /v1/session/recover` with the Recovery Key. A busy purchase
can return HTTP 409. Wait before retrying. For an uncertain payment,
keep the journal intact and reconcile the original operation. Recovery
never generates another answer. It returns metadata only. When the state
is `closed`, repeat `POST /v1/session/close` to collect the refund.
A normal recovery without a close request leaves spending enabled.

The sealed session retains the refund for replay across restarts. The
default cashuB and optional `X-Clear-Token-Format: bech32m` responses
encode the same proofs. After redemption, another copy carries no new
value. Keep the Recovery Key private even after closing.

### Offline verification

The regression suite covers a queued turn, close during settlement,
provider failure, interrupted payment recovery with the offer paused,
zero change, and concurrent refund retrieval after restart.
Run `CLEAR402_TEST_OAKGATE=/absolute/path/to/oakgate python -m pytest -q tests/oakgate_session_smoke.py`
with a trusted OakGate checkout and its test environment. With a mock
wallet and mint, OakGate's scan handler accepted the 70-credit Bech32m
refund once and identified the cashuB replay as spent. This check uses
no live funds.

## Phase 5 · Fund a session with OakGate

The `/sessions` page requires `CLEAR402_SESSION_PAGE=1` in
addition to both session switches, a configured Qwen coding offer and
the pinned Clear Brazil Inference Credit gateway with QR reception and
refresh enabled. The home page links to Sessions only when configured.
Use HTTPS or a loopback development origin. For public access, limit request rates,
body sizes and concurrency at the reverse proxy. Do not log authorization headers, request or response
bodies. Leave the deployment and gateway configuration in place while
payments are outstanding.

1. Enter a whole amount up to the lowest of the gateway quote limit,
   refresh limit and model tender limit. Generate two independent
   32-byte keys with browser Web Crypto. Save both separately before
   requesting payment. Only the spending key hash is registered.
2. The page sends `POST /v1/session/fund` with `Authorization: Bearer rk-…`
   and `{"amount":100,"api_key_hash":"<digest>"}`. Clear402 binds those
   values to one encrypted checkout before obtaining a mint quote. The
   funder can retry the same body or send `{}` to resume. Conflicting
   amounts and spending keys are rejected.
3. Scan the validated single-use payment request with OakGate. Verify
   the amount, mint and credit type. Approve once. The page retires the
   QR on detection or expiry and polls the same checkout. A paid request
   is claimed through the Funding Gateway, then refreshed through the
   Phase 1 journal. The browser receives no mint claim secret or deposit
   token. There is no automatic replacement quote or background polling
   after the page closes.
4. Use the saved Session API Key with the displayed base URL and model.
   The browser keeps keys in memory only. Clipboard copies are outside
   its control. After a reload, paste the Recovery Key to resume funding,
   inspect the balance, reconcile a purchase or close the session. Resume
   promptly within the mint recovery window. If payment is uncertain,
   do not pay again. The Recovery Key cannot reconstruct a lost spending
   key. Close and retrieve the change instead.
5. Confirm closure on the page and copy the returned Credit Key into
   OakGate. The page defaults to Bech32m and can also retrieve cashuB.
   Both copies encode the same refund.

Run `python -m pytest -q tests/session_page_smoke.py` with Node,
Playwright and Chrome installed. Set `CLEAR402_PLAYWRIGHT` to the
Playwright module path if needed. The mobile browser test uses a mock
mint and a temporary profile. It exercises QR display, reload, Recovery
Key resumption, model discovery, closure and retrieval in both formats.
Both live trials above used real OakGate payments and refunds.

## Inspect and replenish an existing session

The Sessions page also accepts a saved Session API Key. The balance
endpoint is read-only. It identifies the mint, unit and keyset and
distinguishes available credits from reserved credits. A depleted session
has zero spendable credits and remains discoverable. New purchases
return HTTP 402 until replenishment. Existing answer replays retain their
original idempotency rules. Explicit closure remains permanent.

With the page enabled, either credential can start a top-up with
`POST /v1/session/topup`, a bearer credential, a fresh 64-character
lowercase hexadecimal `Idempotency-Key` and JSON such as `{"amount":100}`.
A retry must use the same ID and amount. Resume the outstanding checkout
by posting `{}` without an idempotency header. Never start a new payment
to recover an interrupted one.

- One checkout can be outstanding. The existing balance is reserved and
  new purchases pause until the mint confirms payment or expiry. The
  combined balance must fit the quote, refresh and model tender limits.
  The ordinary public Funding Gateway combined-claim limit is unchanged.
- The encrypted journal retains the checkout and mint retry keys. Clear
  consolidates a paid top-up with existing proofs, or refreshes the
  incoming proofs for a depleted session. The same Session API Key can
  spend the resulting balance. A timed-out browser alone cannot release
  the reservation. Reopen the page to resume polling.
- Closing during checkout immediately revokes spending. Use the Recovery
  Key to finish polling and collect the final refund after payment or
  expiry. Keep the page and gateway enabled while checkouts are pending.

The [live top-up](#live-top-up) verified the active-session
path. Run `tests/test_session_page.py` for synthetic coverage of depletion,
expiry, interrupted settlement and closure during checkout.

## Credit Key issuance and redemption

On the [public Sessions page](https://compute.safebox.dev/sessions), the
funder can request a standalone Credit Key or a funded Session API Key.
The private pilot has separate storage. Its keys do not transfer.

- For a standalone token, use `POST /v1/session/fund` with a Recovery Key
  and `{"credit_only":true,"amount":100}`. The checkout closes atomically
  after refresh. No spending key is issued. Retrieve the same bearer token
  with the Recovery Key through the close endpoint.
- To review a pasted key, post `{"token":"…"}` to `/v1/session/inspect`.
  Clear402 receives the full token. The response describes its envelope
  only. Mint verification happens on redemption.
- For a new session, use the existing create API. A Recovery Key can
  resume a pending exchange by posting `{}` to the fund endpoint.
- For a top-up, add `token` to the existing amount and idempotency
  contract. The server binds the normalized input to the request, checks
  the incoming proofs and refreshes the combined value in one mint
  operation. Uncertain results keep the reservation for identical retry.
  Confirmed redemption invalidates all copies of the original Credit Key.

## Target interface

These paths describe a candidate contract. The management operations run
outside the agent harness.

| Request | Authority and result |
| --- | --- |
| `POST /v1/session/create` | Funder supplies one Credit Key and a stable creation request ID. Establish recovery authority before swapping the deposit. Register the client-generated spending key hash and return the session ID, confirmed credit identity and value. |
| `POST /v1/session/fund` | Recovery Key starts or resumes one OakGate QR checkout. |
| `POST /v1/session/topup` | Either key starts or resumes an OakGate QR top-up on the same session. |
| `GET /v1/session/balance` | Either session credential returns the state, unit, available value and any reserved value. Never return proofs here. |
| `POST /v1/session/recover` | Recovery Key reconciles a pending purchase without buying another answer. |
| `POST /v1/session/close` | Recovery Key freezes spending and returns the remainder once any reserved payment is resolved. |
| `GET /v1/models` | With a Session API Key, list compatible active offers for the session. Preserve public discovery for existing clients. |
| `POST /v1/chat/completions` | With a Session API Key, select an eligible offer, reserve funds and return an ordinary completion. Keep change inside the session. |

Configure the public client with `https://compute.safebox.dev/v1`
and `Authorization: Bearer <session-api-key>`.
Keep session credentials out of URLs, model context, upstream requests and
logs. Reject ambiguous requests containing both a session credential and
a direct payment. Preserve existing authentication and payment semantics
outside the new opt-in path.

For the pilot, expose one unambiguous route per client-visible model ID.
Resolve the model against active capabilities, the accepted credit identity
and the agreed pricing policy. If a model has multiple matching offers,
use a distinct alias or require the funder to select one. Never silently
switch providers, payment units or pricing modes.

## Follow the proofs through a session

1. **Fund.** The funding client saves a Recovery Key and an idempotency
   identifier before submitting value. One design is to generate both
   session credentials on the funding device and register their hashes.
   That lets the device retry a lost creation response without the server
   storing retrievable plaintext keys. Bind the creation ID to the same
   credentials and deposit. Reject conflicting retries. Persist the swap
   recovery data before contacting the mint. Activate only after swapping
   the deposit into fresh proofs under the session’s control.
2. **Reserve.** Serialize spending and closure per session. Verify the
   selected offer and bound the maximum charge, including applicable
   mint fees, before inference. Respect the remaining proof value, the
   per-call ceiling and the model limits. Reject an unaffordable request
   before dispatch. Allow one in-flight purchase per session.
3. **Settle.** Use the existing fixed-price or metered engine. Record the
   validated answer, quote and charge against a durable purchase ID.
   Allocate exact denominations when available. Otherwise swap to obtain
   provider revenue and session change. A proof’s denomination cannot be
   edited. Record each allocation once and keep the revenue wallet separate
   from all session funds.
4. **Recover.** Persist encrypted proofs, pending operations and swap
   recovery material across restarts. Reconcile an uncertain purchase
   before freeing its reservation. Replay a known request ID from its
   saved result. Identical prompts alone do not identify retries. Test
   clients that automatically retry without a stable request ID before
   claiming duplicate-charge protection for them.
5. **Close.** Stop admitting purchases before waiting for any pending one.
   Invalidate spending authority and make the remaining proofs available
   through a recoverable, encrypted refund result. Repeating the authorized
   close returns the same result without another withdrawal. A zero balance
   closes without a token. A later spending expiry must preserve recovery
   rights. Never log proofs, credentials or refund bodies.

For example, a deposit of 100,000 Inference Credits and settled charges
of 63,000 would leave 37,000 for the funder, assuming zero fees. This is
illustrative. For a fee-bearing unit, reconcile the deposit to provider
revenue, mint fees and remaining value separately.

## Implementation sequence and acceptance tests

1. **Session storage and funding.** Start with Clear Brazil Inference
   Credits and one mint per session. Test interrupted deposits, duplicate
   creation, proof isolation and a lost first response with synthetic funds.
2. **Client compatibility.** Add bearer authentication and model discovery.
   Record what an unmodified Goose client actually sends. Verify model
   selection, system instructions, tool calls and tool results. The session adapter
   buffers the upstream result and settles before streaming to Goose.
   Test disconnects before and after settlement.
3. **Funded inference.** Try Qwen3 Coder through OpenRouter, then Qwen3 8B
   on Boumster when available. Verify that the session retains change,
   the provider receives the matching revenue and no upstream credential
   reaches the client. Test insufficient funds, concurrent calls, an
   offline provider and interruption before and after a mint swap.
4. **Closure and recovery.** Deny withdrawal with the spending key and
   inference with the recovery key. Race closure against a pending request.
   Lose the refund response, retrieve it again, accept the remaining
   Credit Key into OakGate once and verify the closed spending key fails.
5. **Funding page.** Add an OakGate QR option through the Funding Gateway.
   Keep both funding and withdrawal outside the harness. Show the custody
   warning and require the funder to save recovery access before payment.
6. **Interoperability.** Repeat with a second unmodified client such as
   OpenCode. Publish the tested client versions, required settings and
   limitations. Run native payment, change, cancellation and replay tests
   alongside the session tests.

Defer key rotation, parallel purchases within one session,
automatic expiry and multi-mint sessions. A later **1,000-sat** trial
should exercise fee accounting and verify that the chosen sat offer’s
tender limits and coding capabilities suit the client. The live CLI and
Desktop tests establish compatibility with Goose. Other clients still
need independent verification.
