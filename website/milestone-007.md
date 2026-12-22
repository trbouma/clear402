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

## Follow the budget

| The assistant’s task | What the payment software does | Credits left |
| --- | --- | ---: |
| Start the assignment | Accept one token worth two credits. | **2** |
| Summarize the report | Pay two credits for a one-credit answer and collect one in change. | **1** |
| Prepare for the next question | Exchange the change at the issuing mint for a fresh token at no cost. | **1** |
| Compare the findings | Spend the fresh token on the second answer. | **0** |
| Investigate a new lead | Pause and ask for more funding. | **0** |

The assistant can explain why another question matters. It cannot reach
into your wallet to pay for it. You can give it another credit or decide
the work is finished.

## What happens if the connection drops?

Suppose the service took payment but the answer never reached the
assistant. The SDK saves the unfinished purchase and pauses spending.
The harness can resume the same step using a private recovery key the
SDK saved before payment. If the connection dropped while exchanging
change, the SDK resumes that exchange without buying the answer again.

## What works today?

In a [live test with Clear Brazil](milestone-006.md), a small program
bought two Mistral answers with two Inference Credits. It refreshed its
change directly with the mint between purchases. The seven credits left
in the sponsor’s wallet stayed there.

The **experimental Python client** packages this workflow for developers.
In a separate test with a disposable Clear mint and simulated answers,
we interrupted the return of fresh change. The client recovered it after
restart, completed the second purchase and paused at zero. One more
credit let the assistant buy a third answer.

[Install the Python client and try the example](https://github.com/trbouma/clear402/blob/main/sdk/README.md).
A local proxy and integration with a third-party harness remain future work.

[From one account to none](policy-briefs/accountless-inference.md) explores
what portable payments could mean for buyers, compute providers and brokers.

[Follow the live two-credit test](milestone-006.md){ .md-button .md-button--primary }
[How funded agents work](milestone-004.md){ .md-button }

[Read design brief 007](https://github.com/trbouma/clear402/blob/main/docs/007-clear402-agent-sdk-and-agent-harness-integration.md)
