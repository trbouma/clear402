"""Local allowlist for Clear payments and model routing."""

import base64
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

import cbor2
import yaml
from acorn.token_codec import decode_cashu_token

from .hosted import route_model

DEFAULT_SATS = 21
MAX_SATS = 2_100_000_000_000_000


@dataclass(frozen=True)
class Policy:
    mint: str
    unit: str
    keyset: str
    price: int = 1
    route_id: str = ""
    lightning_sats: int | None = DEFAULT_SATS

    def terms(self):
        # Preserve the exact original QR terms and prepaid account digests.
        values = asdict(self)
        if not self.route_id:
            del values["route_id"]
        if self.lightning_sats == DEFAULT_SATS:
            del values["lightning_sats"]
        return values

    def __post_init__(self):
        if not all(isinstance(v, str) for v in (self.mint, self.unit, self.keyset)):
            raise ValueError(
                "Mint, unit and keyset must be strings. Quote the keyset ID."
            )
        if type(self.price) is not int or not 1 <= self.price <= 2**53 - 1:
            raise ValueError("Price must be a positive safe integer")
        if not isinstance(self.route_id, str) or (
            self.route_id
            and not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", self.route_id)
        ):
            raise ValueError("Invalid route ID")
        if self.lightning_sats is not None and (
            type(self.lightning_sats) is not int
            or not 1 <= self.lightning_sats <= MAX_SATS
        ):
            raise ValueError(
                "Expected a positive whole sat price or null to disable Lightning"
            )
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
        self._validate_asset()

    def _validate_asset(self):
        if not re.fullmatch(r"cmu-[0-9a-f]{16}", self.unit):
            raise ValueError("Expected current Clear fingerprint unit")
        if not re.fullmatch(r"01[0-9a-f]{64}", self.keyset):
            raise ValueError("Expected full Clear v2 keyset ID")

    def challenge(self):
        terms = {"a": self.price, "u": self.unit, "m": [self.mint]}
        return "creqA" + base64.urlsafe_b64encode(cbor2.dumps(terms)).decode()

    def validate(self, token):
        proofs = self.token_proofs(token)
        if sum(p.amount for p in proofs) != self.price:
            raise ValueError("Expected exact payment for this route")
        return proofs

    def token_proofs(self, token, *, max_chars=8192):
        if len(token) > max_chars or not re.fullmatch(r"cashuB[A-Za-z0-9_-]+={0,2}", token):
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
        ):
            raise ValueError("Expected exact payment for this route")
        return proofs


class RouteLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("Duplicate YAML field")
        return result


def validate_routes(routes):
    ids, defaults, offers = set(), set(), set()
    sats = {}
    for p, model in routes.items():
        pair = (p.mint, p.unit)
        if p.route_id:
            if p.route_id in ids:
                raise ValueError("Duplicate route ID")
            ids.add(p.route_id)
        elif pair in defaults:
            raise ValueError("Duplicate mint and unit require an explicit route_id")
        else:
            defaults.add(pair)
        if (pair, model) in offers:
            raise ValueError("Duplicate model for this mint and unit")
        offers.add((pair, model))
        if sats.setdefault(model, p.lightning_sats) != p.lightning_sats:
            raise ValueError("Use one Lightning price per model")


def select_route(routes, default, query):
    if any(len(query.getall(k, [])) > 1 for k in ("route", "unit", "mint")):
        return None
    unit, mint, route_id = (query.get(k) for k in ("unit", "mint", "route"))
    if route_id is not None:
        return next(
            (
                p
                for p in routes
                if route_id
                and p.route_id == route_id
                and (unit is None or p.unit == unit)
                and (mint is None or p.mint == mint)
            ),
            None,
        )
    if unit is None and mint is None:
        return default
    matches = [p for p in routes if p.unit == unit and (mint is None or p.mint == mint)]
    if len({p.mint for p in matches}) > 1:
        return None
    if len(matches) == 1:
        return matches[0]
    return next((p for p in matches if not p.route_id), None)


