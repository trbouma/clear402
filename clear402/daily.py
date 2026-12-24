"""A dated, editorial Daily Mix. No model call or feed fetch during checkout."""

import hashlib
import re
from dataclasses import replace
from datetime import UTC, datetime
from typing import ClassVar

from aiohttp import web

from . import briefings, change, completions
from .daily_cards import DECKS
from .decisions import canonical, strict_json


def today():
    return datetime.now(UTC).date()


def edition(day):
    return hashlib.sha256(f"daily-mix-v1:{day}".encode()).hexdigest()


def collection(day):
    # Walk each deck in groups of 16. Adjacent days have no overlap.
    # A stable per-day ordering also survives a service restart.
    key = edition(day)
    cards = []
    for deck in DECKS:
        start = day.toordinal() * 16 % len(deck)
        group = (deck + deck)[start : start + 16]
        cards.extend(
            sorted(group, key=lambda s: hashlib.sha256((key + s).encode()).digest())
        )
    return {"edition_id": key, "date": day.isoformat(), "cards": cards}


class Daily:
    route = "daily-mix"
    model = "clear402://daily-mix-v1"
    capability: ClassVar[dict] = {
        "operation": "daily-mix",
        "version": 1,
        "per_category": 16,
    }

    def __init__(self, source, routes):
        if not source or any(p.route_id == self.route for p in routes):
            raise ValueError(
                "Daily Mix requires World Brief and a reserved daily-mix route"
            )
        base = source.policy
        self.policy = replace(base, route_id=self.route, price=1)
        self.changes = {}
        if base in source.changes:
            offer = source.changes[base]
            self.changes[self.policy] = change.Offer.build(
                self.policy, self.model, offer.limit, offer.journal
            )

    def terms(self):
        p = self.policy
        terms = dict(
            self.capability,
            route_id=self.route,
            model=self.model,
            price=p.price,
            mint=p.mint,
            unit=p.unit,
            keyset=p.keyset,
            early_reply=False,
            preview=False,
            paid_stub=False,
            challenge=p.challenge(),
        )
        if self.changes:
            terms["change"] = self.changes[p].describe()
        return terms

    async def infer(self, key):
        # charge() returns a bound receipt before calling infer, even after midnight.
        day = today()
        if key != edition(day):
            raise briefings.Unavailable
        return canonical(dict(collection(day), model=self.model))

    def response(self, result):
        payload = strict_json(result["detail"])
        if "payment" in result:
            payload["payment"] = result["payment"]
        return web.json_response(dict(payload, settlement="settled"))

    def register(self, app, charge):
        async def purchase(request):
            if list(request.query.items()) != [("route", self.route)]:
                return completions.error(400, "Select daily-mix.", "invalid_route")
            try:
                data = await request.json(loads=strict_json)
            except (ValueError, LookupError, RecursionError, web.HTTPBadRequest):
                return completions.error(400, "Expected JSON.", "invalid_request")
            paid = "X-Cashu" in request.headers or "Authorization" in request.headers
            if not paid and data == {}:
                day = today()
                return web.json_response(
                    dict(self.terms(), edition_id=edition(day), date=day.isoformat()),
                    status=402,
                    headers={
                        "X-Cashu": self.policy.challenge(),
                        "Cache-Control": "no-store",
                    },
                )
            if (
                not paid
                or not isinstance(data, dict)
                or set(data) != {"edition_id"}
                or not isinstance(data["edition_id"], str)
                or not re.fullmatch("[0-9a-f]{64}", data["edition_id"])
            ):
                return completions.error(
                    400, "Review today's collection first.", "invalid_request"
                )
            return await completions.purchase(
                request,
                self.policy,
                self.model,
                data["edition_id"],
                (),
                self.changes,
                charge,
                decision=self,
            )

        app.router.add_post("/v1/collections", purchase)
