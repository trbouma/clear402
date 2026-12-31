# Clear402 Agent SDK and Agent Harness Integration

**Give an agent a task and a budget. Let it get to work.**

Imagine asking a research assistant to summarize a report and compare
its findings with last year’s. You give it two credits. Each AI answer
costs one. Halfway through, the assistant discovers a third question
worth asking. Who decides whether to spend more?

**You do.** The assistant can finish the two paid steps. It needs to
come back to you before it can buy a third answer.

## Where the spending decision belongs

An **agent harness** is the software that runs the assistant. It keeps
track of the task, calls AI models and decides what to do next. That
makes it a useful place to check the price before each purchase.

The Clear402 Agent SDK is a small Python package that developers can
add to that software. It checks prices, pays for answers, collects
change and keeps payment details out of the conversation.

## Two paid answers and a third request

On **21 December 2026**, we tried this spending limit with the Python
SDK on [Clear402](https://compute.safebox.dev). The sponsor had seven
Inference Credits from Clear Brazil and gave the agent two. Each answer
from Mistral cost one credit.

We asked what limits a funded agent’s spending. Mistral replied,

> A funded agent's spending is limited by the amount of funds allocated to it.

The next question asked how many credits would remain after buying two
answers. Mistral said **0**. Then we tried to buy one more.

| What happened in the live test | Agent credits left |
| --- | ---: |
| The sponsor gave the agent a single token worth two credits. | **2** |
| Clear402 took one credit for the first answer and returned one in change. | **1** |
| Clear Brazil exchanged the change for a fresh token at no cost. | **1** |
| The SDK spent that token and waited for confirmation of the second payment. | **0** |
| The SDK stopped the third request before it reached the service. | **0** |

**The sponsor still had five credits.** The agent could spend only the
two it received. Buying another answer required a new funding decision.

We also reopened the agent’s saved budget after each purchase and asked
for the same result again. Both answers came back from local storage
without another charge. The agent needed neither a wallet of its own
nor a customer API key.

## What happens if the connection drops?

Suppose the service took payment but the answer never reached the
assistant. The SDK saves the unfinished purchase and pauses spending.
The harness can resume the same step using the private retry key
(`Idempotency-Key`) the SDK saved before payment. If the connection dropped while exchanging
change, the SDK resumes that exchange without buying the answer again.

## What we tested separately

With a disposable Clear mint and simulated answers,
we interrupted the return of fresh change. The client recovered it after
restart, completed the second purchase and paused at zero. One more
credit let the assistant buy a third answer.

The experimental Python SDK builds on the [earlier walletless test](milestone-006.md).
A local proxy and integration with a third-party harness remain future work.

[From one account to none](policy-briefs/accountless-inference.md) explores
what portable payments could mean for buyers, compute providers and brokers.

[Install the Python SDK](https://github.com/trbouma/clear402/blob/main/sdk/README.md){ .md-button .md-button--primary }
[How funded agents work](milestone-004.md){ .md-button }

[Read the technical report for 007](https://github.com/trbouma/clear402/blob/main/docs/007-clear402-agent-sdk-and-agent-harness-integration.md)
