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

## Configure a rate sheet

Open **Rates** from chat to compare current prices. Each price opens the
corresponding model and payment choice. The table and checkout use the same
settings. The page is read-only and displays no wallet balances.

For a standalone price sheet, copy `rates.example.yaml` to `rates.yaml`.
Keep the `credits` section with the trusted mint, unit and full keyset for
each currency. Edit the `rates` section to set whole units per request.
The example offers **Mistral Small 3.2 24B** exclusively for **1 Clear Brazil
credit** per request. Gemma 3 and GPT-4.1 Nano keep their own payment options.

```yaml
rates:
  - model: "gemma3:1b"
    lightning_sats: 21
    prices: {compute: 1, clear: 1, satellite: 1}
  - provider: openrouter
    model: "openai/gpt-4.1-nano"
    lightning_sats: 21
    prices:
      imagineif: 1
  - provider: openrouter
    model: "mistralai/mistral-small-3.2-24b-instruct"
    lightning_sats: null
    prices: {brazil: 1}
```

Clear Brazil comes from a separate mint. To add it to an existing sheet,
append the Mistral row above to `rates` and merge the following entry into
`credits`. The single entry in `prices` restricts Mistral to Clear Brazil.
Explicit `lightning_sats: null` disables sat payments for both individual
requests and prepaid packs. Omitting that field would default to 21 sats
when Lightning is enabled. Keep all existing prices and route IDs.

```yaml
credits:
  brazil:
    mint: https://brazil-mint.safebox.dev
    unit: cmu-0021d2d6267eec95
    keyset: "01340db02a2c4e5a08056b788f3462898d676e58f7b37c5032c503fb2ccc3fb793"
```

Check the [mint information](https://brazil-mint.safebox.dev/v1/info)
against its [active keysets](https://brazil-mint.safebox.dev/v1/keysets)
before enabling it. The friendly name is for display. Clear402 checks the
mint URL, unit and full keyset, so a credit issued elsewhere cannot pay this
offer. After restarting, select **Mistral Small 3.2 24B** and **Clear Brazil** in chat or
follow its price on **Rates**.

- Each model gets one row. Omit a credit from its prices to exclude it.
  A pack costs the listed price times the number of requests.
- To offer another model for an existing credit, give the extra price
  a stable ID, for example `compute: {price: 2, route_id: compute-nano}`.
  Leave the original price as a number so old links still work.
- The first credit in `credits` with an active price sets the default.
  Within that credit the first matching model wins. Preserve the order
  when converting an existing setup.
- Enable Lightning separately with `CLEAR402_LIGHTNING=1`. The default
  price is 21 sats. Each model needs at least one credit price.
- Keep secrets outside this file. Follow [OpenRouter setup](deployment.md#optional-openrouter-routes)
  or [Numes setup](deployment.md#optional-numes-route) for the hosted model.

Set `CLEAR402_ROUTES=./rates.yaml` in the server's `.env`. Use either the
sheet or the original route list in that file. They cannot be combined.
The gateway reads prices at startup. Check the file before restarting.

```sh
CLEAR402_ROUTES=./rates.yaml poetry run python -c 'from clear402.routes import load_routes; print(len(load_routes()), "offers")'
```

With Docker, use the updated image and run
`docker compose run --rm --no-deps clear402 python -m clear402.check_models`.

**Before changing prices**, back up the active configuration. Finish pending
checkouts and let users use their remaining requests on the original terms.
Changing a price or route ID changes which prepaid balance can be accessed.
Recreate the service and compare `/rates` and `/api/terms` before accepting
new payments. Existing installations can keep their current file and still
use the public Rates page.

## Change the offer

Copy `deploy/routes.yaml` to `routes.yaml` and set
`CLEAR402_ROUTES=./routes.yaml` in `.env`. Add an entry for each combination of model, mint and credit. Recreate the container with `docker compose up -d --force-recreate --wait`.
Keep the previous settings available until pending receipts are reconciled.

| Field | What to check |
| --- | --- |
| mint | Exact HTTPS URL without a trailing slash. Loopback HTTP is available for local tests. |
| unit | Canonical CMU from an active, zero-fee entry in the mint's public keysets. |
| keyset | Quoted full ID from that same entry. Preserve the leading zero. |
| provider | Optional. Defaults to `ollama`. Hosted options are [OpenRouter](deployment.md#optional-openrouter-routes), [Numes](deployment.md#optional-numes-route) and [Numes BTC](deployment.md#numes-btc-billing). |
| model | Installed Ollama tag or hosted model ID for this route. |
| price | Positive whole number of units per request. |
| route_id | Optional unique ID for an additional offer. Use 1–64 lowercase letters, digits, underscores or hyphens. Start with a letter or digit. |
| lightning_sats | Optional positive whole sats per request. Defaults to 21. Set `null` to disable Lightning. Use the same value for every route to that model. |

The first entry remains the default. The chat groups routes by model,
including the provider, then lists the accepted credits and Lightning
when enabled. Changing the model or credit starts a fresh chat. A friendly label is display metadata that can change or
disappear. Clear402 continues checking the configured identity and amount.

One cashuB token can contain multiple matching Cashu proofs. For a price of
three, proofs for two and one can pay together. Mixing mints, units or
keysets is unsupported. The gateway gives no change. Keep tokens within
the 8192-character header limit.

## One credit, several models

Suppose ImagineIF Credits already buy a local Gemma response. Keep that
entry unchanged and append this example under `routes` to offer a hosted
model for the same credit. Configure [OpenRouter](deployment.md#optional-openrouter-routes)
first. The prices here are illustrative.

```yaml
  - route_id: imagineif-nano
    mint: https://clear.safebox.dev
    unit: cmu-00edb0f368474cc2
    keyset: "01e1d7fa7201104d180a8c8e4f1bc00e0c67b8a662b4e5e8d950914651b3d40dfa"
    provider: openrouter
    model: "openai/gpt-4.1-nano"
    price: 2
    lightning_sats: 42
```

Gemma still accepts all four original credits. GPT-4.1 Nano now accepts
ImagineIF Credits at 2 CMU per request, or 42 sats with Lightning enabled.
For other credits, add separate entries for the same hosted model with
their own mint details, IDs and CMU prices. Each model can appear only
once per mint and unit. The admin page groups wallet totals by currency
and keyset so adding a model does not multiply the reported balance.

Keep one entry without a route ID per mint and unit for legacy links.
Use stable IDs for additional entries. Avoid renaming, repricing or
removing offers while checkouts or prepaid balances remain outstanding.
The [API guide](api.md#select-an-offer) covers named routes and retries.
