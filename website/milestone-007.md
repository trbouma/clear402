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

The proposed Clear402 Agent SDK is a small set of tools developers could
add to that software. It would check prices, pay for answers, collect
change and keep the money out of the conversation.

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
assistant. The SDK would remember the unfinished purchase and use its
private recovery key to retrieve the result. It would pause spending
while the outcome is uncertain. The same rule applies if the connection
drops while exchanging change.

## What works today?

In a [live test with Clear Brazil](milestone-006.md), a small program
bought two Mistral answers with two Inference Credits. It refreshed its
change directly with the mint between purchases. The seven credits left
in the sponsor’s wallet stayed there.

The research assignment above illustrates how a harness could use that
capability. **The reusable SDK is a proposal.** We plan to start with a
Python client for developers who can plug it into their harness. A later
local proxy could serve applications that let users configure an AI
service address.

[From one account to none](policy-briefs/accountless-inference.md) explores
what portable payments could mean for buyers, compute providers and brokers.

[Follow the live two-credit test](milestone-006.md){ .md-button .md-button--primary }
[How funded agents work](milestone-004.md){ .md-button }

[Read design brief 007](https://github.com/trbouma/clear402/blob/main/docs/007-clear402-agent-sdk-and-agent-harness-integration.md)
