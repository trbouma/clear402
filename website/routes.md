# Mint and model routes

The Docker example accepts **Compute Credits** (default), **Clear Credits**, **ImagineIF Credits** and **Satellite Shares** as separate routes from
[clear.safebox.dev](https://clear.safebox.dev/v1/keysets). A question costs
one CMU. The live model default is `gemma3:1b`. Paid test mode returns a scripted reply. Verify the issuer and terms independently
before using the route. The mint advertises several other units, each with
its own keyset and purpose.

```yaml
# Public mint metadata from https://clear.safebox.dev/v1/keysets
routes:
  # Compute Credits
  - mint: https://clear.safebox.dev
    unit: cmu-00e2540cd47e5c91
    keyset: "016cd89a1ea8e7f2bb099c983eca5471a3f521e0ef3c6b08f47d20ed495afb8b18"
    model: "gemma3:1b"
    price: 1
  # Clear Credits
  - mint: https://clear.safebox.dev
    unit: cmu-000051c14ceac8ee
    keyset: "016b09b41b6d290f9a5b6a6f96a98aa7f89b313dbc40a6ef33c68f669ebcf4e41b"
    model: "gemma3:1b"
    price: 1
  # ImagineIF Credits
  - mint: https://clear.safebox.dev
    unit: cmu-00edb0f368474cc2
    keyset: "01e1d7fa7201104d180a8c8e4f1bc00e0c67b8a662b4e5e8d950914651b3d40dfa"
    model: "gemma3:1b"
    price: 1
  # Satellite Shares
  - mint: https://clear.safebox.dev
    unit: cmu-0026af866936b7f9
    keyset: "0148b2005de0e4ba8226867f4dc03bb3aedd08562c41de9e174eb1ee0d605ca851"
    model: "gemma3:1b"
    price: 1
```

## Change the offer

Copy `deploy/routes.yaml` to `routes.yaml` and set
`CLEAR402_ROUTES=./routes.yaml` in `.env`. Add one entry per mint and unit
pair. Recreate the container with `docker compose up -d --force-recreate --wait`.
Keep the previous settings available until pending receipts are reconciled.

| Field | What to check |
| --- | --- |
| mint | Exact HTTPS URL without a trailing slash. Loopback HTTP is available for local tests. |
| unit | Canonical CMU from an active, zero-fee entry in the mint's public keysets. |
| keyset | Quoted full ID from that same entry. Preserve the leading zero. |
| provider | Optional. Defaults to `ollama`. See [OpenRouter setup](deployment.md#optional-openrouter-routes) for hosted models. |
| model | Installed Ollama tag or OpenRouter model ID for this route. |
| price | Positive whole number of units per request. |

The first entry is the default. A unique mint and unit select one model.
The chat displays a selector when several routes exist. Switching starts
a fresh chat. A friendly label is display metadata that can change or
disappear. Clear402 continues checking the configured identity and amount.

One cashuB token can contain multiple matching Cashu proofs. For a price of
three, proofs for two and one can pay together. Mixing mints, units or
keysets is unsupported. The gateway gives no change. Keep tokens within
the 8192-character header limit.