def expand_rates(config):
    """Turn a model-by-credit price sheet into ordinary payment routes."""
    credits, rates = config["credits"], config["rates"]
    if (
        not isinstance(credits, dict)
        or not credits
        or not isinstance(rates, list)
        or not rates
    ):
        raise ValueError("Expected a credits mapping and a nonempty rates list")
    offers = {}
    identities = set()
    for name, fields in credits.items():
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(fields, dict)
            or set(fields) != {"mint", "unit", "keyset"}
        ):
            raise ValueError("Each credit requires a name, mint, unit and keyset")
        policy = Policy(**fields)
        identity = (policy.mint, policy.unit)
        if identity in identities:
            raise ValueError("Duplicate credit identity")
        identities.add(identity)
        offers[name] = []

    models = set()
    for i, row in enumerate(rates, 1):
        if (
            not isinstance(row, dict)
            or set(row) - {"provider", "lightning_sats"} != {"model", "prices"}
            or not isinstance(row["model"], str)
            or not isinstance(row["prices"], dict)
            or not row["prices"]
        ):
            raise ValueError(f"Rate {i} requires a model and credit prices")
        model = route_model(row.get("provider", "ollama"), row["model"])
        if model in models:
            raise ValueError(f"Duplicate model at rate {i}")
        models.add(model)
        for name, value in row["prices"].items():
            if name not in credits:
                raise ValueError(f"Unknown credit at rate {i}")
            if isinstance(value, dict):
                if set(value) != {"price", "route_id"}:
                    raise ValueError(f"Expected price and route_id at rate {i}")
            else:
                value = {"price": value}
            offers[name].append(
                {
                    **credits[name],
                    "provider": row.get("provider", "ollama"),
                    "model": row["model"],
                    "lightning_sats": row.get("lightning_sats", DEFAULT_SATS),
                    **value,
                }
            )
    # Credit order preserves the legacy default even when models are regrouped.
    return [entry for group in offers.values() for entry in group]


def load_routes():
    return load_sheet()[0]


def load_sheet():
    metered = []

    path = Path(os.getenv("CLEAR402_ROUTES", "routes.yaml"))
    if "CLEAR402_ROUTES" in os.environ or path.exists():
        try:
            config = yaml.load(path.read_text(encoding="utf-8"), Loader=RouteLoader)
        except yaml.YAMLError:
            raise ValueError(f"Invalid YAML in {path}") from None
        if isinstance(config, dict) and "metered" in config:
            metered = config.pop("metered")
            if not isinstance(metered, list):
                raise ValueError("Expected a metered rate list")
        if isinstance(config, dict) and set(config) == {"credits", "rates"}:
            entries = expand_rates(config)
        elif isinstance(config, dict) and set(config) == {"routes"}:
            entries = config["routes"]
        else:
            raise ValueError("Expected a routes list or a credits and rates sheet")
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
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or set(entry) - {
            "provider",
            "route_id",
            "lightning_sats",
        } != {
            "mint",
            "unit",
            "keyset",
            "model",
            "price",
        }:
            raise ValueError(
                f"Route {index} requires mint, unit, keyset, model and price"
            )
        if "route_id" in entry and not entry["route_id"]:
            raise ValueError(f"Expected a nonempty route_id at route {index}")
        policy = Policy(
            entry["mint"],
            entry["unit"],
            entry["keyset"],
            entry["price"],
            entry.get("route_id", ""),
            entry.get("lightning_sats", DEFAULT_SATS),
        )
        model = entry["model"]
        if not isinstance(model, str) or not model.strip() or model != model.strip():
            raise ValueError(f"Route {index} requires a model")
        if policy in routes:
            raise ValueError(f"Duplicate route {index}")
        routes[policy] = route_model(entry.get("provider", "ollama"), model)
    validate_routes(routes)
    return routes, metered
