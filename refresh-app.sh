#!/bin/sh
set -eu

cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"

usage() {
    echo 'Usage: ./refresh-app.sh [--timeout SECONDS]'
    echo 'Pull, rebuild and recreate the existing Clear402 service. Default health timeout: 120 seconds.'
}
fail() { echo "$1" >&2; exit 1; }

timeout=120
case "$#:${1:-}" in
    0:) ;;
    1:-h|1:--help) usage; exit 0 ;;
    2:--timeout) timeout=$2 ;;
    *) usage >&2; exit 2 ;;
esac
case "$timeout" in
    ''|0*|*[!0-9]*|?????*) usage >&2; exit 2 ;;
esac
if [ "$timeout" -gt 3600 ]; then usage >&2; exit 2; fi

git diff --quiet && git diff --cached --quiet ||
    fail 'Tracked changes found. Preserve them before refreshing.'
docker compose version >/dev/null || fail 'Docker Compose is required.'
docker info >/dev/null || fail 'Docker is unavailable.'
command -v python3 >/dev/null || fail 'Python 3 is required to check deployment settings.'

# Discover the existing deployment even if preview was started with -f.
container=$(docker ps -aq --filter "label=com.docker.compose.project.working_dir=$PWD" \
    --filter label=com.docker.compose.service=clear402 --filter label=com.docker.compose.oneoff=False)
case "$container" in
    ''|*[!a-f0-9]*) fail 'Expected one existing Clear402 container in this checkout. Use Compose for initial startup.' ;;
esac
project=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$container")
files=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' "$container")
case "$files" in
    "$PWD/compose.preview.yaml") set -- -f compose.preview.yaml ;;
    "$PWD/docker-compose.yaml") set -- -f docker-compose.yaml ;;
    "$PWD/docker-compose.yaml,$PWD/compose.beelink.yaml")
        set -- -f docker-compose.yaml -f compose.beelink.yaml ;;
    *) fail 'Unrecognized Compose files. Review the existing deployment before refreshing.' ;;
esac
set -- -p "$project" "$@"

echo 'Pulling fast-forward updates...'
git pull --ff-only
docker compose "$@" config --quiet
# Compare settings without sourcing .env or printing private configuration.
docker compose "$@" config --format json | python3 -c '
import json, subprocess, sys

config = json.load(sys.stdin)
service = config["services"]["clear402"]
old = json.loads(subprocess.check_output(["docker","inspect",sys.argv[1]]))[0]
env = dict(item.split("=",1) for item in old["Config"]["Env"])
def mode(settings):
    if settings.get("CLEAR402_PREVIEW") == "1":
        return "preview"
    return settings.get("CLEAR402_MODE", "ollama")
current = mode(env)
if mode(service["environment"]) != current:
    sys.exit("Payment mode changed. Use Compose explicitly to switch modes.")
mounts = [m for m in service["volumes"] if m["target"] == "/app/data"]
expected = []
for mount in mounts:
    source = mount["source"]
    if mount["type"] == "volume":
        source = config["volumes"][source]["name"]
    expected.append((mount["type"],source))
actual = [(m["Type"],m.get("Name") or m["Source"]) for m in old["Mounts"] if m["Destination"] == "/app/data"]
if actual != expected or (current != "preview" and len(actual) != 1):
    sys.exit("Receipt storage changed. Verify the database before recreating Clear402.")
print("Refreshing Clear402 in",current,"mode.")
' "$container"

docker compose "$@" build clear402
if ! docker compose "$@" up --detach --no-deps --no-build --force-recreate \
    --wait --wait-timeout "$timeout" clear402; then
    docker compose "$@" ps --all clear402 >&2 || true
    fail 'Clear402 startup failed. Review docker compose logs locally before sharing any diagnostics.'
fi
docker compose "$@" ps clear402
echo 'Clear402 is healthy.'
