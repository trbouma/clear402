# 003 · Decoupling identity, payment and compute provisioning

**Live pilot · Clear402 [17fe9bc](https://github.com/trbouma/clear402/commit/17fe9bc)**

[Visitor brief](../website/milestone-003.md) · [Milestone 002](002-http-402-in-practice.md) · [Rate sheet](../website/routes.md) · [Provider setup](../website/deployment.md#optional-numes-route)

## What changed

Milestone 002 demonstrated how to pay for an AI request. Milestone 003
asks whose account is needed to run it. A holder paid Clear Brazil credits
through OakGate for answers from DeepSeek via Numes. The holder supplied
the payment. The Clear402 operator supplied the provider credentials.

This separates three decisions that a subscription often bundles together.

| Decision | Who makes it | What Clear402 needs |
| --- | --- | --- |
| Identity and access | A treasury decides who receives credits. A wallet may authenticate its holder. | The chat requires no Clear402 registration or personal account with the AI broker. |
| Payment | The operator publishes offers. The holder chooses an offer and authorizes payment. | A matching payment or an unused request on the selected prepaid route. |
| Compute provisioning | The operator configures local and hosted models. The holder chooses a published model. | A local Ollama endpoint or the operator’s credentials for the selected broker. |

Clear verifies the credit transaction. Clear402 decides whether a given
mint and unit buy access to a model. A treasury can issue credits without
knowing which model the holder will choose.

## What the holder pays and what the operator spends

**Customer payment.** The rate sheet prices an answer in accepted credits
or sats. The pilot offered DeepSeek V4.1 Flash for one Clear Brazil credit.
The route accepts no Lightning payment, including for prepaid packs.
Mistral Small remains available through OpenRouter for the same credit.
Its original links still select Mistral.

**Operator cost.** Local Ollama uses the operator’s hardware without a
broker charge. OpenRouter and Numes authenticate Clear402 with separate
API keys and account for usage under their own terms. The Numes model
`deepseek/deepseek-v4.1-flash:free` reported zero cost on a direct probe.
That observation applies to the probe. It does not establish the cost of
each subsequent answer or guarantee future availability.

There is no automatic exchange of Clear credits for broker balances.
The operator pays any upstream charges and bears the risk that longer
prompts, history or retries cost more than the published price covers.

## Evidence from the Clear Brazil trial

| Check | Observed result |
| --- | --- |
| Public quote | The `brazil-deepseek` offer named Clear Brazil, priced one request at one credit and omitted Lightning. An unpaid request returned HTTP 402 with the matching challenge. |
| Provider | The deployed container found the exact model in the Numes catalog. A separate authenticated probe returned a complete answer. |
| Payment | Two QR orders for five requests each completed. Clear402 matched the accepted receipts to incoming wallet history by event, mint, unit and amount before granting requests. |
| Replenishment | Both packs credited the same prepaid balance. Ten requests were granted, five answers were saved and five requests remained at the time of inspection. |
| Regression checks | 116 automated tests passed, including provider credential separation, hosted chat, payment retries and rejection of Lightning for credit-only offers. |

The five saved answers are counted once across the shared balance. The
gateway recorded the live Numes route and successful responses. These
records do not independently attest which hardware ran the model or
reconcile each response against a provider invoice.

## Boundaries worth preserving

- **Provider choice travels with the purchase.** The model identity includes
  the provider prefix, such as `numes://`. Browser requests carry the selected
  identity so a stale selection can be rejected before payment. There is
  no automatic fallback to another provider.
- **Prepayment has a scope.** A tab-held secret, the payment terms and the
  selected model identify the prepaid balance. A refill adds requests.
  They cannot be spent on another model, even when it accepts the same credit.
- **Account-free access has privacy limits.** The hosted provider receives
  the prompt and enabled conversation history. Clear402 keeps payment and
  recovery records. A wallet or network service may also hold identifying
  information. The gateway excludes wallet credentials and payment proofs
  from model requests.

## Next pilot questions

Can an operator sustain a fixed community price as upstream costs change?
Can a first-time visitor tell who receives the prompt, what a credit buys
and what happens to unused requests when the tab closes? Those are the
next scalability and usability checks for this design.
