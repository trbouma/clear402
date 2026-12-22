# The Clear402 Architectural Boundary

**An application decides what work to do. Clear402 lets it buy an AI answer.**

Imagine two teams building different products. One helps a shopkeeper
translate a product description. The other helps a researcher decide
which papers to read. Both need an AI model, a price they can check
and a way to pay.

They can use the same Clear402 service without agreeing on how their
applications should work.

## Who decides what?

| The application decides | Clear402 and its payment client handle |
| --- | --- |
| Which question is worth asking | Show available models and prices |
| Which offer fits the budget | Check the price and applicable fees before paying |
| How to use or verify the answer | Deliver the answer and account for the payment |
| Where to resume an interrupted task | Recover the original purchase without buying it twice |
| Whether to ask for more money | Report when the next purchase is unaffordable |

The person funding the work decides how much money to supply. The
application developer decides which files the assistant may read,
which tools it may use and whether anyone must approve its actions.

## What happens to the last 11 sats?

In our [live Bitcoin test](milestone-008.md), an assistant started with
77 sats and bought three answers. Each cost 21 sats plus a one-sat fee.
The payment client kept the remaining 11 sats and blocked a fourth
purchase.

That’s where the boundary becomes visible. A translation app could
show the three finished translations. A research assistant could save
its place and ask whether to continue. The same payment result leaves
each developer free to choose what happens next.

## Where LangGraph fits

An **agent harness** is software that organizes an assistant’s work,
remembers progress and decides when to use tools.
[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
is one example. We could use it to check that an assistant can buy an
answer and recover it after an interruption, just as a short Python
script can.

That would be an interoperability test. Developers can choose their
own harness, use the Python client directly or work with the HTTP API.
The [Clear credit](milestone-007.md) and [Bitcoin](milestone-008.md)
tests already demonstrated paid inference with the standalone client.
A LangGraph test remains a proposal.

[Explore the HTTP API](api.md){ .md-button .md-button--primary }
[Read the Python SDK guide](https://github.com/trbouma/clear402/blob/main/sdk/README.md){ .md-button }

[Read architecture decision 009](https://github.com/trbouma/clear402/blob/main/docs/009-funded-agent-harness-integration-and-autonomous-task-execution.md)
