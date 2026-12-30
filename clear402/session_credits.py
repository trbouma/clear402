"""Private, operator-selected Clear mint catalogues for session funding."""

import asyncio
import json
import logging
from collections import Counter
from contextlib import suppress
from pathlib import Path

from aiohttp import ClientError

from . import funding as f
from .funding_routes import Destination, unique
from .routes import Policy

INTERVAL = 60


def trusted(setting, pins):
    if not setting:
        return {}
    entries = json.loads(setting, object_pairs_hook=unique)
    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected trusted Clear mint list")
    sockets = {Path(p.socket).resolve(): p.credit.mint for p in pins.values()}
    mints = {mint: path for path, mint in sockets.items()}
    result = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"mint", "socket"}:
            raise ValueError("Expected mint and private socket")
        mint, socket = entry["mint"], entry["socket"]
        if not isinstance(socket, str) or not Path(socket).is_absolute():
            raise ValueError("Expected private mint socket")
        # Apply the same URL rules as a static Clear route. Never connect to this URL.
        Policy(mint, f.CREDIT.unit, f.CREDIT.keyset)
        path = Path(socket).resolve()
        if (
            mint in result
            or (path.exists() and not path.is_socket())
            or sockets.setdefault(path, mint) != mint
            or mints.setdefault(mint, path) != path
        ):
            raise ValueError("Conflicting trusted Clear mint or socket")
        result[mint] = str(path)
    return result


async def catalogue(socket, mint):
    info = await f.upstream(socket, "/v1/info")
    cap = info.get("clear_token_refresh")
    if (
        info.get("mint_url") != mint
        or not isinstance(cap, dict)
        or cap.get("mode") != "on"
        or cap.get("path") != "/v1/token/refresh"
        or type(cap.get("fee")) is not int
        or cap["fee"] != 0
        or cap.get("recovery_seconds") != f.RECOVERY_SECONDS
    ):
        raise ValueError("Mint refresh unavailable")
    rows = (await f.upstream(socket, "/v1/keysets"))["keysets"]
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("Invalid keyset list")
    counts = Counter(r.get("id") for r in rows)
    result = {}
    for row in rows:
        if (
            row.get("active") is not True
            or counts[row.get("id")] != 1
            or type(row.get("input_fee_ppk")) is not int
            or row["input_fee_ppk"] != 0
            or row.get("final_expiry") is not None
        ):
            continue
        try:
            policy = Policy(mint, row.get("unit"), row.get("id"))
        except ValueError:
            continue
        label = row.get("friendly_name") or row.get("friendly_alias")
        if not (
            isinstance(label, str)
            and label.isprintable()
            and 0 < len(label.strip()) <= 80
        ):
            label = policy.unit
        result[policy] = (label.strip(), row.get("public_listing") is True)
    return result


class Catalogue:
    def __init__(self, gateway, setting, pins):
        self.gateway = gateway
        self.sockets = trusted(setting, pins)
        self.active = {}
        self.public = {}

    async def update(self):
        async def fetch(mint, socket):
            try:
                return await asyncio.wait_for(catalogue(socket, mint), timeout=5)
            except (
                f.Failure,
                ClientError,
                OSError,
                TimeoutError,
                ValueError,
                TypeError,
                KeyError,
                RecursionError,
            ):
                logging.getLogger(__name__).warning(
                    "Session discovery unavailable for %s", mint
                )
                return {}

        batches = await asyncio.gather(*(fetch(m, s) for m, s in self.sockets.items()))
        active, public = {}, {}
        for batch in batches:
            for policy, (name, listed) in batch.items():
                key = (policy.unit, policy.keyset)
                pin = self.gateway.backends.get(key)
                if pin and pin.dest.credit.mint != policy.mint:
                    continue
                active[policy] = name
                if listed:
                    public[policy] = name
        self.active, self.public = active, public

    async def lifecycle(self, app):
        async def poll():
            while True:
                await asyncio.sleep(INTERVAL)
                await self.update()

        await self.update()
        task = asyncio.create_task(poll())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    def backend(self, terms):
        """Resolve an identity for validation or replay. Never authorize new funding here."""
        mint = terms["mint"]
        f.require(isinstance(mint, str))
        if mint not in self.sockets:
            return self.gateway.select(terms)
        try:
            policy = Policy(mint, terms["unit"], terms["keyset_id"])
        except ValueError:
            raise f.Failure(400, "invalid_credit") from None
        pin = self.gateway.backends.get((policy.unit, policy.keyset))
        if pin and pin.dest.credit.mint == mint:
            return pin
        return f.Backend(self.gateway, Destination(policy, self.sockets[mint]))

    def label(self, backend):
        return self.public.get(backend.dest.credit)

    def published(self):
        for policy in self.public:
            if (policy.unit, policy.keyset) not in self.gateway.backends:
                yield f.Backend(
                    self.gateway, Destination(policy, self.sockets[policy.mint])
                )
