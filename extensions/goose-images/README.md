# Clear402 Images for Goose Desktop

Keep your usual chat model in Goose. This local macOS extension adds GPT Image 2
as a tool. Chat and image purchases draw from the same Clear402 Session API Key.
Only Clear402 talks to OpenRouter. The tool needs no Recovery Key or wallet access.

## Try it

Restart Goose Desktop, check **Extensions → Clear402 Images**, and open a new
chat with a model that supports tools. Try this first.

> Use image_offer to check whether I can generate an image. Report the rate,
> maximum charge and available balance. Do not generate anything.

The tool only reads the session balance and image catalogue. The chat model
can still charge for the conversation. To make a purchase, try this.

> Use generate_image once to illustrate a red canoe on a quiet lake at dawn.
> Report the saved path as plain text, credits charged and balance at settlement.
> Let Preview display the image. Do not call read_image.

Review the Mac confirmation dialog before approving. Cancel or let the dialog
expire to prevent submission on that attempt. The prompt goes through Clear402
to OpenRouter. Keep private data out of it.

The pilot accepts Clear Brazil Inference Credits. A purchase needs 5,000
available credits in one session. The tool checks the advertised rate and
accepts up to 25 credits per output token with free input and a 5,000-credit
cap, or a fixed price of 5,000. For example, 196 output tokens at 25 cost
4,900 credits. The tool verifies the receipt and saves a 1024 × 1024 PNG under
`~/Pictures/Clear402/`. The extension opens verified new and recovered images
in macOS Preview after recording settlement. Goose receives a path and receipt
summary. The tool asks Goose to keep the PNG out of chat, since embedding a
large image can trigger a context error. Other Goose tools can still read files.
If Preview fails to launch, open the saved path manually. No retry is needed.

## Recovery

- `image_offer` lists pending local request IDs for this key.
- `recover_image(request_id)` submits the saved request with the original
  terms and idempotency key. Approve only if you want that purchase to finish.
  A settled replay returns the original image within the 24-hour download window.
  An expired image returns its receipt. The local PNG remains until you remove it.
- Repeating `generate_image` with exactly the same prompt, key and variant
  identifies the same purchase. Changing the text or variant creates a new
  purchase. Use variant 1 by default. Never change it to resolve an uncertain result.
- Keep the original key and `~/.clear402-images/requests.sqlite3` until all
  requests settle. Request bodies are encrypted using a key derived from the
  Session API Key. The database holds request IDs and state in plaintext.
  No credentials are saved by the extension. Anyone who holds the Session API Key
  can spend from the balance independently of the local confirmation dialog.

## Install from source

Use Python 3.12 or 3.13 and uv on macOS. Run these commands from this folder.

```sh
uv sync --frozen
.venv/bin/python checks.py
```

With Goose closed, back up its configuration and add this entry under the existing
`extensions` mapping in `~/.config/goose/config.yaml`. Substitute the absolute
paths to your virtual environment and script. Use the environment variable
**name** from your existing Clear402 custom provider. Never paste a key into YAML.

```yaml
  clear402images:
    enabled: true
    type: stdio
    name: clear402images
    display_name: Clear402 Images
    description: Generate and recover GPT Image 2 PNGs with the existing Clear402 balance.
    cmd: /absolute/path/to/goose-images/.venv/bin/python
    args: ["-I", "/absolute/path/to/goose-images/server.py"]
    env_keys: ["CUSTOM_COMPUTE_SAFEBOX_API_KEY"]
    timeout: 480
```

Goose supplies the key at launch. Restart the extension after a key change.
The gateway is fixed to `https://compute.safebox.dev`. The server runs over
stdio and opens no listening port. Disable the extension to stop using it.
The gateway and the existing chat provider need no changes.
