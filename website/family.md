# Clear402 in the Mainstay family

A community can allocate compute time by issuing Mint Notes. Its members
can then spend those notes one question at a time. The gateway operator
decides which credits pay for each model.

| Component | Responsibility |
| --- | --- |
| [Mainstay](https://mainstay.safebox.dev/) | Coordinates local services and their operational boundaries. |
| [Clear](https://trbouma.github.io/clear/) | Issues Mint Notes under treasury authority and checks spend state. |
| [Safebox-Acorn](https://github.com/trbouma/safebox-acorn) | Holds the receiving wallet and accepts payments against the mint. |
| Clear402 | Quotes a price, matches a receipt to a request and returns the model response. |
| Ollama | Runs the selected model on the configured inference host. |
| OpenRouter and Numes | Connect hosted models to the gateway using separate operator API keys. |

Clear402 runs as an independent application. The supplied Compose deployment
uses an external mint, an existing wallet and a separate model server.
Mainstay installation, commissioning and service identity registration
remain outside this pilot. The wallet key identifies the receiver. The
gateway never needs authority to issue Mint Notes.
