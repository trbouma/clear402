---
title: Ecash-Backed Ephemeral API Sessions
description: See how Goose Desktop switched from Google Gemini to self-hosted Qwen using the same Session API Key and spending the change from one prepaid balance.
---

# 029 — Ecash-Backed Ephemeral API Sessions

**One Session API Key. One prepaid balance. A choice of models and providers.**

We used Google’s Gemini 3.1 Flash-Lite to build a Daily Dashboard in
unmodified Goose Desktop. Then we selected Qwen3 8B on Boumster, our
own server, and gave it the same assignment. We kept the same Clear402
address and key. There was no balance transfer or top-up.

**The first Qwen call spent the change from Gemini.** Gemini left
94,869 Inference Credits. Qwen’s first four output tokens cost two
credits, leaving 94,867 at that point. Those two credits covered just
the first call of the new run.

We chose the model in Goose. An agent can also make that choice before
each call. It might pick a local model for a private draft and ask a
cloud model to review a public example. The agent decides what to share
with each provider.

## What did the dashboard cost?

We asked Goose to make a single web page with a live clock, today’s date,
a quotation, a three-item checklist and a light/dark switch. We selected
**Gemini 3.1 Flash-Lite** and kept our existing prepaid Session API Key.
Goose ran the tools on our computer. Clear402 sent the requests directly
to Google and deducted each charge from our prepaid balance.

The Gemini assignment took nine calls. Gemini processed 31,384 input tokens,
including 3,968 it could reuse from its cache. Both kinds of input were
free under this offer. Every output token cost one Inference Credit.

| Daily Dashboard · 29 December 2026 | Inference Credits |
| --- | ---: |
| Starting balance | 96,633 |
| Nine calls producing 1,764 output tokens | 1,764 |
| **Available for the next assignment** | **94,869** |

All nine charges matched the receipts on Beelink. No credits remained
reserved. That left the full 94,869 credits ready for the switch to Qwen.

The dashboard still had two rough edges. It showed the same quotation
each day and forgot which tasks we checked when we reloaded the page.

## A second example · Retro Digital Clock

We asked Goose to build a clock in a single HTML file with glowing
digits, a 12/24-hour switch and a choice of green, amber or cyan.
We used the desktop app exactly as shipped. We pasted a prepaid
Session API Key into its usual API key field and selected `qwen3:8b`.

Clear402 handled the payments. Qwen3 8B ran on Boumster, our own
[Ollama server](milestone-027.md). Goose needed no payment plugin,
wallet or OpenRouter key.

## What did the clock cost?

One assignment led to four model calls, two of which asked Goose to
use tools. Each call drew from the same allowance.

| Retro Digital Clock · 29 December 2026 | Inference Credits |
| --- | ---: |
| Starting balance | 8,525 |
| Four charges · 3 + 55 + 608 + 55 | 721 |
| **Available for the next assignment** | **7,804** |

The model read 8,114 input tokens for free and produced 1,441 output
tokens. Boumster’s rate was one credit per two output tokens, rounded
up for each call. For example, the first five output tokens cost three
credits. After the last call, no credits remained reserved.

Goose started two requests in the same second. Clear402 settled the
purchases one at a time. All four finished without a reported conflict
or timeout.

## Which models can my credits buy?

**The credit you choose determines which models your Session API Key can use.**
When we offered Qwen3 8B on Boumster for a second type of credit, we
checked what a client could discover with a newly funded key.

| Session funded with | Available models during the test |
| --- | --- |
| Inference Credits from Clear Brazil | Qwen3 Coder through OpenRouter, Gemini 3.1 Flash-Lite and Qwen3 8B on Boumster |
| ImagineIF Credits from Clear | Qwen3 8B on Boumster |

We scanned a QR code in OakGate and paid **one ImagineIF Credit**.
When we asked Clear402 for the model list using that Session API Key,
it returned just `qwen3:8b`. Checking the list cost nothing. We closed
the session without asking the model a question and received **the full
credit back** as a transferable Credit Key.

The same model can have different prices. On Boumster, a 400-token
answer costs **2 ImagineIF Credits** or **200 Inference Credits**.
Input is free and each answer rounds up to whole credits. These prices
apply to this offer and do not set an exchange rate between credits.

You can switch between models on your list with the same key. To spend
a different type of credit, open a separate session. Each balance stays
in its original credit.

## Can I fund a key before a model is available?

Yes. A provider can approve a single credit or choose to accept eligible
credits from a trusted Clear mint. With mint discovery enabled, Clear402
checks the mint for new credits about once a minute. A treasurer can issue
a new credit without waiting for a separate funding rule for that credit.

