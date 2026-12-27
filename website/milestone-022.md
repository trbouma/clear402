# 022 — Funded Subagents and the Distribution of Purchasing Power

**Fund the task. Don’t delegate the account.**

Imagine asking an AI assistant to build a prototype. It puts one helper
on research, another on coding and a third on testing. Each helper is
a *subagent*. How much of your AI budget should each one be able to spend?

## Give each helper an allowance

In this proposed design, the assistant gives each helper a separate
digital token loaded with credits. A helper can use it to buy an answer
from a service that accepts those credits. The service sends back the
answer and the change. The helper can use that change for the next step
without ever receiving the provider’s API key.

Here’s how a project with 100,000 credits might finish.

| Helper | Allowance | Spent | Change returned |
| --- | ---: | ---: | ---: |
| Research | 20,000 | 16,000 | 4,000 |
| Coding | 50,000 | 42,000 | 8,000 |
| Testing | 30,000 | 18,000 | 12,000 |
| **Total** | **100,000** | **76,000** | **24,000** |

The assistant now has **24,000 credits** for another round of work.
If the coding helper needs more, it can explain what remains and ask
for a top-up. The other helpers keep their own budgets.

## What works today?

We watched [Goose](milestone-018.md) build an Inference Cost Calculator
using Qwen3 Coder through OpenRouter. Goose started with **38,656 Inference
Credits**. Over six calls it spent **37,388** and had **1,268 left**.
The balance appeared automatically after responses. All six charges
matched the amount that came out of the allowance.

That was one agent. The [Funding Gateway](milestone-016.md) also supports
splitting a token into smaller amounts. The next experiment is to give
two helpers separate allowances and collect their change reliably.
The larger project budget above is illustrative. Each service sets
limits on how much it can split at once.

## What happens if a helper disappears?

Think of handing someone cash for supplies. They can spend what you
handed them. You cannot assume you will get the change back if they
disappear. Anyone who copies a token may spend it, so the software
must keep each allowance private and verify returned funds before
counting them. Access to files and tools still needs its own safeguards.

[See how a provider sells inference](milestone-021.md){ .md-button .md-button--primary }
[Read the full brief](https://github.com/trbouma/clear402/blob/main/docs/022-funded-subagents-and-the-distribution-of-purchasing-power.md){ .md-button }
