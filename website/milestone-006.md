# Walletless Funded Agents

**Give an agent a budget. All it needs is a token.**

Imagine giving a research assistant three credits to work through a report.
It needs a translation, a summary and a comparison. Each costs one credit.
Could the assistant buy all three with a single digital token, without
setting up a wallet?

The idea is simple. **The change from one purchase pays for the next.**

## Follow the three credits

| Task | Assistant hands over | Service keeps | Assistant gets back |
| --- | ---: | ---: | --- |
| Translate a paragraph | 3 credits | 1 credit | A new 2-credit token |
| Summarize the report | 2 credits | 1 credit | A new 1-credit token |
| Compare the findings | 1 credit | 1 credit | No change. The budget is spent. |

After the translation, the assistant can stop and save the two-credit
token. It can also take it to another service that accepts those credits
and offers change. After the third task, it must ask you for more funds
before buying another answer.

## What makes it walletless?

You use a wallet to give the assistant its starting budget. The service
uses a wallet to collect its fee and make change. In between, the
assistant’s software needs a secure place to keep its current token and
a record of any unfinished purchase. It can use an ordinary web request
to pay. It needs no account with the AI provider.

If the connection drops, the assistant must finish recovering that
purchase before starting another. Otherwise, it could try to pay twice
with the same money.

## Would you trust the person making change?

A digital token can be copied. The service that handed back two credits
could keep a copy and spend it first. This matters even when the next
answer costs only one credit.

Suppose the assistant stops after the translation. It has four ways to
handle the two credits overnight.

| Choice | What happens to the two credits? |
| --- | --- |
| Keep the change | The assistant can pay again immediately. The service might still have a working copy. |
| Ask the mint for a replacement | The service’s copy stops working after the exchange. The assistant trusts the mint with the new token. |
| Use a small program on the device | The program exchanges the token while keeping the new spending secrets private from the mint. |
| Put the change in a wallet | The wallet makes the same private exchange and manages the balance for future payments. |

The middle two options are proposals. A wallet can already perform the
exchange. A successful exchange preserves both credits, but whoever spends
the old token first wins. Refreshing after each purchase shortens that
risk. Waiting until the session ends leaves the service more time to
spend a copy.

[Explore mint-assisted token refresh in Clear](https://trbouma.github.io/clear/token-refresh/)

## What have we tried?

In a live test, an agent handed over **10 Inference Credits** from Clear
Brazil for one AI answer. The service charged **1** and returned **9**.
We put the change into the agent’s wallet and checked with the mint that
all nine credits were available.

The next experiment is to skip that wallet step and use the returned
token directly for another answer. The three purchases above illustrate
how that would work.

[How payment with change works](milestone-005.md){ .md-button }
[Who funds the agent?](milestone-004.md){ .md-button }

[Read design brief 006](https://github.com/trbouma/clear402/blob/main/docs/006-walletless-funded-agents.md)