For example, you could paste a Credit Key today, keep the balance in its
own session and check for compatible models later. The mint verifies the
funds. The provider decides which models accept that credit and at what rate.
You can withdraw the balance even if the model list stays empty.

In a local test, we opened a session with **75 ClearCare credits** and
added **10** more. The key showed **85 available** and an empty model list.
Trying to use a model that accepted other credits left all 85 untouched.

The Recovery Key let us close the session and collect the full 85 as a
Credit Key. If you keep a session open and a compatible model becomes
available later, refresh the model list with the same Session API Key.

Check the Sessions page before funding. It tells you when there are no
compatible models. The ClearCare example used simulated funds and does
not promise a future service.

## Try it in Goose Desktop

1. Open [Clear402 Sessions](https://compute.safebox.dev/sessions) and
   choose **Session API Key**. For access to all three models below,
   choose **Inference Credits**. Pay with OakGate or use a matching
   Credit Key. Save the Session API Key and Recovery Key separately.
2. In Goose Desktop, add an **OpenAI Compatible** custom provider.
   Set the API URL to `https://compute.safebox.dev/v1`, leave the base
   path blank and enable streaming.
3. For the dashboard, choose `gemini://gemini-3.1-flash-lite`. For the
   clock, choose `qwen3:8b` when Boumster is online. Paste only the
   **Session API Key** (`sk-…`) into the API key field. Keep the
   **Recovery Key** (`rk-…`) for collecting your change.
4. Select the provider and ask a short question. Return to Sessions
   and choose **Check balance or top up** to see what remains.

In our [earlier Goose tests](milestone-026.md), we modified Goose to
hold digital cash and save the change after each call. Here, **Clear402
holds the change**. Goose can keep using the same Session API Key.

Goose’s **Low** thinking setting works with this Gemini offer. Clear402
uses minimal thinking for the model. Google processes the prompts and
tool results and may use free-tier content to improve its products.
Use a sample project without sensitive data.

## Three models, one Inference Credit balance

Copy the available model IDs from the Sessions page into the same
Goose provider. Keep the same Session API Key when you switch. The
limits below apply to each call. A single assignment can take several calls.

| Model ID | Where it runs | Maximum credits per call |
| --- | --- | ---: |
| `openrouter://qwen/qwen3-coder` | OpenRouter | 10,000 |
| `qwen3:8b` | Boumster, our own Ollama server | 2,048 |
| `gemini://gemini-3.1-flash-lite` | Google directly | 8,192 |

Boumster can now return up to 4,096 tokens per answer. A long conversation leaves less space for the reply. You pay one credit for every two output tokens, rounded up.

Each model has its own rate. In a simulated test, we started with 75
credits. Boumster used three credits to request a tool, then the
OpenRouter model used five to answer with the tool’s result. Closing
the session returned **67 credits**.

If Boumster goes offline, Clear402 removes it from discovery. You can
choose another available model yourself. Clear402 never sends a local request to a
cloud provider automatically. A pending payment must settle or be
recovered before another purchase can begin.

## Separate funding and refund tests with Goose CLI

We tracked spending and refunds in two separate trials using the
unmodified Goose command-line app (version 1.64.0) on a private
deployment. These trials used separate balances from the clock project.

### Two questions, one Session API Key

On 29 December 2026, we funded Goose with 100 Inference Credits and
added another 100 after its first answer. Goose spent 19 credits and
we collected **181 credits** in OakGate.

We asked Qwen3 Coder through OpenRouter two small questions so we could
follow each purchase. Each question triggered two paid calls.

| What happened | Available credits |
| --- | ---: |
| We scanned the first QR with OakGate | 100 |
| Goose answered **12 × 13 = 156** for 12 credits | 88 |
| We scanned a second QR to add 100 credits | 188 |
| Goose answered **14 × 15 = 210** for 7 credits | 181 |
| We closed the session and collected 181 credits in OakGate | **0** |

With just the Session API Key, we could check the balance and request
a top-up. The page showed the original 88 credits as **reserved** while
we paid. Once Clear Brazil combined the funds, all 188 credits became
available. Goose used the same key and session for the second question.

The four calls used 2,378 input tokens and 19 output tokens. At this rate
input was free and each output token cost one credit. We used the
Recovery Key to close the session. OakGate accepted the refund once,
and Clear Brazil confirmed redemption of all five notes.

### One question, two purchases

In an earlier, separate trial we funded a session with 100 credits and asked
Qwen3 Coder through OpenRouter to multiply **17 × 23**. Goose answered
**391**. A small question let us follow every credit through the system.

| What happened | Credits left |
| --- | ---: |
| OakGate funded the session | 100 |
| The first call used 3 output tokens | 97 |
| The second call used 4 output tokens | 93 |
| We closed the session and collected 93 credits in OakGate | **0** |

**One prompt can make several paid calls.** The two calls together sent
1,187 input tokens, which were free at this rate. Each output token cost
one credit. Clear402 kept the change ready for the next call.

We used the Recovery Key to close the session. The assistant’s key
immediately stopped working. Asking for the refund again returned the
same [Credit Key](milestone-025.md). OakGate accepted it once, and Clear
Brazil confirmed that all five digital notes in the refund were redeemed.

## Choose a key

- **Credit Key** gives you a transferable bearer token. Save the Recovery
  Key, pay the QR request in OakGate, then copy the resulting Credit Key.
  Keep both private. Anyone with either copy can access the same funds.
- **Session API Key** lets Goose spend an allowance. Fund it by QR or
  choose **Use an existing Credit Key**. Review the mint and amount,
  save the new credentials separately and confirm redemption. The entire
  pasted token is exchanged. Its previous copies can no longer be spent.
- **Already have both?** Open the session using its Session API Key,
  select **Top up with a Credit Key**, review the amount and confirm.
  Keep the same key in Goose. Only add funds to a session you trust.

## How the funding page works

1. **Choose an allowance.** Select a credit type on the Sessions page,
   check the available models and enter the amount to spend.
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

## Check your balance or top up

On the Sessions page, open **Check balance or top up** and paste
your Session API Key. You can see the credit type, mint, available balance
and any credits reserved for a payment. Keep the Recovery Key private.

Top-ups must match the original credit type and mint, even when the
balance reaches zero. To add credits, enter an amount and choose **Top up with OakGate**.
Scan the QR code, check the amount and approve once. Spending pauses
while the payment settles. If you leave, reopen the same session to
check the payment before trying again.

A session that runs out of credits can also be topped up. We tested
that case with simulated credits. **Closing the session is permanent.**
Only the holder of the Recovery Key can close it and collect change.

## One allowance, two keys

Imagine funding a nephew’s coding project. You can give his assistant
the Session API Key and keep the Recovery Key yourself. Your nephew
doesn’t need your OpenRouter credentials or access to your wallet.

| Who holds the key? | What can they do? |
| --- | --- |
| Your nephew’s coding assistant | Check the balance, top up and buy answers until the allowance runs out or you close the session. |
| You, with the Recovery Key | Check the balance, top up, stop further spending and collect the remaining credits. |

Closing stops new purchases. A call already underway can still finish
and spend credits before Clear402 returns the remaining balance.

## Why can a short prompt fill the context window?

Goose also sends instructions and descriptions of its tools. In one
clock-building request, Goose included 17 tools. Clear402 previously
counted all 18,183 bytes as tokens. The local Qwen3 tokenizer estimated
4,029 tokens for the same request, leaving room for the full 2,048-token
answer on Boumster. In the live clock run, Ollama reported 3,365
input tokens for that call.

If a conversation still exceeds the model’s limit, try a fresh Goose conversation
or disable tools you don’t need. The same Session API Key still works.

## What if Goose sends several requests at once?

Goose can send background requests while you wait for an answer.
Clear402 processes one purchase at a time against your allowance.
Up to four more requests can wait in line, even if they use different
models. Each gets the balance left by the previous purchase.

If the line is full or a request waits longer than 45 seconds,
Clear402 returns **429** without charging for that request. Wait at
least five seconds before trying again. If you see **409 purchase busy**,
the same request may already be running. Check the answer and balance
before repeating it.

## What if the connection drops?

Keep your Recovery Key. If a payment was interrupted, you can use it
to check the balance and settle the outstanding purchase without asking
the model for another answer. Once the session is closed, you can request
the same refund again.

In a separate simulation, we tested duplicate redemption with
OakGate’s scan handler. A session started with 75 credits and spent five. OakGate accepted
the 70-credit refund in Bech32m format. When we retrieved it again as
cashuB, OakGate recognized the same credits as already spent.

## Who do you trust with the funds?

Today, our modified version of Goose holds its own digital cash. After
each purchase it saves a new Credit Key containing the change.

With a funded session, **Clear402 holds that digital cash for you**.
That makes the assistant simpler, but you depend on the operator to
protect the funds and return them. Keep both keys private. Someone who
copies the spending key could use up the allowance. Someone who copies
the Recovery Key could take the change.

## Why wait before retrying?

Clear402 settles each call before sending the answer in the streaming
format Goose expects. That means waiting for the complete answer before
the first words appear. If the connection drops, check the balance first.
Repeating the prompt can pay for another answer.

[How Credit Keys work](milestone-025.md){ .md-button .md-button--primary }
[Read the technical milestone](https://github.com/trbouma/clear402/blob/main/docs/029-ecash-backed-ephemeral-api-sessions.md){ .md-button }
