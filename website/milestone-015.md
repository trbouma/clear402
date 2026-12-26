# 015 — Enabling Funded Agents in Third-Party Harnesses

**Give an agent a prepaid token. It can buy an answer and use the change
to pay for the next one.**

## How one purchase works

A writing assistant has ten Inference Credits in a single token. It finds
a provider that accepts those credits and offers a review for one credit
with no fee.

1. The assistant’s software sends the draft and the ten-credit token directly to Clear402.
2. Clear402 returns the review and a new token worth nine credits.
3. The software saves the new token for the next purchase. The old one is spent.

The user can buy that review without opening a Clear402 account or
requesting an API key. The software keeps the token private, outside
the conversation. Anyone with a copy could spend it.

**Direct payment is the preferred approach.** Developers can use the
[HTTP API](api-reference/overview.md#pay-with-x-cashu-and-get-change)
or the [Python Agent SDK](milestone-007.md), which helps save the change
and recover interrupted payments.

## How Taskwell put this to the test

[Taskwell](https://taskwell.safebox.dev/) is our reference implementation.
We use real assignments to discover what a funded agent needs. One of
the most useful lessons came when the last answer failed to arrive.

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

## How much can the agent spend?

A user with ten credits can approve just three one-credit reviews. The
agent must stop after the third, even with seven credits left. Because
the provider receives the full token on the first purchase, a sponsor
who wants to expose only three credits can supply a separate three-credit
token at the outset.

## When would MCP help?

Some assistants already know how to call external tools but have no
built-in way to save a payment token and replace it with change. The
**Model Context Protocol (MCP)** is a standard way to connect those
assistants to tools.

An optional local tool could let someone using
[Goose](https://goose-docs.ai/docs/tutorials/custom-extensions/),
[Codex CLI](https://developers.openai.com/codex/mcp/) or
[Claude Code](https://code.claude.com/docs/en/mcp) buy a second opinion.
The tool would make the same direct purchase and keep the change on
the user’s computer. It would require no additional Clear402 API key.

This adapter is a proposal. The credits would pay for the second opinion.
The assistant’s usual model would continue under its existing billing
arrangement.

[Read architecture brief 015](https://github.com/trbouma/clear402/blob/main/docs/015-enabling-funded-agents-in-third-party-harnesses.md){ .md-button .md-button--primary }
[How providers sell credits](provider-guide.md){ .md-button }
[How the Agent SDK works](milestone-007.md)
