---
title: Ecash-Backed Ephemeral API Sessions
description: Goose kept the same API key through an OakGate top-up. Four Qwen3 Coder calls cost 19 credits. The funder collected 181 credits in OakGate.
---

# 029 — Ecash-Backed Ephemeral API Sessions

**We topped up Goose’s allowance without changing its API key.**

On 29 December 2026, we used OakGate to give Goose 100 Inference Credits
and added another 100 after its first answer. Goose spent 19 credits
across two questions. We collected the remaining **181 credits** in OakGate.

In our [earlier Goose tests](milestone-026.md), we changed the software
so it could pay with digital cash. This time we used the official Goose
1.64.0 release exactly as shipped. We selected its built-in OpenAI
connection and gave it a server address, a model name and a Session API
Key. Clear402 handled the payments.

## Two questions, one Session API Key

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

Both trials ran on a private Beelink deployment. You can now use the
[public Sessions page](https://compute.safebox.dev/sessions) over HTTPS.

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

For Goose Desktop, add an OpenAI Compatible custom provider with
`https://compute.safebox.dev/v1` as the API URL. Leave the base path blank,
enable streaming and use `openrouter://qwen/qwen3-coder` as the model.
Enter only the Session API Key in Goose.

## One question, two purchases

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

## How the funding page works

1. **Choose an allowance.** On the Sessions page, enter the number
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

## Check your balance or top up

On the Sessions page, open **Check balance or top up** and paste
your Session API Key. You can see the credit type, mint, available balance
and any credits reserved for a payment. Keep the Recovery Key private.

To add credits, enter an amount and choose **Top up with OakGate**.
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
