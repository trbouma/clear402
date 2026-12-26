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

## Where Taskwell fits

An **agent harness** organizes an assistant’s work and remembers its
progress. Taskwell uses [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
to coordinate assignments. We use Taskwell to discover what a funded
agent needs and check which requirements other harnesses can share.

Developers can use the Python client or the HTTP API with their own
workflow. [Explore the Taskwell example and proposed MCP tests with Goose, Codex and Claude Code](milestone-015.md)
to see how the same payment features can serve different applications.

[Explore the HTTP API](api.md){ .md-button .md-button--primary }
[Read the Python SDK guide](https://github.com/trbouma/clear402/blob/main/sdk/README.md){ .md-button }

[Read architecture decision 009](https://github.com/trbouma/clear402/blob/main/docs/009-funded-agent-harness-integration-and-autonomous-task-execution.md)
