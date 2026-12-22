# Clear402 Agent SDK for Python

Experimental synchronous client for one funded agent budget. Python 3.11–3.13.
Install from the Clear402 repository root in a separate virtual environment.

```sh
python -m pip install ./sdk
```

The package uses the Python standard library, cryptography and cbor2. It
requires no Acorn wallet, relay identity or upstream API key. It speaks the
Clear402 subset of Chat Completions. It does not implement the full OpenAI SDK.

## Create a budget once

Obtain the approved gateway, route, model, mint, unit, **full** keyset,
price and maximum tender from the sponsor. Verify them independently.
Use a private local directory and a separate secret manager for the store
key. Generate that key once with `Fernet.generate_key()` and retain it
securely before creating the store. The examples use hidden input for
clarity. Never paste funds into a prompt or commit them to source control.

```python
from getpass import getpass
from pathlib import Path
from clear402_agent import EncryptedStore, FundedClient, Policy

policy = Policy(
    gateway="https://compute.safebox.dev",
    route="inference-mistral",
    model="openrouter://mistralai/mistral-small-3.2-24b-instruct",
    mint="https://brazil-mint.safebox.dev",
    unit="cmu-008057f10479383f",
    keyset="01cce3f368fe30d2557424c024ad6f6d5320f7934129c7d6b914fd9e2e5e3354e7",
    price=1, max_tender=2, change="mint",
)
directory = Path.home() / ".clear402-agent"
directory.mkdir(mode=0o700, exist_ok=True)
path = directory / "budget.sqlite3"
key = getpass("Saved Fernet key: ").encode("ascii")
store = EncryptedStore.create(path, key)
client = FundedClient(policy=policy, store=store)
client.fund(getpass("Two-credit cashuB token: ").strip(), amount=2)
```

These are pilot terms. The SDK checks the current offer and HTTP 402
challenge before sending funds. Loading a token checks its structure
and face value locally. The mint determines spendability at settlement.
Keep this client in trusted harness code. Give the model no access to
the store, keys, filesystem or funding methods.

## Purchase and recover

The following call spends real credits if funded against the live gateway.
Persist a unique purchase ID with each task step **before** calling the
client. Use a different ID for every intended new purchase.

```python
from clear402_agent import FundingRequired, PaymentPending, ReviewRequired

step = "report-17.summary"
try:
    result = client.chat.completions.create(
        model=policy.model,
        messages=[{"role": "user", "content": "What is a funded agent?"}],
        purchase_id=step,
    )
except PaymentPending:
    print("Pause and resume the pending step after a delay.")
except FundingRequired:
    print("Ask the sponsor for funding.")
except ReviewRequired:
    print("Stop and reconcile the purchase.")
else:
    print(result.choices[0].message.content)
    print(result.charged, client.remaining_credits)
```

On restart use the original policy and key. Reopening never creates a new
budget. A completed step returns its cached answer. Using the same ID with
different messages fails.

```python
store = EncryptedStore(path, key)
client = FundedClient(policy=policy, store=store)
pending = client.pending_purchase_id
if pending is not None:
    result = client.resume(pending)
```

Handle the same exceptions on resume. Each call makes at most one
settlement status check. On `PaymentPending`, back off and resume the
pending ID. Never create a new purchase to recover an earlier one.
The client uses a distinct persisted secret for a refresh and will retry
only that refresh if payment already settled. Resolve an interrupted
refresh within the mint's advertised window. Conflicts, inconsistent
receipts and expired recovery require manual review. Preserve the store.

`PolicyError` indicates a rejected request, token, offer or conflicting ID.
`StoreError` can mean a busy, missing or unreadable store. Check the original
store and key before retrying the same step. Never restore a stale copy or
run two copies of the same budget. A process crash can leave a payment
pending even when the caller did not receive an answer.

## Budget and trust choices

- `change="exact"` (default) accepts an exact-price token only.
- `change="direct"` retains returned change. The gateway can keep a copy.
- `change="mint"` requires advertised zero-fee mint-assisted refresh.
  The mint sees the new token. The SDK never switches policies on failure.

The whole tender is exposed to the gateway. Start small. Each store has
one policy and one current token. All spending uses that file's SQLite
writer lock. Pending payments make the entire token unavailable. At zero,
the sponsor can call `fund` with a fresh token and retry the unfunded step.
There is no automatic top-up, token merging or cross-provider routing.

If a balance falls below the price, or the sponsor wants to end the task,
the trusted sponsor can call `store.release("unique-return-id")`. This
returns a **spendable token** and removes it from the active budget.
Deliver it privately to the sponsor wallet for import. Repeating the same
release ID retrieves the same token, which may already be spent. Pending
funds cannot be released.

Use this pilot for bounded sessions on one host. The encrypted SQLite
record retains requests, answers, proof fingerprints and any released
tokens for recovery. Protect backups and keep the key separate. Do not
enable HTTP debug output, capture exception locals or expose the client
as an unrestricted model tool. The gateway and upstream provider can see
the text of the conversation. Use only alternating user and assistant
text messages ending with a user question. Streaming, tools, Lightning
payments and browser prepaid sessions are outside this client.
