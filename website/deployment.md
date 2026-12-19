# Docker deployment

Run one Clear402 container per receiving wallet and receipt database.
The supplied Compose file publishes port 3341 on host loopback by default. See [Beelink and VPN](beelink.md) for a remote model or proxy. It connects
to the existing Clear mint at `https://clear.safebox.dev`. The mint, relay
and model server run independently.

## Prepare the receiver

1. Install Docker with Compose and start the engine. Clone the [Clear402 repository](https://github.com/trbouma/clear402) and work in its root.
2. Initialize a dedicated receiving wallet in [Safebox-Acorn](https://github.com/trbouma/safebox-acorn). Keep the recovery material private. The gateway loads this wallet from its existing home relay.
3. Prepare the files once. Paste only the receiving wallet's nsec into the private file using a local editor. Keep mint, operator and treasurer keys out of the gateway.

```sh
umask 077
mkdir -p private
cp -n .env.example .env
touch private/receiver.nsec
chmod 700 private
chmod 600 private/receiver.nsec .env
```

Set `CLEAR402_RELAY` in `.env` to the wallet's home relay URL. Use a trusted
relay reachable from the container. On Linux, Compose file secrets retain
host permissions. Grant the container user (UID 10001) read access to the
key file, for example with `sudo setfacl -m u:10001:r private/receiver.nsec`.
Keep the containing directory private.

## Check the model

Start Ollama separately and install the model with `ollama pull gemma3:1b`.
Docker Desktop uses `http://host.docker.internal:11434` by default. On Linux
a host service bound only to loopback may be unreachable from the bridge.
Use a trusted private endpoint reachable by the container and set
`CLEAR402_OLLAMA_URL` accordingly. Avoid exposing Ollama to the public internet.

Review [the configured route](routes.md) before accepting payments.

```sh
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps clear402 test -r /run/secrets/receiver
docker compose run --rm --no-deps clear402 python -m clear402.check_models
docker compose up -d --wait
curl -fsS http://127.0.0.1:3341/health
curl -fsS http://127.0.0.1:3341/api/terms
```

Open [Agent chat](http://127.0.0.1:3341/). Sending a question requests
a quote. Confirming payment spends the supplied Mint Notes. Health covers
the gateway process and local initialization. Test external dependencies
separately before accepting value.

## OakGate QR checkout

QR checkout is optional and off by default. Use one gateway process,
the persistent receipts volume and a dedicated receiver. Its home relay
must be a public inbox reachable by both OakGate and Clear402. The request
advertises that relay and the receiver’s public key. Use a trusted WSS relay
and HTTPS for the chat. Use a Clear route with zero input fees and a current
keyset that matches the payer’s credits. The QR specifies the mint, unit
and amount. The gateway also checks the full keyset on receipt.

1. Set `CLEAR402_QR=1` in `.env`. Keep the existing receiver key and routes.
2. Run `docker compose up -d --build clear402`. Verify `"qr": true` in
   `GET /api/terms`. Preview mode does not offer QR checkout.
3. Choose a funded credit type and ask a short question. Check the price,
   then choose **Pay with OakGate · Show QR**. In OakGate Wallet, scan the
   code, check the mint and amount, and approve once. Both Ollama and
   paid-stub modes spend real credits. Paid-stub returns a scripted reply.
4. Watch for the answer in the same tab. Confirm one receipt in Acorn.
   Reloading that tab during checkout resumes the same request. Closing
   the checkout discards browser access and cannot cancel an in-flight payment.

The code displays for five minutes. The gateway checks for delayed delivery
for two more minutes. A saved image may still be payable later. If you paid
and see an expiry or review message, **do not pay again**. Give the operator
the payment reference. Compare it with the Acorn inbox, receipt and incoming
journal entry before taking action. Late, duplicate and mismatched payments
require manual reconciliation. There is no automatic refund.

Rate-limit checkout creation at the proxy. Keep the checkout header and
request bodies out of logs. The gateway limits active orders to 64 and stores
encrypted pending questions and completed answers in the receipts database.
Keep the same receiver key and back up the database. Finish pending orders
before changing routes, changing modes or disabling QR. Setting
`CLEAR402_QR=0` and recreating the service stops QR processing.

## Early chat replies

Set `CLEAR402_EARLY_REPLY=1` in the deployment's `.env` and recreate
the service to release pasted-token chat answers after one mint state check and
generation. Confirm `early_reply` on `/health`. The default is 0.
The operator bears the loss if a proof is invalid or spent elsewhere.
The spent list cannot confirm ownership or authenticity. Limit access and
request rates on public deployments. Set the flag back to 0 and recreate
to wait for payment again. Existing jobs will continue to settle.

The single worker stores encrypted tokens in the receipts database using
a key derived from the existing receiver secret. Preserve both across
restarts. Successful jobs clear the encrypted payload. Saved answers and
proof fingerprints remain for retry and reuse checks. After five failed
attempts the worker marks a job for manual review. Check counts locally.

```sh
docker compose exec -T clear402 python -c '
import os, sqlite3
db = sqlite3.connect(os.environ["CLEAR402_DB"])
print(db.execute("SELECT state, count(*) FROM settlement_jobs GROUP BY state").fetchall())'
```

Reconcile jobs marked `review` with the Acorn receipt journal and mint
before attempting recovery. Do not remove the volume or solicit a second
payment for an uncertain receipt. To test without live funds, run
`CLEAR402_EARLY_REPLY=1 poetry run python demo.py --check`
in the local demo environment.

## Refresh the gateway

For an existing deployment, use the same checkout and deployment settings
as the initial launch. The script requires Git, Python 3 and Docker Compose
with support for `up --wait --wait-timeout`. Finish any pending payments
before the brief restart.

```sh
./refresh-app.sh
```

The script checks for tracked edits, discovers the existing Compose project
and files, pulls using `git pull --ff-only` and checks the payment mode and
receipt mount. It builds before recreating only Clear402. It supports the
standalone preview, regular Compose and Beelink storage override. Use
`./refresh-app.sh --timeout 240` to increase the default 120-second health
wait. The timeout excludes the image build.

Use Compose explicitly for first startup or a deliberate change of mode or
storage. A failed health check prints container status. Review logs privately
and verify `/health` and `/api/terms` before resuming payments.

## Operate and recover

Stop with `docker compose down`. Keep the named receipts volume. Removing
volumes loses retry history. Before upgrading, stop the service and back up
the volume, settings and wallet recovery material securely. Preserve relay
state as well. Use the same Compose project name when restoring. Rebuild
with `docker compose up -d --build --wait`.

The first startup binds the database to the receiving wallet's public key.
For an existing unbound database, verify the wallet manually before upgrading.
If the binding fails, restore the matching wallet and database together.
Never start two gateways against the same wallet.

The database contains model answers, which may reveal prompts. Restrict
access to backups and logs. For remote access, terminate TLS at a trusted
proxy, suppress bearer headers and request bodies in logs, and apply access
and rate limits. This single-process pilot has no built-in user accounts.

## Documentation releases

Install `requirements-docs.txt` and run `mkdocs build --strict` locally.
Select **Settings → Pages → Source → GitHub Actions** once. Pull requests
build the site for review. Pushes to main publish the static site and run
a separate container check. Runtime wallet credentials stay on the Docker
host. GitHub Pages serves documentation only.
