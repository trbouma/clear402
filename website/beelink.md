# Beelink and VPN

Run Clear402 on the Beelink and keep inference on the VPN machine. The
browser connects only to the gateway. The gateway sends the current
question and system instruction to Ollama after the mint reports the proofs unspent.

```text
Browser → https://compute.safebox.dev → reverse proxy → Beelink port 3341
                                                          ├─ Clear mint at clear.safebox.dev
                                                          ├─ Acorn home relay
                                                          └─ VPN → Ollama
```

## Run a preview without payments

For a first look, use the standalone preview file instead of the live Compose
file. Set `CLEAR402_BIND_ADDRESS` in `.env` to the Beelink VPN address if
the proxy runs on another machine. No wallet, relay or model is required.

```sh
docker compose -f compose.preview.yaml up -d --build --wait
docker compose -f compose.preview.yaml ps
```

Check that `/health` reports `"preview": true`. The chat shows a simulated
price, returns HTTP 402 without a Cashu payment request, and offers a
scripted reply. The preview rejects tokens and has no access to the
receiver key or receipt volume. Use sample questions only.

Before switching to live mode, stop the preview with
`docker compose -f compose.preview.yaml down`, complete the receiver setup,
verify the remote model and confirm the configured routes. The regular
Compose file enables real payments.

## Test payment with a scripted reply

Use the regular Docker Compose file with an initialized receiver, relay and
persistent receipt volume. Set `CLEAR402_MODE=paid-stub` in `.env` and run
`docker compose up -d --build --wait`. Verify `/health` and `/api/terms`
show `paid_stub: true` and `preview: false`. All configured routes now
spend real Mint Notes. The gateway skips Ollama and uses the [configured settlement timing](deployment.md#early-chat-replies) for scripted replies. Preserve the database when changing modes.

Select ImagineIF Credits and verify the quote before running this command
in the payer's Safebox-Acorn checkout. Each invocation withdraws another unit.

```sh
poetry run acorn clear issue 1 --mint https://clear.safebox.dev --unit cmu-00edb0f368474cc2
```

Paste the resulting bearer token only into the matching payment prompt.
Keep the token and retry ID private until the outcome is known. Reuse the
same request for retries. Before changing to `CLEAR402_MODE=ollama`, verify
the remote model and reconcile any pending payments.

## Prepare the Beelink

Clone the repository on the Beelink and follow [Prepare the receiver](deployment.md#prepare-the-receiver).
Use a dedicated Acorn wallet. Keep the wallet key in `private/receiver.nsec`.

For a **fresh** installation using Lexar storage, verify that the drive is
mounted before creating the directory. Use a separate directory from the mint.

```sh
mountpoint -q /mnt/lexar && sudo install -d -o 10001 -g 10001 -m 0700 /mnt/lexar/clear402
```

Add both lines below to the checkout's `.env` to select the bind mount on Linux.
Omit both to keep the default named volume. Switching an existing deployment
requires migrating the stopped gateway's data first. A new empty directory
would lose the existing wallet binding and payment retry history.

```dotenv
COMPOSE_FILE=docker-compose.yaml:compose.beelink.yaml
CLEAR402_DATA_DIR=/mnt/lexar/clear402
```

## Select the remote model

Replace the corresponding entries in `.env`. Substitute a VPN name or address
that resolves **inside Docker**. This example assumes a native Ollama API
without authentication. Use the base URL without an API suffix.

```dotenv
CLEAR402_OLLAMA_URL=http://ollama.vpn.example:11434
CLEAR402_BIND_ADDRESS=127.0.0.1
CLEAR402_PORT=3341
CLEAR402_ROUTES=./routes.yaml
```

Copy the mint routes once with `cp -n deploy/routes.yaml routes.yaml`.
Edit the model tags to match the remote server. Keep the full keysets and
CMUs separate for Compute Credits, Clear Credits, ImagineIF Credits and Satellite Shares. The default price
is one unit for either route. Only allow trusted callers to reach the
model server over the VPN.

```sh
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps clear402 python -m clear402.check_models
docker compose run --rm --no-deps clear402 python -m clear402.check_models --probe
```

The first command after the build checks the installed model tags. The
second sends one short, fixed test prompt per distinct model directly to
Ollama. It consumes inference resources and bypasses wallet initialization.
Neither command spends Mint Notes. If the host works but the container
fails, check Docker DNS, VPN routing, firewall rules and the model's listen
address. A server exposing only an OpenAI-compatible API needs an adapter.

## Configure the proxy

Point the DNS record for `compute.safebox.dev` to the proxy. Configure TLS
there and forward the entire host, including the chat page and API.

| Proxy location | Upstream |
| --- | --- |
| Beelink host process | Keep the loopback default and use `http://127.0.0.1:3341`. |
| Another VPN machine | Set `CLEAR402_BIND_ADDRESS` to the **Beelink's** VPN IPv4 address. Use that address on port 3341 and restrict access to the proxy. |
| Separate container | Join both services to a shared private Docker network and use `http://clear402:3341` on that network. |

Keep the VPN model address out of the public proxy configuration. In an
existing Nginx HTTPS server block, an example for a host-local gateway is

```nginx
server_name compute.safebox.dev;
large_client_header_buffers 4 16k;
location / {
    proxy_pass http://127.0.0.1:3341;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 150s;
    proxy_intercept_errors off;
    proxy_cache off;
    proxy_next_upstream off;
}
```

Preserve the HTTP 402 status, the response and request `X-Cashu` headers,
and the request `Idempotency-Key`. Avoid logging these headers or bodies.
Use access controls and rate limits for the pilot. Payment alone does
not restrict who can send an unpaid request.

## Verify without spending

```sh
docker compose up -d --wait
docker compose ps
curl -fsS https://compute.safebox.dev/health
curl -fsS https://compute.safebox.dev/api/terms
curl -i https://compute.safebox.dev/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Check the price"}'
```

Expect a healthy gateway, the configured routes and an HTTP 402 with
`X-Cashu: creqA...`. These checks leave the wallet balance unchanged.
Test with disposable value before wider use. A failed model call leaves payment unattempted. A later wallet timeout requires reconciliation. See [recovery steps](api.md).

After changing settings, recreate with `docker compose up -d --force-recreate --wait`.
Keep the same data directory, receiver and relay.
