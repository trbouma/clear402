# 015 — Enabling Funded Agents in Third-Party Harnesses

**What should happen when an AI agent has almost finished a job and the last paid answer never arrives?**

That happened while [Taskwell](https://taskwell.safebox.dev/) was writing
a business plan. Taskwell is our **reference implementation** for funded
agents. It organizes work, buys individual answers through Clear402 and
keeps track of the change. We use real assignments to find out what
other agents will need, too.

## Two assignments, one allowance

We started with ten Inference Credits. A weekend getaway plan used four.
Taskwell carried the six remaining credits into a coffee shop business
plan. Four calls later, it had a plan and three drafts. Then the final
answer stalled.

The last two credits were in one token. Taskwell held that token aside
while we checked the payment. We could still read the drafts. Once we
raised the model’s response limit, Taskwell resumed the same purchase,
finished the report and kept one credit in change.

**The lesson for any agent is simple.** It needs to save both its place
in the work and its place in the payment. Taskwell remembers which draft
comes next. Clear402 lets it recover the purchase without paying twice.

[Read the live Taskwell account](https://github.com/trbouma/taskwell/blob/main/website/milestone-002.md)

## How we test the next requirement

We start with a job in Taskwell, such as checking a venue’s capacity
before recommending it. Can the agent ask a tool for the capacity, use
the result and still stay within budget? We want to test that sequence
through Clear402 and then try it in another agent. Support for those
tool calls is still proposed.

## One way to buy a second opinion in three different agents

Imagine a volunteer planning a community barbecue. The group wants to
pay for an independent review of the plan. The volunteer wants to keep
using the assistant they already know.

[Goose](https://goose-docs.ai/docs/tutorials/custom-extensions/),
[Codex CLI](https://developers.openai.com/codex/mcp/) and
[Claude Code](https://code.claude.com/docs/en/mcp) all support the
**Model Context Protocol (MCP)**. It gives an assistant a standard way
to find and use tools. An MCP server is the program that provides them.

We propose a single **Clear402 MCP server** that could run on the
volunteer’s computer. Once connected to their assistant, it would let
them ask for a review in ordinary language.

> Check our barbecue plan for anything we missed. Spend at most three
> credits on independent reviews.

The volunteer would approve the spending limit and the summary to share
outside the conversation. The server would check available offers, pay
for each approved review and save the change. The assistant would see
the review and how much it cost. The volunteer would never need to paste
a payment token into the chat.

## Ten credits available, three approved

The group gives the volunteer ten prepaid credits. The volunteer sets
aside up to three for this assignment. At one credit per review, the
agent could ask three questions.

| What the agent asks | Balance after the answer |
| --- | ---: |
| Have we missed any supplies? | 9 credits |
| Do any volunteer shifts overlap? | 8 credits |
| What still needs a decision? | 7 credits |

For the first review, the payment software sends a ten-credit token.
The provider returns the answer and a new nine-credit token. The software
saves that change for the next question. After three reviews, the agent
stops spending. The volunteer can use the seven remaining credits on
another assignment, even with a different provider that accepts them.

The spending limit controls how much the agent may buy. The provider
still receives the whole token on each purchase. A sponsor who wants
to put only three credits at risk can issue a separate three-credit token.

## What would the credits pay for?

The allowance would cover the independent reviews. The assistant’s usual
model would still plan the work and assemble the final answer under its
existing billing arrangement. Paying for those steps with credits would
require a separate integration with each assistant’s model provider.

!!! note "What works today?"
    Taskwell already runs funded assignments through Clear402. The common
    MCP server and tests with Goose, Codex and Claude Code are proposals.
    The first test would check that all three can buy the same review and
    recover it after a connection drops without paying twice.

[Read proposal 015](https://github.com/trbouma/clear402/blob/main/docs/015-enabling-funded-agents-in-third-party-harnesses.md){ .md-button .md-button--primary }
[How providers sell credits](provider-guide.md){ .md-button }
[How the Agent SDK works](milestone-007.md)
