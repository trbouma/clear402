# Pay-Per-Decision Inference Services

**Two credits went out of an OakGate wallet. One bought an assessment.
The other came back as change.**

On 22 December 2026, we used the Clear402 Python SDK to give an assistant
two Inference Credits from Clear Brazil and a fictional outage report. The payment was real.

> All network services are offline. Urgent help needed.

**Does this incident require immediate review by the duty engineer?**

DeepSeek V4.1 Flash, reached through Numes, returned **0.95** for yes.
That number describes how strongly the model favoured immediate review.
It cannot tell us how often the model gets these calls right. The test
stopped at the assessment. Nobody was paged.

## Follow the two credits

| Step | What happened |
| --- | --- |
| OakGate issued a token | We copied a token worth **2 Inference Credits** from OakGate. The wallet charged no issuance fee. |
| The assistant checked the price | Clear402 quoted **1 credit** for one question. The assistant submitted the two-credit token. |
| Clear402 returned the assessment and change | The assistant received the score and a new token worth **1 credit**. |
| The wallet accepted the change | We pasted the change into OakGate’s Scan page and confirmed it in the original wallet. **Net cost was 1 credit.** |

The assistant needed no Numes login or API key. Clear402 handled the
provider connection. Numes offered this model on its free tier, while
Clear402 set its own price for the assessment.

## What if the service is busy?

That happened during the test. Numes ran out of capacity. The SDK saved
the pending request. We resumed that same purchase until the provider
returned an answer.
We matched the payment and change against both systems' records and found
**one charge and one completed return**, even after several attempts.

## Local comparison

We tried three reports with two locally installed Gemma 3 models and
simulated payments. The numbers below are the models’ estimates that a
report needed immediate review.

| Report | Gemma 3 1B | Gemma 3 4B |
| --- | ---: | ---: |
| Routine report, both connections stable | 5% | 10% |
| Clinic online, backup down and main link unreliable | 20% | 90% |
| Complete outage, urgent help requested | 90% | 90% |

The models disagreed most on the clinic report. Six calls can demonstrate
the payment and response flow. They cannot establish a safe alert threshold.
These six local calls used no real credits and sent no alerts.

## Three ways to ask

The pilot supports the first row. The other two remain design ideas. The application
chooses the kind of answer it needs.

| Ask the model | Example answer |
| --- | --- |
| Does this need immediate review? | A score of 0.95 for yes |
| Which team should receive it? | Network operations, selected from a list |
| How serious is it? | High, on a scale from low to critical |

## Who stays in control?

The sponsor chooses the budget. The application decides when to buy an
assessment and what to do with it. Clear402 collects the payment,
delivers the result and returns any change. The model needs no access
to the sponsor’s wallet or the network’s controls.

That division of responsibility lets two organizations use the same
service and set different rules. A clinic might page someone immediately.
A community centre might put the same report at the top of the morning
work queue.

[Try the decision API](api-reference/decisions.md){ .md-button .md-button--primary }
[Read the test record and design](https://github.com/trbouma/clear402/blob/main/docs/011-pay-per-decision-inference-services.md){ .md-button }

[Compare the chat purchase](milestone-010.md) · [How Clear402 and an application share responsibility](milestone-009.md) · [Explore the current API](api-reference/overview.md)
