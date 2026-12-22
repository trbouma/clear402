# 009 · The Clear402 Architectural Boundary

**Architecture decision · 21 December 2026**

[Visitor overview](../website/milestone-009.md) · [HTTP API and retries](../website/api.md) · [Python Agent SDK](../sdk/README.md)

**The unit of work Clear402 sells is one inference request.** An application
decides why to buy an answer and what to do with it. Clear402 quotes the
price, processes payment and delivers the model response. An application
can buy the same service from a script, an agent harness or a user interface.

This decision replaces the proposed research agent in the first draft of
009. Clear402 will maintain the payment interface and client library.
LangGraph is an optional reference consumer. Its execution model has no
role in the payment protocol.

## Where the boundary sits

| Layer | Owns | Keeps private |
| --- | --- | --- |
| Sponsor | Funding, approved providers and assets, spending limits, replenishment and release of idle funds | Wallet keys and access to other balances |
| Application or harness | Task planning, prompts, memory, tool permissions, scheduling, output quality and task recovery | Task state and credentials for its tools |
| Optional Python SDK, running with the caller | Offer checks, local budget, payment submission, change handling and purchase recovery | Bearer tokens, store key and private retry material |
| Clear402 gateway | Model and price discovery, HTTP 402 challenges, dispatch, settlement status and replay of a paid result | Provider credentials, receiver keys and settlement records |
| Receiving Acorn and mint | Proof exchange, mint fees, crediting the receiver and preventing double spending | Wallet and mint signing keys |

The interoperable boundary is the [HTTP API](../website/api.md). A client
can implement it directly. The Python SDK packages the caller’s payment
responsibilities behind a smaller interface. The gateway needs no knowledge
of graph nodes, agent roles, tools, checkpoints or task identifiers.

## One purchase across the boundary

1. **Discover.** The caller reads `GET /v1/models` and selects an approved
   offer. It checks `GET /api/terms` and the unpaid HTTP 402 challenge against
   the expected model, mint, unit, full keyset and price. The sponsor decides
   which offers are acceptable.
2. **Authorize.** The application persists a stable purchase ID and the
   intended request before calling the SDK. The SDK checks the tender and
   applicable mint fee against the sponsor’s limits. It keeps a private
   retry key separate from the application’s purchase ID.
3. **Pay.** The SDK sends one non-streaming text request to
   `POST /v1/chat/completions`. For a split payment it includes the current
   change quote. The gateway handles inference and settlement. An exact
   Clear payment may return a pending settlement ticket. Change requests
   wait for settlement.
4. **Account.** The SDK verifies the receipt and change, then saves the
   result and updated budget. The caller can read the answer, service
   charge, fee and available balance. The application decides whether
   to use the answer, invoke a tool or purchase another answer.

Keep payment credentials out of model messages, tool results, traces
and task checkpoints. The gateway sees the tender and the change it issues.
Direct reuse depends on trust in the gateway. The [SDK guide](../sdk/README.md)
describes the available change policies and their trade-offs.

## Purchase recovery and task recovery

Suppose an application asks for a summary. The payment settles, but the
application exits before saving the summary in its report. On restart the
application reopens its task and supplies the same purchase ID and request.
The SDK can return the saved answer. The application remains responsible
for writing the summary exactly once.

| SDK outcome | Payment state | Caller responsibility |
| --- | --- | --- |
| Completed | The SDK has a saved result for this purchase ID. | Record it once. Use a new ID only for a deliberate new purchase. |
| `PaymentPending` | The SDK locks the tender while the outcome is uncertain. | Resume the same purchase with bounded backoff. Do not request fresh funds for a locked tender. |
| `FundingRequired` | The available token cannot cover the next purchase under the offer’s rules. | Stop, save progress or ask the sponsor for funding. Preserve any idle remainder. |
| `ReviewRequired` | The SDK cannot safely reconcile the purchase. | Preserve the original store and request for review. Do not switch providers and pay again automatically. |

A payment receipt establishes the charge. The caller evaluates whether
the answer is accurate or useful. A spending limit grants no permission
to read a file, send a message or execute a command.

## LangGraph as a reference consumer only

A possible interoperability check would have one [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
node call the same SDK interface as a plain Python script. The host would
supply the funded client, approved model, saved messages and stable ID.

```python
answer = client.chat.completions.create(
    model=approved_model,
    messages=saved_messages,
    purchase_id=saved_purchase_id,
)
```

The check would replay that step after a restart and exercise an
insufficient-funds response. Success means the same accounting and
recovery behavior in either caller, with no framework-specific API fields
or dependencies in Clear402 or its SDK. Any example belongs outside the
production packages. A maintained LangGraph adapter, research agent,
workflow engine and tool library are outside this decision.

## Evidence and future scope

- [007](007-clear402-agent-sdk-and-agent-harness-integration.md) demonstrated
  two purchases using Clear Brazil Inference Credits, mint-assisted change
  refresh and replay of completed steps.
- [008](008-walletless-bitcoin-payments-for-ai-agents.md) demonstrated three
  Gemma 3 purchases from 77 sats, including 63 sats in service charges,
  3 sats in mint fees and 11 sats remaining.

Both tests used the standalone client. A LangGraph integration has not
been tested. For future proposals, ask whether a plain HTTP client and an
unrelated harness both need the behavior to buy or recover an answer.
Decisions about how to accomplish a task belong with the application.
