"""Explicit, API-only sat offers for models already priced in sats."""

import json
import re
from dataclasses import dataclass

from .lightning import MINT
from .routes import MAX_SATS, Policy


@dataclass(frozen=True)
class CashPolicy(Policy):
    input_fee_ppk: int = 0
    max_fee: int = 0

    def _validate_asset(self):
        if (
            self.mint != MINT
            or self.unit != "sat"
            or not self.route_id
            or self.lightning_sats is not None
            or not re.fullmatch(r"00[0-9a-f]{14}|01[0-9a-f]{64}", self.keyset)
            or any(
                type(n) is not int or not 0 <= n <= MAX_SATS
                for n in (self.input_fee_ppk, self.max_fee)
            )
        ):
            raise ValueError("Invalid Cashu sat offer")

    def fee(self, count):
        return (count * self.input_fee_ppk + 999) // 1000


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate Cashu configuration key")
    return obj


def offers(routes, setting):
    config = json.loads(setting, object_pairs_hook=_unique)
    if not isinstance(config, dict) or set(config) != {
        "routes",
        "keyset",
        "input_fee_ppk",
        "max_fee",
        "max_tender",
    }:
        raise ValueError(
            "Expected Cashu routes, keyset, input_fee_ppk, max_fee and max_tender"
        )
    names = config["routes"]
    limit = config["max_tender"]
    if (
        not isinstance(names, dict)
        or not names
        or type(limit) is not int
        or not 0 < limit <= MAX_SATS
    ):
        raise ValueError("Invalid Cashu routes or tender limit")
    prices = {model: p.lightning_sats for p, model in routes.items()}
    ids = {p.route_id for p in routes}
    result = {}
    for name, model in names.items():
        if (
            name in ids
            or not isinstance(model, str)
            or not prices.get(model)
            or model in result.values()
        ):
            raise ValueError(
                "Require a unique Cashu route and a model with a sat price"
            )
        policy = CashPolicy(
            MINT,
            "sat",
            config["keyset"],
            prices[model],
            name,
            None,
            config["input_fee_ppk"],
            config["max_fee"],
        )
        if policy.fee(1) > policy.max_fee or policy.price + policy.fee(1) >= limit:
            raise ValueError("Cashu limits must permit positive change")
        result[policy] = model
    return result, limit
