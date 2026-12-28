# 016 — Clear402 Funding Gateway

**Opt-in Clear402 pilot · Taskwell and SmartThing**

One [funding API](api-reference/funding.md) can serve credits from several
Clear mints. A client can look up which credits support a QR top-up and
which support refreshing change. Each balance stays separate.

Clear402 can issue a QR request for up to **100,000 Inference Credits**
from Clear Brazil. Other credit types support up to 1,000. A receiving app
can set a lower balance limit. The amount loaded and the amount an agent
can spend on one answer are separate decisions.

Taskwell uses this approach for Clear Brazil Inference Credits. A second
mint could offer ImagineIF Credits through the same API, starting with
refresh and adding QR payments when its receiver is ready. Each mint
and credit must be enabled explicitly.

[Taskwell](https://taskwell.safebox.dev/) has 75 Inference Credits left.
You want to add another 100 before assigning your next project. You select
**Top Up**, scan a QR code with OakGate and approve the transfer.

Clear402 handles the payment request while Taskwell manages the assignment.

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

An app can **request a payment, check its status and collect a token**
through the same service it uses to buy inference. Clear handles incoming
payments. The app keeps the tokens between purchases.

A device can also use [optional token operations](api-reference/funding.md#optional-token-operations).
Imagine a SmartThing display with eight credits. It could set aside one
to give away and keep seven for future briefings. It can also refresh a
token or check whether individual notes are spent. If the connection
drops during a split, the device can retrieve the same pair within 24
hours using its saved request and private retry key.

That simplicity requires trust. A gateway handling a token can spend it.
Developers who already have a token could continue to
[pay directly and keep the change](milestone-015.md).

[Read the implementation and recovery design](https://github.com/trbouma/clear402/blob/main/docs/016-clear402-funding-gateway.md)
