# 016 — Clear402 Funding Gateway

**Opt-in Clear402 pilot · Proposed Taskwell integration**

Clear402 now has a [funding API](api-reference/funding.md) for Clear
Brazil Inference Credits. It is off by default. Taskwell still uses its
own inbox. This example shows how the new gateway could replace it.

[Taskwell](https://taskwell.safebox.dev/) has 75 Inference Credits left.
You want to add another 100 before assigning your next project. You select
**Top Up**, scan a QR code with OakGate and approve the transfer.

Taskwell already lets you do this. The proposal changes how much work an
app developer has to do to offer that button.

## Follow the 100 credits

| What you see in Taskwell | What happens behind the screen |
| --- | --- |
| **Scan to pay** | Taskwell asks Clear402 for a payment request. Clear Brazil prepares the QR details for 100 Inference Credits. |
| **Payment in transit** | OakGate sends the credits. The mint checks that they match the request and have yet to be spent. |
| **100 credits received** | Taskwell collects a fresh token through Clear402 and saves it. Your working balance is now **175 credits**. |

The QR code lets someone pay. Taskwell keeps a separate private credential
to collect the result. If the connection drops after payment, Taskwell
can recover the same token without asking you to pay again.

## One token for the next assignment

Taskwell could keep two tokens worth 75 and 100, or ask the mint through
Clear402 to combine them into **one token worth 175**. All 100 incoming
credits came from OakGate. The transfer leaves the total number of
credits in circulation unchanged.

You still decide when to start work and how much Taskwell may spend.
For a model that accepts the full token and charges one credit with no
fee, the first answer would come back with **174 credits in change**.

## What an app developer gains

Today Taskwell runs a payment inbox and connects directly to the mint.
With the proposed gateway, an app could **request a payment, check its
status and collect a token** through the same service it uses to buy
inference. Clear would handle incoming payments. The app would keep
the tokens between purchases.

That simplicity requires trust. A gateway handling a token can spend it.
Developers who already have a token could continue to
[pay directly and keep the change](milestone-015.md).

[Read the implementation and recovery design](https://github.com/trbouma/clear402/blob/main/docs/016-clear402-funding-gateway.md)
