# Pay-Per-Decision Inference Services

**What if an AI assistant could spend one credit to help decide whether to wake the duty engineer?**

A community network receives a message from a clinic.

> The backup link is down. The clinic is still online, but its main
> connection has dropped twice this morning.

The monitoring system can see that the clinic is online. The message adds
something important. If the main connection drops again, the clinic has
no backup.

!!! info "A proposed service"
    Clear402 already lets an assistant [buy an answer and return the change](milestone-010.md).
    This example explores a new kind of purchase. The decision service is
    still a proposal. The price and result below are illustrative.

## One question, one credit

The network gives its assistant two Inference Credits. The assistant
checks the price and asks a model one question.

**Does this report need immediate review by the duty engineer?**

| What comes back | What it means |
| --- | --- |
| **94%** | The model’s estimate that the report warrants immediate review |
| **1 credit charged** | The price of the assessment |
| **1 credit returned** | Change the assistant can reuse or return to the network’s wallet |

The assistant receives a number it can compare with a rule. Suppose the
network has chosen to alert an engineer whenever the estimate exceeds
90%. In this example, the assistant sends the alert. The engineer decides
whether to switch connections or arrange a repair.

The 94% describes the model’s judgment about **the need for review**.
It says nothing about the odds that the connection will fail. Before
using a threshold in service, the network would need to check how often
the model misses urgent reports or raises false alarms.

## Three ways to ask

The same report could support different questions. The application
chooses the kind of answer it needs.

| Ask the model | Example answer |
| --- | --- |
| Does this need immediate review? | A 94% estimate for yes |
| Which team should receive it? | Network operations, selected from a list |
| How serious is it? | High, on a scale from low to critical |

## Who stays in control?

The sponsor chooses the budget. The application decides when to buy an
assessment and what to do with it. Clear402 would collect the payment,
deliver the result and return any change. The model would need no access
to the sponsor’s wallet or the network’s controls.

That division of responsibility lets two organizations use the same
service and set different rules. A clinic might page someone immediately.
A community centre might put the same report at the top of the morning
work queue.

[Follow a real payment](milestone-010.md){ .md-button .md-button--primary }
[Read the design proposal](https://github.com/trbouma/clear402/blob/main/docs/011-pay-per-decision-inference-services.md){ .md-button }

[How Clear402 and an application share responsibility](milestone-009.md) · [Explore the current API](api-reference/overview.md)
