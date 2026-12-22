# 007 · Clear402 Agent SDK and Agent Harness Integration

**Python SDK 0.1.0 · Live test passed · 21 December 2026**

[Visitor overview](../website/milestone-007.md) · [006 · Walletless Funded Agents](006-walletless-funded-agents.md) · [Clear402 payment API](../website/api.md#payment-with-change)

**Give an agent a task and a budget. Let it get to work.**

An agent harness is the software that runs an agent. It decides when to
call a model, which tools to invoke and when to stop. Each model call is
also a natural place to check a price and authorize a payment. The Python
Clear402 Agent SDK handles that work for the harness while keeping
spendable tokens out of the model’s context.

## Live test with Clear Brazil

On 21 December 2026 the [Python client](../sdk/README.md) bought two
Mistral answers with two Inference Credits. A third purchase stopped
locally even though the sponsor still held **five spendable credits**.

[006](006-walletless-funded-agents.md) used a purpose-built HTTP client
and left seven credits in the sponsor’s Acorn on Spurline. For 007 we
verified those seven credits, exported a two-credit `cashuB` token at
zero fee and verified the five unspent credits left in Acorn. The
purchasing process loaded the built `clear402-agent` wheel and reopened
the funded, encrypted budget. It needed no Acorn wallet or customer API key.

| Live operation | Verified result | SDK credits available |
| --- | --- | ---: |
| Fund | The sponsor supplied one token worth two credits. | 2 |
| Buy the first answer | Clear402 accepted two credits, charged one and returned one in change. | 1 |
| Refresh the change | Clear Brazil exchanged the change for a different one-credit proof at zero fee. | 1 |
| Buy the second answer | The SDK spent the replacement token exactly and followed the pending settlement ticket until it settled. | 0 |
| Attempt a third purchase | The SDK raised `FundingRequired` before sending a request. | 0 |

After **each** purchase we reopened the encrypted store and repeated the
same request with the same purchase ID. The SDK returned the saved result
both times without another charge. Both purchases settled and no operation
remained pending. The lost-response test and refill described below were
separate, isolated checks.

### Tested configuration

- Gateway `https://compute.safebox.dev`, route `inference-mistral`,
  model `openrouter://mistralai/mistral-small-3.2-24b-instruct`.
- Mint `https://brazil-mint.safebox.dev`, Inference Credits
  (`cmu-008057f10479383f`). The client checked the full pinned keyset.
- One credit per answer, two-credit tender limit and `change="mint"`.
  The SDK verified the live HTTP 402 offers before paying.

The Python client remains experimental. A local proxy and a third-party
harness integration remain proposals.

## Who controls the money?

| Participant | Responsibility |
| --- | --- |
| Sponsor | Provide a bounded token and trusted policy through a private channel. Decide whether to replenish it. |
| Harness | Own the task, conversation, tools and scheduling. Assign a stable ID to each intended purchase. |
| SDK | Check offers, serialize spending, protect bearer material, recover interrupted operations and report the remaining budget. |
| Clear402 | Quote a model and price, call the configured inference provider and settle through its receiving Acorn. |
| Clear mint | Enforce proof validity and single spending. Optionally exchange change for a fresh token. |

The model can propose another action. Only the harness and SDK can authorize
the cost. A prompt, tool response or model-generated URL must never change
the trusted gateway, mint, asset or budget. The sponsor’s wallet keys and
the gateway’s upstream credentials stay outside the SDK.

## Integration options

| Approach | Suitable when | Boundary |
| --- | --- | --- |
| Python client wrapper (first) | The harness supports a custom model client. | Expose familiar Chat Completions calls and separate budget and recovery methods. |
| Local proxy (later) | The harness can change its OpenAI-compatible base URL but cannot install a custom client. | Keep tokens inside a per-user process. Authenticate local callers, isolate budgets and restrict upstream destinations. |
| Full Acorn wallet | The application needs to receive funds, select proofs across balances or make private swaps. | Keep wallet operations behind the same payment interface. |

A proxy needs a stable purchase identifier from the harness to distinguish
a retry from a deliberate repeat of the same question. A prompt hash alone
cannot make that distinction. Resolve this before supporting automatic
proxy retries.

### Python interface

Install with `python -m pip install ./sdk`. The sponsor binds an encrypted
store to one approved policy and funds it with a single token. The harness
owns the task and the durable step ID in this example.

```python
from clear402_agent import FundedClient, FundingRequired, PaymentPending

client = FundedClient(policy=approved_offer, store=private_store)

try:
    answer = client.chat.completions.create(
        model=approved_offer.model,
        messages=[{"role": "user", "content": "Summarize the findings."}],
        purchase_id=task.next_step_id,
    )
except PaymentPending:
    task.pause_for_recovery()
except FundingRequired:
    task.request_funding()
else:
    task.record(answer.choices[0].message.content, client.remaining_credits)
```

The harness must persist the step ID before calling the SDK and reuse it
after a crash. The SDK maps it to private retry keys and a saved result.
A repeated ID with a changed request fails. A completed ID returns the
prior answer without spending again. A new question needs a new ID.

## One purchase at a time

1. **Check the offer.** Look up the route in `GET /v1/models` or
   `GET /api/terms`. Compare the HTTP 402 challenge with the approved
   model, mint, canonical unit, full keyset and price. Pin HTTPS origins
   independently of the token. Reject redirects and unexpected terms.
2. **Choose the tender.** Stop if the price exceeds the remaining budget,
   the per-call limit or the token value. Pay exactly when possible.
   For overpayment require a current change quote and enforce the smaller
   of the sponsor’s tender cap and the route’s `max_tender`. If the token
   is too large, ask the sponsor to split it. A low price alone does not
   limit how much the gateway receives.
3. **Reserve and pay.** Lock the token across workers. Persist the exact
   request, offer, token and a fresh private retry key in encrypted storage
   before sending `POST /v1/chat/completions`. Use one payment header,
   `Authorization: Bearer <cashuB>` or `X-Cashu`. Include
   `X-Clear402-Change` only for overpayment. Disable generic SDK retries.
4. **Confirm settlement.** Follow a pending ticket at `GET /api/settlement`.
   For change, require `settlement: settled`, verify
   `received = charged + change` against the agreed price and decode the
   replacement to check its asset and total. Exact payments have no change
   object. Save the answer and payment state together.
5. **Prepare the next call.** Apply the sponsor’s change policy below.
   Atomically replace the old token after success. Release only the answer
   and safe accounting data to the harness. Never put tokens, tickets or
   retry keys in prompts, traces, exception messages or model responses.
6. **Stop at zero.** Return the final paid answer. On the next call,
   signal funding required before sending any payment. Resume only with
   separately supplied funds. Never draw on the sponsor’s other balances.

## Change policy and recovery

| Policy | Consequence |
| --- | --- |
| Reuse directly | Simplest client. The gateway may retain a spendable copy until the next exchange. |
| Mint-assisted refresh | Tested live in 006 and 007. A successful exchange invalidates the gateway’s copy. The mint can see the replacement. |
| Local blinded swap | A compatible wallet keeps new spending secrets private during the exchange. A lightweight helper remains a future option. |

For mint assistance, check the issuing mint’s advertised capability and
fee. Save the change and a **different** private retry key before calling
`POST /v1/token/refresh`. Verify unchanged value, mint, unit and keyset.
Never fall back to another trust policy without authorization.

An interrupted purchase and an interrupted refresh are separate operations.
For each, generate 32 random bytes encoded as 64 lowercase hex characters
for `Idempotency-Key`. Retry only the pending operation with its original
key and payload. If refresh is pending, do not purchase the answer again
or spend the original change. Clear Brazil advertised a 24-hour refresh
recovery window in the test. An expired recovery window, missing change or
conflicting receipt requires reconciliation. Block further spending until
resolved. A late response must never overwrite a newer token.

## Verification and limits

In an isolated rehearsal, the Python client used Clear402 and a disposable
Clear SQLite mint with real test proofs. The receiver and inference service
were simulated. A lost mint refresh response was recovered after reopening
the client. Two credits bought two answers. The third call stopped locally
and resumed after a one-credit refill. The receiver held three unspent
credits. No live funds were used in this SDK rehearsal.

[Regression tests](../tests/test_agent_sdk.py) cover the gateway contract,
retries, crashes, worker races, price and asset checks, pending tickets,
replenishment and release of idle funds. Run `poetry run python -m pytest -q`
from the repository root. See the [client guide](../sdk/README.md) for
storage, trust policy and recovery instructions.

The client supports one local budget and one non-streaming text completion
per purchase. The harness retains the tool loop. Local blinded swaps,
parallel spending, automatic provider switching, Lightning and general
OpenAI API compatibility are outside this version.

[Gateway request and retry rules](../website/api.md#retries-and-settlement) · [Clear mint refresh contract](https://github.com/trbouma/clear/blob/main/docs/MINT-ASSISTED-TOKEN-REFRESH.md)
