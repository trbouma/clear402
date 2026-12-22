# Funded Agent Harness Integration and Autonomous Task Execution

**What could an AI assistant accomplish with 100 sats?**

Imagine starting Monday with a short briefing on three projects you
follow. It tells you what changed, why it matters and which question
deserves your attention. Every finding links to the work behind it.
At the bottom of the report, you can see what it cost to produce.

That’s the demonstration we’re planning for Clear402. We’ve already
[paid for three answers with one digital cash token](milestone-008.md).
The next step is to give the assistant an assignment and let it decide
which questions are worth paying for.

## The assignment

> Look back over the past week in Clear, Safebox-Acorn and OakGate.
> Find the most important change and explain what it means for the
> other projects. Show your sources. You have 100 sats to spend.

A sat is a small unit of bitcoin. The sponsor gives the assistant one
digital cash token worth 100 sats. The rest of the sponsor’s wallet
stays out of reach.

## A decision worth 22 sats

Suppose a developer reports a change to how a wallet handles payments.
The assistant finds a related update in OakGate. Do the two changes fit
together, or do they just sound similar?

The assistant can read the public records and follow a link from its
approved list. If it needs help comparing the changes, it can pay for
another AI answer. If the evidence is already clear, it can skip that
purchase and go straight to writing.

Here’s how the longer path could work at 21 sats per answer and a
one-sat fee each time.

| What the assistant does | Sats left |
| --- | ---: |
| Reads public updates from all three projects | **100** |
| Asks which changes deserve a closer look | **78** |
| Assesses the most important finding | **56** |
| Buys a second opinion on the connection | **34** |
| Drafts the briefing and saves it with source links | **12** |

**Skipping the extra comparison would leave 34 sats.** The assistant
doesn’t have to spend the entire budget to finish the job. These figures
illustrate the proposed workflow. We haven’t run this assignment yet.

## What is LangGraph doing?

An **agent harness** is the software that keeps track of a job. Think
of the difference between answering a question and remembering what
still needs to be checked before a report is ready.

We’ve chosen [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
for the first example. It will keep the task moving, remember decisions
and pause when the assistant needs help. The Clear402 Python client will
check the price, pay for each answer and keep the change. Local tools
will look up public records and save the report.

## What happens when the money runs out?

If the assistant can’t afford the next required answer, it saves its
progress and asks the sponsor what to do. The sponsor can stop there
or supply more funds. If a payment is still being confirmed, the
assistant must resolve it before asking for more money.

The spending limit is only one safeguard. The assistant can read the
approved public repositories and write a local briefing. It has no
permission to change those projects or publish the report.

The goal is a pair of files you can inspect together — **the briefing
and a record of what it cost**.

[See the live Bitcoin test](milestone-008.md){ .md-button .md-button--primary }
[See the Clear credit test](milestone-007.md){ .md-button }

[Read the technical design for 009](https://github.com/trbouma/clear402/blob/main/docs/009-funded-agent-harness-integration-and-autonomous-task-execution.md)
