# Walletless Funded Agents

**One token. Two AI answers. No wallet on the agent.**

On 21 December 2026, we gave an AI agent a token worth two Inference
Credits from Clear Brazil. Each answer cost one credit. Could the agent
buy the first answer, keep the change safe and pay for the second answer
without coming back to us?

**It did.** Clear402 confirmed both payments, and the agent spent exactly
the two credits we gave it.

## Follow the two credits

| What happened | Credits left to spend |
| --- | ---: |
| We gave the agent one token worth two credits. | **2** |
| It asked Mistral about the benefits of a fixed budget. Clear402 took one credit and returned one in change. | **1** |
| It exchanged that change at Clear Brazil for a fresh token of equal value, free of charge. | **1** |
| It used the fresh token to ask a second question about digital change. | **0** |

The sponsor’s wallet started with nine credits. We checked it again after
both purchases. **Seven credits were still there**, beyond the agent’s reach.

## Why exchange the change?

A digital token can be copied. The service that made change could keep
a copy and spend it before the agent does. With **Mint-Assisted Token
Refresh**, the agent hands the change to the issuing mint. Once the
exchange succeeds, every copy of the old token stops working.

The new token still buys one answer. The trade-off is that the mint sees
the replacement and could keep a copy. A wallet can keep the new spending
secrets private while the mint approves the exchange.

## What makes this walletless?

The sponsor used an Acorn wallet to set the budget. Clear402 used its own
wallet to receive payment. Between those two, the agent made ordinary
secure web requests and kept its tokens and recovery information in
encrypted storage. It needed no wallet software, relay connection, AI
provider account or customer API key.

We checked the three tokens after the session. The starting token, the
change and the replacement had each been spent. The agent would need
fresh funding to buy a third answer.

[See how the proposed Agent SDK would bring this workflow to an agent harness](milestone-007.md).

[How the mint refreshes a token](https://trbouma.github.io/clear/token-refresh/){ .md-button }
[How payment with change works](milestone-005.md){ .md-button }

[Who funds the agent?](milestone-004.md) · [Read the technical record for milestone 006](https://github.com/trbouma/clear402/blob/main/docs/006-walletless-funded-agents.md)
