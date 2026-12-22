# From one account to none

**Policy brief · Accountless, pay-per-use inference · 21 December 2026**

A researcher abroad finds a compute provider offering exactly the model
she needs. She can reach its servers and afford the price. But the
provider’s checkout cannot accept her payment method. To buy a single
answer, she must first contact sales.

A broker can solve that problem if it accepts her payment and carries
the model. She opens one account and gains access to many suppliers.
Now suppose the researcher already holds credits the supplier will
accept. **Why should either party need a new account to trade?**

For a routine, low-value request, the provider could publish a price,
accept payment and deliver the answer. The researcher could take her
remaining funds to another seller. That last step is where the economics
change.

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

A common payment instrument offers a different way to share the cost of
getting started. A sponsor can fund a buyer once. Each participating
seller can then decide whether to accept the funds on offer.

| Question | Separate provider accounts | One broker account | Direct payment with portable funds |
| --- | --- | --- | --- |
| What must a new buyer do? | Register with each seller | Register with the broker | Obtain funds the seller accepts |
| Where does unused purchasing power sit? | In each provider’s balance, if prepaid | In the broker’s balance | With the buyer as spendable change |
| Who decides which sellers are reachable? | Each seller through its account process | The broker through its catalogue and routing rules | The buyer chooses among willing sellers |
| What does switching require? | Another account if the buyer is new | A supported route inside the broker’s network | Compatible service terms and an accepted payment instrument |

The third column of choices can remove **customer onboarding at the point
of purchase**. A sponsor, wallet service, treasury or exchange may still
need to establish a relationship earlier. Some services will require
identity checks regardless of how the buyer pays.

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

## What Clear402 has demonstrated

In the [live walletless agent test](../milestone-006.md), a sponsor
exported two of nine Inference Credits. A small program bought a Mistral
answer through Clear402, refreshed the one-credit change at Clear Brazil
and spent the replacement on a second answer. Both payments settled.
Seven credits remained in the sponsor’s wallet. The purchasing program
used no customer account or provider API key.

**Both purchases used the same gateway.** Clear402 itself used OpenRouter
to reach Mistral. This is evidence that a broker can sit behind an
accountless storefront. The experiment left open whether independent
providers will accept the same credits on competitive terms.

Clear402 supports [model-specific prices](../routes.md) and
[Lightning checkout](../payments.md#lightning). The demonstrated
OpenAI-compatible payment path used Clear credits. Automated Lightning
payments through that adapter and the [proposed harness SDK](../milestone-007.md)
remain future work. Other efforts, including
[x402](https://docs.cdp.coinbase.com/x402/how-it-works), also explore
payment per HTTP request. The Clear402 experiment specifically tested
issuer-defined credits, spendable change and direct mint refresh.

## What would a broker still earn?

If a buyer can reach a seller and pay from an existing budget, opening
one account instead of five loses its appeal. A broker that offers
only consolidated onboarding could become unnecessary for that buyer.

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

Recruit two independently operated inference providers and one treasury.
Have each provider publish its own rate sheet and redemption terms. Give
participating researchers equal budgets and the same bounded tasks.
Compare direct purchases with the same work bought through a broker,
where both routes are available. Include researchers who cannot use a
provider’s usual checkout. Record blocked attempts alongside successes.

| Measure | What to record |
| --- | --- |
| Access | Time to first paid answer, registrations, rejected payment methods and support contacts. Measure time to obtain funds separately. |
| Portability | Whether change from A buys an answer from B without a new account, top-up, conversion or shared routing service. |
| Economics | Buyer cost per usable answer, seller proceeds after redemption, settlement delay, support time and unused balances. |
| Reliability | Failed jobs, duplicate charges, recovery after a lost response and time to switch suppliers during an outage. |

Publish the results even if the direct route loses. If most participants
must open a new account to acquire each seller’s preferred credit,
onboarding has simply moved. If they can switch sellers with the change
already in hand, providers can compete for the next request on price,
quality and availability.

**Bring your own funds. Choose your compute. Pay as you go.**
