"""Local allowlist for Clear payments and model routing."""

import base64
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import cbor2
import yaml
from acorn.token_codec import decode_cashu_token

from .openrouter import route_model


@dataclass(frozen=True)
class Policy:
    mint: str
    unit: str
    keyset: str
    price: int = 1

    def __post_init__(self):
        if not all(isinstance(v, str) for v in (self.mint, self.unit, self.keyset)):
            raise ValueError(
                "Mint, unit and keyset must be strings. Quote the keyset ID."
            )
        if type(self.price) is not int or not 1 <= self.price <= 2**53 - 1:
            raise ValueError("Price must be a positive safe integer")
        url = urlsplit(self.mint)
        if (
            not url.hostname
            or url.port == 0
            or url.username is not None
            or re.search(r"[\s?#\\]", self.mint)
            or self.mint.endswith("/")
            or url.scheme != "https"
            and not (
                url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}
            )
        ):
            raise ValueError("Configure a canonical HTTPS mint or loopback HTTP mint")
        if not re.fullmatch(r"cmu-[0-9a-f]{16}", self.unit):
            raise ValueError("Expected current Clear fingerprint unit")
        if not re.fullmatch(r"01[0-9a-f]{64}", self.keyset):
            raise ValueError("Expected full Clear v2 keyset ID")

    def challenge(self):
        terms = {"a": self.price, "u": self.unit, "m": [self.mint]}
        return "creqA" + base64.urlsafe_b64encode(cbor2.dumps(terms)).decode()

    def validate(self, token):
        if len(token) > 8192 or not re.fullmatch(r"cashuB[A-Za-z0-9_-]+={0,2}", token):
            raise ValueError("Invalid token")
        decoded = decode_cashu_token(token)
        proofs = decoded.get_proofs()
        if (
            list(decoded.get_mints()) != [self.mint]
            or decoded.unit != self.unit
            or not proofs
            or any(not p.secret for p in proofs)
            or any(p.id != self.keyset or p.amount <= 0 for p in proofs)
            or len({p.secret for p in proofs}) != len(proofs)
            or sum(p.amount for p in proofs) != self.price
        ):
            raise ValueError("Expected exact payment for this route")
        return proofs


class RouteLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("Duplicate YAML field")
        return result


def load_routes():
    path = Path(os.getenv("CLEAR402_ROUTES", "routes.yaml"))
    if "CLEAR402_ROUTES" in os.environ or path.exists():
        try:
            config = yaml.load(path.read_text(encoding="utf-8"), Loader=RouteLoader)
        except yaml.YAMLError:
            raise ValueError(f"Invalid YAML in {path}") from None
        if not isinstance(config, dict) or set(config) != {"routes"}:
            raise ValueError("Expected only a top-level routes list")
        entries = config["routes"]
    else:
        entries = [
            {
                "mint": os.environ["CLEAR402_MINT"],
                "unit": os.environ["CLEAR402_UNIT"],
                "keyset": os.environ["CLEAR402_KEYSET"],
                "price": 1,
                "model": os.getenv("CLEAR402_MODEL", "gemma3:1b"),
            }
        ]
        for extra in json.loads(os.getenv("CLEAR402_EXTRA_ROUTES", "[]")):
            entries.append({"price": 1, **extra})

    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty routes list")
    routes = {}
    seen = set()
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or set(entry) - {"provider"} != {
            "mint",
            "unit",
            "keyset",
            "model",
            "price",
        }:
            raise ValueError(
                f"Route {index} requires mint, unit, keyset, model and price with optional provider"
            )
        policy = Policy(entry["mint"], entry["unit"], entry["keyset"], entry["price"])
        model = entry["model"]
        if not isinstance(model, str) or not model.strip() or model != model.strip():
            raise ValueError(f"Route {index} requires a model")
        identity = (policy.mint, policy.unit)
        if identity in seen:
            raise ValueError(f"Duplicate mint and unit at route {index}")
        seen.add(identity)
        routes[policy] = route_model(entry.get("provider", "ollama"), model)
    return routes
