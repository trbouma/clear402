# Docker deployment

Run one Clear402 container per receiving wallet and receipt database.
The supplied Compose file publishes port 3341 on host loopback. It connects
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
docker compose run --rm --no-deps clear402 python -c '
import json, os, urllib.request
from clear402 import ollama_url, load_routes
assert os.access("/run/secrets/receiver", os.R_OK)
with urllib.request.urlopen(ollama_url()+"/api/tags", timeout=5) as r:
    models = {item["name"] for item in json.load(r)["models"]}
missing = set(load_routes().values()) - models
if missing:
    raise SystemExit(f"Missing models {missing}")
print("Models listed and receiver file readable")'
docker compose up -d --wait
curl -fsS http://127.0.0.1:3341/health
curl -fsS http://127.0.0.1:3341/api/terms
```

Open [Agent chat](http://127.0.0.1:3341/). Sending a question requests
a quote. Confirming payment spends the supplied Mint Notes. Health covers
the gateway process and local initialization. Test external dependencies
separately before accepting value.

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
