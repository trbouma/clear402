# Payment with Change for Funded Agents

**What if your AI assistant has a ten-credit token and the answer costs one?**

Imagine giving a research assistant ten credits to compare two reports.
It finds a service that will translate a paragraph for one credit.
The assistant has enough to pay, but its wallet holds the whole budget
in one digital token.

At a shop, you would hand over a banknote and expect change. We want to
explore whether an assistant could do the same when it buys a service online.

!!! note "A proposed pilot"
    Clear402 currently accepts exact-value tokens. Keep sending the quoted
    amount. The return of change described here is a design for a future pilot.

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
and change, and add the change to its wallet only once. Proving that works
after a restart is a condition for trying this with real funds.

[How funded agents work](milestone-004.md){ .md-button }
[How to pay today](payments.md){ .md-button }

[Read the 005 design brief](https://github.com/trbouma/clear402/blob/main/docs/005-payment-with-change.md)
