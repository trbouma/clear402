# From one account to none

**Policy brief · Accountless, pay-per-use inference · 21 December 2026**

A researcher abroad finds a compute provider offering exactly the model
she needs. She can reach its servers and afford the price. But the
provider’s checkout cannot accept her payment method. To buy a single
answer, she must first contact sales.

A broker can solve that problem if it accepts her payment and carries
the model. She opens one account and gains access to many suppliers.
But what if her university already has that account?

The university could run Clear402, publish a price in campus credits
and use its own broker account to obtain the answer. The researcher
could pay for one request without registering with Clear402 or the
broker. Tomorrow she could choose a model running on a university
server and pay in the same way.

**The buyer can go from one account to none while the broker keeps a
paying customer.** The university decides how to obtain the computing
power. The researcher decides whether the answer is worth the asking
price.

[Explore a provider pilot](../provider-guide.md) with a wholesale pack,
a prepaid endpoint and an existing metered inference service.

## What a single account buys

Opening accounts with five providers can mean five registration processes,
five sets of credentials and five places to leave money. A broker spreads
the cost of one onboarding process over many purchases. That is a valuable
service, particularly for a buyer who wants to try several models.

[OpenRouter’s standard account model](https://openrouter.ai/docs/faq)
illustrates the bargain. A customer funds an account, creates an API key
and draws on the same balance across models. OpenRouter also offers a
common interface, usage reporting and automatic fallbacks. Its FAQ
describes a fee on credit purchases and pass-through inference pricing.

Clear402 lets an operator offer that catalogue one request at a time.
The operator selects the models it wants to offer and publishes a
[rate sheet](../routes.md) listing the price and accepted payment methods
for each. A buyer can choose an offer without managing the operator’s
upstream accounts.

## Two ways to supply the same service

| Question | Broker-backed inference | Directly hosted inference |
| --- | --- | --- |
| Who runs the model? | Clear402 sends the request through OpenRouter or Numes to an upstream provider. | The operator runs the model on its own hardware, for example through Ollama. |
| Whose credentials are needed? | The gateway uses the operator’s API key for that broker. | The operator manages access to its own inference server. No broker key is needed. |
| What does the buyer pay? | The gateway’s published price in an accepted credit or, where offered, sats. | The same pricing choices are available. The operator sets the rate for each model. |
| What does the operator cover? | Upstream usage charges, gateway operations and support. | Hardware, electricity, spare capacity, maintenance and support. |

An operator can offer both routes side by side. Consider a university
that runs a local model for everyday translation but uses a broker for
a specialist model it rarely needs. It can serve occasional demand
without buying another GPU. A researcher can choose between the two
offers without acquiring a second set of credentials.

**The customer payment and the operator’s bill are separate transactions.**
Clear402 collects the accepted payment. On a hosted route, the broker
accounts for usage under its agreement with the operator. Clear credits
do not automatically convert into an OpenRouter or Numes balance. If
a long answer costs more upstream than the published price covers,
the operator bears the difference.

That separation also matters for privacy. A broker-backed request can
send the prompt outside the university. A locally hosted model can keep
inference on campus. The rate sheet should tell buyers where their
requests go, particularly when the material is sensitive. Operators must
check that their upstream agreements permit the access they offer.

## What Clear402 has demonstrated

- **OpenRouter.** In the [walletless agent test](../milestone-006.md),
  a small program bought two Mistral answers through Clear402. It spent
  two Inference Credits in total, refreshing the first payment’s change
  at Clear Brazil before buying the second answer. Both payments settled.
  The agent needed no OpenRouter account or API key.
- **Numes.** In the [DeepSeek pilot](../milestone-003.md), a user paid
  through OakGate with Clear Brazil credits. Two five-request purchases
  funded ten requests at one credit each. The operator supplied the
  Numes credentials. This trial demonstrated prepaid access, while the
  Mistral trial demonstrated individual payments with change.
- **Direct hosting.** Clear402 also supports local Ollama models. The
  [rate sheet pilot](../milestone-002.md) offered Gemma 3 for one
  ImagineIF credit or 21 sats. The operator supplied the computing
  capacity directly.

The [browser checkout](../payments.md#lightning) supports Lightning.
The OpenAI-compatible agent test used Clear credits. The [Python harness SDK](../milestone-007.md) supports Clear credits.
Automated Lightning payments through that adapter remain future work.

These examples show how a single gateway can remove customer onboarding
at the point of purchase. A sponsor, wallet service, treasury or exchange
may still need to establish a relationship earlier. Some services will
require identity checks regardless of how the buyer pays.

**Can the buyer also take the change to an independent seller?** That
would give the buyer a choice of gateways as well as models. It remains
the next question for a pilot.

## The second purchase is the important one

Consider a university that gives a research agent ten Inference Credits.
Two independent GPU cloud operators publish the following illustrative
offers. Each accepts the same Inference Credits from Clear Brazil.

| Provider | Service | Price per request | Alternative price |
| --- | --- | ---: | ---: |
| A | Summarize a short report | 1 Inference Credit | 21 sats |
| B | Compare two summaries | 2 Inference Credits | Credits only |

The agent hands A a ten-credit token and receives an answer and nine
credits in change. It exchanges the change at the issuing mint for a
fresh token. It then pays B nine credits for the comparison and receives
seven back. Both sellers must accept the amount tendered and offer change.

The university has spent three credits. **It has seven left to allocate
without asking either seller for a refund.** B can win the second purchase
even if A has no commercial relationship with B. A common broker could
still recommend B or handle a failure. The university could also choose
B directly.

This example assumes both offers cover comparable, bounded work. A useful
rate sheet must say what a request includes, how long the quote holds,
which mint, unit and keyset qualify, how much the seller will accept and
how it returns change. A price per answer is hard to compare with a price
per million model tokens unless the buyer also knows the workload limits.

Other efforts, including [x402](https://docs.cdp.coinbase.com/x402/how-it-works),
also explore payment per HTTP request. The distinctive question for this
pilot is whether independently operated services will accept the same
issuer-defined credits and return change the buyer can spend elsewhere.

## What would a broker still earn?

A broker could gain demand from researchers who would never open
individual accounts. One university account could represent hundreds of
occasional buyers. Clear402 gives the broker a distribution channel even
when the broker has no direct billing relationship with those buyers.

The competitive pressure falls on the value of consolidated onboarding.
If independent sellers accept the funds a buyer already holds, the buyer
has less reason to join a broker solely to avoid opening several accounts.

Routing remains valuable when capacity fluctuates, an endpoint fails
or a buyer needs consistent reporting across providers. A company may
also prefer one invoice, contractual support and a party responsible for
disputes. An agent harness can compare published prices. It cannot infer
reliability, data handling or recourse from a rate sheet alone.

The commercial question becomes **what would the buyer pay for routing
if it could pay the supplier directly?** One possible market separates
the price of finding reliable capacity from the price of consuming it.
A broker could compete for that business while accepting the same
instruments as the suppliers it lists.

## Who takes on the cost and risk?

**Compute providers.** A smaller operator could sell a first request to a
buyer abroad without maintaining a prepaid customer balance. It would
still need to manage abuse, failed jobs, support and any applicable access
restrictions. Savings on account administration must exceed the cost of
payment processing, redemption and unsuccessful requests.

**Treasuries.** A credit is useful only where somebody accepts it. A
treasurer could agree to redeem a provider’s collected credits for fiat.
The provider needs to know the conversion rate, fees, settlement schedule,
eligibility and who bears a shortfall. For example, if 100 credits redeem
for $100 less a $3 fee, the provider receives $97 before compute costs.
Those illustrative terms depend on the treasury’s agreement. The mint
checks whether a note can be spent. It cannot guarantee a fiat payout.

**Buyers and sponsors.** A bearer token can be copied. Handing over ten
credits for a one-credit answer exposes all ten until change is secured.
A successful [mint-assisted refresh](https://trbouma.github.io/clear/token-refresh/)
invalidates the seller’s copy, but the mint sees the replacement. Small
budgets and tender limits contain that exposure. A payment receipt alone
cannot establish that the answer was useful or that the provider erased
the prompt. Accountless access offers no guarantee of anonymity.

## A pilot that could settle the question

Run two comparisons. First, offer the same broker-hosted model through
a personal broker account and through Clear402 using the operator’s
account. Give researchers the same tasks and record how many reach a
first paid answer, including those blocked at checkout. This isolates
the cost of customer onboarding.

Second, recruit two independent operators and one treasury. Have one
operator source inference through a broker and the other host it directly.
Publish each offer and the treasury’s redemption terms. Test whether
change from the first operator buys service from the second. Record
model and workload differences before comparing costs.

| Measure | What to record |
| --- | --- |
| Access | Time to first paid answer, registrations, rejected payment methods and support contacts. Measure time to obtain funds separately. |
| Portability | Whether change from A buys an answer from B without a new account, top-up, conversion or shared routing service. |
| Economics | Buyer cost per usable answer, seller proceeds after redemption, settlement delay, support time and unused balances. |
| Reliability | Failed jobs, duplicate charges, recovery after a lost response and time to switch suppliers during an outage. |

Publish the results for both comparisons, including failed purchases. If most participants
must open a new account to acquire each seller’s preferred credit,
onboarding has simply moved. If they can switch sellers with the change
already in hand, providers can compete for the next request on price,
quality and availability.

**Bring your own funds. Choose your compute. Pay as you go.**
