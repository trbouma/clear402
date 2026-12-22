# Payment with Change for Funded Agents

**What if your AI assistant has a ten-credit token and the answer costs one?**

Imagine giving a research assistant ten credits to compare two reports.
It finds a service that will translate a paragraph for one credit.
The assistant has enough to pay, but its wallet holds the whole budget
in one digital token.

At a shop, you would hand over a banknote and expect change. An assistant can now do
the same on a Clear402 service that explicitly offers change.

!!! note "Check the offer first"
    This feature is optional and off by default. Only the agent API can
    return change. In the browser, keep paying the exact amount.

## One translation, nine credits back

Suppose the assistant uses Inference Credits from Clear Brazil. It checks
the price and confirms the translator offers change. Here is where the
ten credits would go.

| Step | Assistant’s wallet | Translator receives | Analyst receives |
| --- | ---: | ---: | ---: |
| Start with one digital token | 10 | 0 | 0 |
| Pay 10 for a translation and receive 9 back | 9 | 1 | 0 |
| Spend 2 on analysis with another provider | 7 | 1 | 2 |

**The assistant can take the nine credits elsewhere.** The translator
returns a new digital token with the answer. Once the wallet accepts it,
the assistant can choose any analyst who accepts those same credits.
The seven credits left after both purchases are still available for
the next task.

## When would you want change?

If the wallet can prepare exactly one credit, it can keep the other nine
safe throughout the purchase. If you already know you want ten translations
from the same service, a prepaid pack may be convenient.

Change helps when the assistant has one larger token and wants to decide
where to spend the rest later. Handing over ten credits also puts all ten
in the provider’s hands until the change comes back. A sponsor could
limit how large a token the assistant may offer, even for a small purchase.

## What if the connection drops?

Imagine the translator has taken payment just as the connection fails.
The assistant needs to recover **both the translation and the nine credits**.
It should be able to repeat the original request, collect the same answer
and change, and add the change to its wallet only once. In a test with a disposable mint, we interrupted the mint’s reply and
restarted the gateway twice. The model ran once. The provider kept one
credit and the assistant recovered nine.

In a second live test, the assistant exchanged its change at Clear Brazil
and used the replacement to buy another answer.
[See how the walletless agent paid twice](milestone-006.md).

[How to request and recover change](api.md#payment-with-change)

[How funded agents work](milestone-004.md){ .md-button }
[How to pay today](payments.md){ .md-button }

[Read the 005 design brief](https://github.com/trbouma/clear402/blob/main/docs/005-payment-with-change.md)
