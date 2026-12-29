---
title: Ecash-Backed Ephemeral API Sessions
description: A proposed way to give an existing AI assistant a prepaid allowance while keeping the right to collect its change.
---

# 029 — Ecash-Backed Ephemeral API Sessions

**Could you give someone an AI allowance as easily as sharing an API key?**

Imagine your nephew wants to make a game on his Mac mini. His coding
assistant already has fields for a provider address and an API key.
You want to pay for the project, keep your own account private and
collect whatever he doesn’t spend.

A temporary prepaid session could do that. **The first prototype is
private.** Tests with simulated credits cover making a deposit, checking
the balance, discovering compatible models and getting the credits back. Paying for AI answers with
a Session API Key is still planned.

## One allowance, two keys

You would set aside 100,000 Inference Credits from your OakGate wallet.
Before transferring them, you would save a **Recovery Key** somewhere
private. Once Clear402 confirms the deposit, you could give your nephew
the **Session API Key** and the provider address.

| Who holds the key? | What can they do? |
| --- | --- |
| Your nephew’s coding assistant | Check the balance and buy answers until the allowance runs out or you close the session. |
| You, with the Recovery Key | Check the balance, stop further spending and collect the remaining credits. |

The assistant could ask for code, save a file with permission and ask
for help fixing a bug. It would keep using the same API key. Clear402
would keep the change from each purchase ready for the next one.

## Where does the change go?

Suppose the game is finished after **63,000 credits** of work.

| Session activity | Inference Credits |
| --- | ---: |
| You put in | 100,000 |
| The assistant spends | 63,000 |
| You collect in OakGate | **37,000** |

In this example there are no mint fees. You would close the session
with your Recovery Key. Once any purchase in progress settles, Clear402
would return the remaining 37,000 credits as a [Credit Key](milestone-025.md)
you could accept into OakGate. The assistant’s API key would stop working.

## Who do you trust with the funds?

Today, our modified version of Goose holds its own digital cash. After
each purchase it saves a new Credit Key containing the change.

With a funded session, **Clear402 would hold that digital cash for you**.
That makes the assistant simpler, but you depend on the operator to
protect the funds and return them. Keep both keys private. Someone who
copies the spending key could use up the allowance. Someone who copies
the Recovery Key could take the change.

## What still needs to be proven?

[Goose has already bought answers with credits](milestone-026.md) and
[used our own GPU to build a timer](milestone-027.md). Those tests used
a version of Goose we modified.

In a local test, Goose’s **standard OpenAI connection** used a Session
API Key to retrieve the list of compatible coding models. Goose then
asked for a streamed answer. Clear402 stopped there, without spending
any credits.

The next step is to deliver an answer, handle tool calls and return
the right change even if the connection drops.

[How Credit Keys work](milestone-025.md){ .md-button .md-button--primary }
[Read the technical proposal](https://github.com/trbouma/clear402/blob/main/docs/029-ecash-backed-ephemeral-api-sessions.md){ .md-button }
