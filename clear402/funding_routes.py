"""Operator-pinned Clear funding endpoints. Never derive a connection from a token."""

import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from stroma import Keys

from .routes import Policy


@dataclass(frozen=True)
class Destination:
    credit: Policy
    socket: str
    receiver: str = ""
    relay: str = ""
    # Only a deliberately configured funding-only pin may omit an inference route.
    independent_session_name: str = ""

    @property
    def terms(self):
        return {
            "mint": self.credit.mint,
            "unit": self.credit.unit,
            "keyset_id": self.credit.keyset,
        }


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field")
    return obj


def configured(setting):
    if not setting:
        return
    groups = json.loads(setting, object_pairs_hook=unique)
    if not isinstance(groups, list) or not groups:
        raise ValueError("Expected a nonempty funding route list")
    for group in groups:
        required = {"mint", "socket", "credits"}
        if not isinstance(group, dict) or set(group) not in (
            required,
            required | {"receiver", "relay"},
        ):
            raise ValueError("Invalid funding mint configuration")
        if "receiver" in group:
            receiver, relay = group["receiver"], group["relay"]
            if not isinstance(receiver, str) or not isinstance(relay, str):
                raise ValueError("Invalid funding receiver")
            url = urlsplit(relay)
            if (
                url.scheme != "wss"
                or not url.hostname
                or url.username is not None
                or url.query
                or url.fragment
                or url.port == 0
                or any(c.isspace() for c in relay)
            ):
                raise ValueError("Invalid funding relay")
            if (
                not receiver.startswith("npub1")
                or Keys(pub_k=receiver).public_key_bech32() != receiver
            ):
                raise ValueError("Invalid funding receiver")
        credits = group["credits"]
        if not isinstance(credits, list) or not credits:
            raise ValueError("Missing funding credits")
        for item in credits:
            fields = {"unit", "keyset_id"}
            if not isinstance(item, dict) or set(item) not in (
                fields,
                fields | {"session_funding"},
            ):
                raise ValueError("Expected funding unit and keyset_id")
            name = ""
            if "session_funding" in item:
                option = item["session_funding"]
                if (
                    not isinstance(option, dict)
                    or set(option) != {"name", "allow_without_models"}
                    or option["allow_without_models"] is not True
                ):
                    raise ValueError("Expected explicit independent session funding")
                name = option["name"]
                if (
                    not isinstance(name, str)
                    or not 1 <= len(name) <= 80
                    or name.strip() != name
                    or not name.isprintable()
                ):
                    raise ValueError("Invalid session credit name")
            yield Destination(
                Policy(group["mint"], item["unit"], item["keyset_id"]),
                group["socket"],
                group.get("receiver", ""),
                group.get("relay", ""),
                name,
            )


def destinations(setting, legacy, routes, tokens):
    allowed = {(p.mint, p.unit, p.keyset) for p in routes}
    entries = [legacy] if legacy.socket else []
    entries.extend(configured(setting))
    sockets, mints, result = {}, {}, {}
    for dest in entries:
        p = dest.credit
        if not isinstance(dest.socket, str) or not Path(dest.socket).is_absolute():
            raise ValueError("Funding requires a private socket")
        path = Path(dest.socket).resolve()
        if path.exists() and not path.is_socket():
            raise ValueError("Funding requires a private socket")
        if dest.independent_session_name:
            if not tokens:
                raise ValueError("Independent session funding requires token refresh")
        elif (p.mint, p.unit, p.keyset) not in allowed:
            raise ValueError("Funding credit missing from inference routes")
        if not dest.receiver and not tokens:
            raise ValueError("Token-only funding requires CLEAR402_FUNDING_TOKENS=1")
        # Quote bodies identify a credit by unit and keyset, without a caller URL.
        key = (p.unit, p.keyset)
        binding = (path, dest.receiver, dest.relay)
        if (
            key in result
            or sockets.setdefault(path, p.mint) != p.mint
            or mints.setdefault(p.mint, binding) != binding
        ):
            raise ValueError("Duplicate or conflicting funding route")
        result[key] = dest
    return result
