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

**A private prototype now does this with simulated credits.** Goose
used its standard OpenAI connection to discover Qwen3 Coder, request
a tool and display an answer. Clear402 kept the change between calls.
The pilot is disabled by default.

## How the funding page works

1. **Choose an allowance.** On the private Sessions page, enter the number
   of Clear Brazil Inference Credits you want the assistant to spend.
2. **Save both keys.** Your browser creates them. Save them separately in
   a password manager before asking for a QR code. Clear402 holds the
   funds, and the page forgets your keys when you leave.
3. **Scan once with OakGate.** Check the mint and amount, approve the
   payment and wait for the session to become active.
4. **Connect the assistant.** Copy the base URL, model ID and Session API
   Key into Goose. Keep the Recovery Key to yourself.

If you leave before payment finishes, reopen Sessions and enter the
Recovery Key to check the same payment. Avoid paying twice. If you lose
the Session API Key, the Recovery Key still lets you collect the balance.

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

In this example there are no mint fees. You close the session with
your Recovery Key. **New spending stops immediately**, including any
requests waiting in line. A purchase already underway can finish.
Clear402 then returns the remaining 37,000 credits as a
[Credit Key](milestone-025.md) you can accept in OakGate.

## What if the connection drops?

Keep your Recovery Key. If a payment was interrupted, you can use it
to check the balance and settle the outstanding purchase without asking
the model for another answer. Once the session is closed, you can request
the same refund again.

We tested this with OakGate’s scan handler and a simulated wallet and
mint. A session started with 75 credits and spent five. OakGate accepted
the 70-credit refund in Bech32m format. When we retrieved it again as
cashuB, OakGate recognized the same credits as already spent.

## Who do you trust with the funds?

Today, our modified version of Goose holds its own digital cash. After
each purchase it saves a new Credit Key containing the change.

With a funded session, **Clear402 would hold that digital cash for you**.
That makes the assistant simpler, but you depend on the operator to
protect the funds and return them. Keep both keys private. Someone who
copies the spending key could use up the allowance. Someone who copies
the Recovery Key could take the change.

## What happened when we tried it?

Our [earlier Goose tests](milestone-026.md) used a custom payment
integration. This time we selected the built-in OpenAI provider and
gave it a Session API Key. We used a simulated model and wallet.

Goose started with **75 credits**. It made a background request,
received a tool call to read a sample greeting, then returned that
greeting to get the final answer. The three calls cost five credits
each. The funder could collect **60 credits** with the Recovery Key.

One instruction can lead to several paid calls. Clear402 settles each
one before sending the answer in the streaming format Goose expects.
That means waiting for the complete answer before the first words
appear. If delivery is interrupted, check the balance before trying
again. Goose did not supply a retry identifier in this test, so
repeating the prompt could pay for another answer.

Live testing with OpenRouter and real credits is still ahead.

[How Credit Keys work](milestone-025.md){ .md-button .md-button--primary }
[Read the technical proposal](https://github.com/trbouma/clear402/blob/main/docs/029-ecash-backed-ephemeral-api-sessions.md){ .md-button }
