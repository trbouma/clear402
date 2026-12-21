# Three ways to pay for a question

Imagine you want to ask, “Can you explain a solar eclipse to a six-year-old?”
If your community gave you a Compute Credit, you can spend it in OakGate.
If you have a Bitcoin Lightning wallet, the default price is **21 sats**.
If you already have a Clear token, you can use it directly.

[Open Clear402 chat](https://compute.safebox.dev/){ .md-button .md-button--primary }

## Choose a model and payment

Open **Rates** to compare prices and select a price to start a chat.
You can also choose **Model**, then open **Pay with** to see the credits it accepts
and the price per message. Select **Lightning** to use sats. You can
review the amount before creating an invoice. When you choose OpenRouter or Numes,
your question and recent conversation go to an external provider.

Changing models or credit types starts a fresh chat. Switching between
the selected credit and Lightning keeps your conversation. If you buy a
pack with sats, the chat shows which credit route holds those requests.
Return to that model and credit in the same tab to use them.

## Prepay several questions

Planning a longer chat? Choose **Prepay requests**, select 2 to 20
questions and review the total. For example, five questions on the pilot
cost **5 credits or 105 sats**. Select **Choose payment** and pay once
with OakGate, Lightning or an exact-price Clear token.

**Keep this tab open.** Closing it or clearing its data loses access to
unused requests. Reloading the tab or choosing **New Chat** keeps your
balance. If you change routes, return to the original route to use it.

The chat displays how many requests remain. **Use 1 request** submits a
question. One request is used when the gateway saves an answer. If the
connection drops, use **Retry same request** to recover it. When you run
out, choose **Prepay requests** again or send the next question to pay
for just that one. Neither choice clears the conversation.

## Pay one question at a time

Choose the model and credit type, enter your question and press **Send**.
**Send shows the payment options.** You can review the price or cancel
before paying. The message **HTTP 402 · Payment required** means the
service is waiting for your choice.

Choose **one** of the following ways to pay. The pilot offers both QR
options. Other installations may offer fewer choices.

## Lightning

**Use this if you have a Bitcoin Lightning wallet.**

1. Choose **Pay with Lightning** and check the displayed price.
2. Scan the invoice with your Lightning wallet. Check the invoice amount
   and any routing fee your wallet shows, then approve once.
3. Keep the chat open. Your question starts automatically once the
   receiving wallet confirms payment.

A sat is the smallest unit of bitcoin. You can use Lightning without
holding any Clear credits.

## OakGate Wallet

**Use this if you have Clear credits in OakGate.**

1. Check that the credit you selected matches the one in your wallet.
   For example, select **ImagineIF Credits** to spend an ImagineIF credit.
2. Choose **Pay with OakGate · Show QR** and open **Scan** in OakGate Wallet.
3. Scan the code, check the issuer, credit type and amount, then approve
   once. The answer appears in the original chat after payment is confirmed
   and the model finishes.

The pilot charges one unit of the selected credit per question.
The QR carries a payment request. Your question stays out of the code.

## Direct token payment

**Use this if you already have a Clear token or are writing an app.**

In the chat, paste an exact-price token beginning with `cashuB` into
**Exact-price cashuB token** and choose **Pay**. The token must match the
issuer and credit type shown. Treat it like cash. Keep it out of the
question, screenshots and support messages.

Software can make the same payment without a camera. The first request
receives an HTTP 402 price quote. The client repeats the request with
the token and a retry ID. See the [HTTP API guide](api.md) for the headers
and examples. Some installations show the answer while the token payment
is still settling. Look for payment confirmation.

## Ask a follow-up

After the eclipse explanation, try “Can you make that even shorter?”
You can switch from OakGate to Lightning for the follow-up. Keep the
same chat and credit selection. Each question has its own price.

The chat remembers up to four recent exchanges by default, within a
6,000-character limit. Reload the same tab to bring back recent exchanges.
Older messages may still be visible on the page after they leave the
model’s context. Choose **New Chat** to start fresh. Changing the payment
route also starts a new conversation.

Recent exchanges are stored in this browser tab and sent with your next
paid request. The gateway saves pending QR questions and context under
encryption for payment recovery. New Chat clears the local conversation.
It does not cancel payments or erase the gateway’s saved answers.

## Paid but still waiting?

Keep the tab open and **avoid paying a second time**. For a QR payment,
reload the same tab to check the existing order. If you see **Retry answer ·
No new payment**, use it to request the answer again. For a pasted token,
retry the same request with the original token and retry ID.

If the checkout says **Needs review**, keep the payment reference or retry
ID and contact the operator. Closing a checkout cannot cancel a payment
you have already sent.
