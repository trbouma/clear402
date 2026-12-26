# 017 — An Allowance for AI

**Use case · Prepaid Intelligence for a family computer · Proposed coding assistant**

[Visitor overview](../website/milestone-017.md) · [Funded agents](004-funded-agents.md) · [Harness integration](015-enabling-funded-agents-in-third-party-harnesses.md) · [Funding Gateway](016-clear402-funding-gateway.md)

## A Mac mini and a weekend project

An uncle sets up a Mac mini for his nephew, who wants to make his own
games. He would happily pay for a weekend of help. He has no idea whether
his nephew will use a coding assistant every day or lose interest by Sunday.

**What if he could give his nephew an AI allowance as easily as he gives
him pocket money?**

The uncle buys or obtains 100 Inference Credits accepted by a coding
model. He scans a QR code on the Mac with OakGate and approves a single
transfer. The nephew can decide which problems are worth spending credits
on. He can keep writing, testing and playing his game after the credits
run out. Another transfer requires a new decision by the uncle.

## Funded spending and delegated spending

With delegated spending, the adult authorizes software to draw on an
account under agreed limits. With funded spending, the adult transfers a
finite amount of prepaid value. The assistant holds a bearer token. It
has no authority to draw more from the adult's wallet.

The distinction matters when the assistant works independently. A request
to fix one bug might lead to several model calls. The balance limits total
spending from this funding source. A separate task budget lets the nephew
save some of that allowance for tomorrow. Neither limit requires the uncle
to share a provider login, API key or payment card.

## What one game feature costs

The nephew asks for a moon lander that can touch down safely or crash.
Suppose the selected offer costs one Inference Credit per model call,
supports change and charges no fee. The nephew approves up to five credits
for the landing feature.

| Work on the Mac | Paid calls | Credits remaining |
| --- | ---: | ---: |
| Receive the allowance | 0 | 100 |
| Ask for a landing rule based on speed | 1 | 99 |
| Generate the collision code | 1 | 98 |
| Play the game and reproduce a crash on a gentle landing | 0 | 98 |
| Ask why it crashed and get a fix | 1 | 97 |
| Run the corrected game locally | 0 | 97 |

The assistant stops when the feature works. Three calls cost three
credits. The two unused credits from the five-credit limit were never
spent. A rate of two credits per call would allow only two calls under
the same limit. The client should show the rate before work begins.

## How a coding assistant could implement it

1. **Check acceptance.** Discover a model and verify the credit's mint,
   unit and full keyset, price, change support and maximum tender. A
   matching display name alone is insufficient. Check that the selected
   model can handle the coding task before asking the family to fund it.
2. **Receive the allowance.** Use the [Funding Gateway](../website/api-reference/funding.md)
   to request a QR, track payment and claim the token. Keep the claim
   secret and retry keys off the screen. Only a verified claim increases
   the balance. A client can also start with an existing token.
3. **Pay for one call.** Check the remaining task budget and the current
   offer. Save the purchase ID before sending the request. Trusted client
   code supplies the token in the payment header. The model and generated
   game code never need to see it.
4. **Keep the change.** On the first call Clear402 receives 100 credits
   and returns the answer and a token worth 99. Verify the amount and
   credit identity, refresh the change through the gateway and persist
   the replacement securely. The old token is spent. Exact payment leaves
   no change.
5. **Recover or stop.** If a response is lost, reserve the affected funds
   and resume the saved purchase or refresh with its original retry key
   within the recovery window. Never start a second charge to resolve an
   uncertain first one. Stop when the next call exceeds either limit.
   Ask before switching models, adding funds or using another billing method.

## What the allowance controls

Anyone who copies a bearer token may spend it. Keep payment storage outside
the game project and restrict access from tools, logs and generated code.
A transfer alone cannot restrict the credits to games or a particular
person. A per-task limit is enforced by the trusted assistant.

The family still needs to choose an age-appropriate service, review what
leaves the Mac and decide which files, commands and network connections
the assistant may use. A paid call can return a flawed answer. Payment
does not certify the code or make it safe to run.

## What works today

Taskwell has demonstrated QR funding, bounded assignments, reuse of change
and recovery through Clear402. The Mac mini coding assistant is a proposed
consumer of those interfaces. The example assumes a compatible client and
model offer. It does not establish support in any particular coding product
or remove that product's own access requirements.

A useful pilot would let the family see the price before starting, interrupt
a purchase and recover it once, reach the task limit without drawing extra
funds, then keep playing the finished game with the network disconnected.
