"""One public service directory, rendered as JSON and accessible HTML."""

from html import escape
from pathlib import Path
from string import Template

from aiohttp import web

from . import gdelt, hosted, metered


def register(
    app,
    *,
    version,
    preview,
    stub,
    routes,
    cash,
    meters,
    decisions,
    briefing,
    collection,
    funding,
    session_catalogue=None,
    image_terms=None,
    svg_terms=None,
):
    # Only advertise public operations. Never serialize handlers, credentials or
    # recovery-only offers. Keep large catalogues behind same-origin links.
    registered = {(r.method, r.resource.canonical) for r in app.router.routes()}
    services = {}
    endpoints = {
        "resources": [("GET", "/api/free"), ("GET", "/api/paid")],
        "chat": [("GET", "/api/terms"), ("POST", "/api/chat")],
        "prepaid": [
            ("POST", "/api/prepay"),
            ("GET", "/api/prepay"),
            ("POST", "/api/prepay/chat"),
        ],
        "checkout": [
            ("POST", "/api/qr"),
            ("POST", "/api/qr/lightning"),
            ("GET", "/api/qr"),
            ("POST", "/api/qr/retry"),
            ("POST", "/api/briefings/qr"),
        ],
        "payments": [("GET", "/api/settlement"), ("POST", "/v1/payments/cancel")],
    }
    for name, paths in endpoints.items():
        methods = [{"method": m, "path": p} for m, p in paths if (m, p) in registered]
        if methods:
            services[name] = {"endpoints": methods}

    offers = {}
    if ("GET", "/v1/models") in registered:
        offers["fixed"] = routes + cash
        for name, structured in (("metered", False), ("metered-coding", True)):
            items = [
                m.describe()
                for m in meters
                if not m.paused and m.structured == structured
            ]
            if items:
                offers[name] = items
        if decisions:
            offers["decisions"] = [decisions.describe()]
        if briefing:
            offers["briefings"] = [b.describe() for b in briefing.variants()]
        if collection:
            p = collection.policy
            offers["collections"] = [
                {
                    "model": collection.model,
                    "route_id": collection.route,
                    "price": p.price,
                    "mint": p.mint,
                    "unit": p.unit,
                    "keyset": p.keyset,
                }
            ]
        for name, rows in offers.items():
            catalogue = "/v1/models"
            if name == "collections":
                catalogue = "/api/terms?route=" + collection.route
            elif name != "fixed":
                catalogue += "?operation=" + name
            services[name] = {
                "catalogue": catalogue,
                "offers": len(rows),
                "post": "/v1/"
                + (
                    name
                    if name in ("decisions", "briefings", "collections")
                    else "chat/completions"
                ),
            }
    credits = funding.get("funding_credits", [])
    if credits or session_catalogue:
        services["funding"] = {
            "credits": "#/funding_credits",
            "offers": len(credits),
            "endpoints": [
                {"method": method, "path": path}
                for method, path in sorted(registered)
                if method in ("GET", "POST") and path.startswith("/v1/funding/")
            ],
        }
    if image_terms:
        from .session_images import CATALOGUE, POST

        services["images"] = {
            "catalogue": CATALOGUE,
            "post": POST,
            "authentication": "session",
            "offers": 1,
            "offer": image_terms,
        }
    if svg_terms:
        from .session_images import CATALOGUE, POST

        services["vectors"] = {
            "catalogue": CATALOGUE + "?format=svg",
            "post": POST,
            "authentication": "session",
            "offers": 1,
            "offer": svg_terms,
        }
    info = {
        **funding,
        "name": "Clear402",
        "version": version,
        "description": "Real payment for scripted replies"
        if stub
        else "HTTP 402 gateway for Clear Mint Notes",
        "capabilities": ["preview"]
        if preview
        else ["cashuB", "cashub1", "chat", "exact-payment"],
        "routes": routes,
        "discovery_version": 1,
        "links": {
            "services": "/services",
            "rates": "/rates",
            "health": "/health",
            "chat": "/",
        },
        "services": services,
    }
    if decisions:
        info["links"]["decisions"] = "/decisions"
    if briefing:
        info["links"]["briefings"] = "/briefings"
        if briefing.wire:
            info["links"]["gdelt"] = "/briefings/gdelt"

    monitored = {m.route: m for m in meters if m.monitor and not m.paused}

    def snapshot():
        if session_catalogue:
            credits[:] = session_catalogue.offers(True)["funding_credits"]
            services["funding"]["offers"] = len(credits)
        # Keep volatile status out of signed terms and recovery identities.
        status = {route: m.monitor.status(m.model) for route, m in monitored.items()}
        if all(state == "Online" for state in status.values()):
            return info, offers, status
        active = offers.copy()
        available = services.copy()
        for name in ("metered", "metered-coding"):
            if name not in offers:
                continue
            rows = [
                row
                for row in offers[name]
                if status.get(row["route_id"], "Online") == "Online"
            ]
            if rows:
                active[name] = rows
                available[name] = dict(services[name], offers=len(rows))
            else:
                del active[name], available[name]
        return dict(info, services=available), active, status

    async def directory(request):
        return web.json_response(snapshot()[0])

    template = Template(Path(__file__).with_name("services.html").read_text())

    async def page(request):
        current, active, status = snapshot()
        unavailable = [
            (monitored[route].model, state)
            for route, state in status.items()
            if state != "Online"
        ]
        return web.Response(
            text=render(
                template, current, active, credits, preview, stub, status, unavailable
            ),
            content_type="text/html",
            headers={
                "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
            },
        )

    app.router.add_get("/info", directory)
    app.router.add_get("/services", page)


TITLES = {
    "fixed": "Fixed-price inference",
    "metered": "Metered text",
    "metered-coding": "Metered coding",
    "decisions": "Decisions",
    "briefings": "World Brief",
    "collections": "Daily Mix",
    "resources": "HTTP 402 resources",
    "funding": "Funding operations",
    "chat": "Browser chat",
    "prepaid": "Prepaid chat",
    "checkout": "QR checkout",
    "payments": "Settlement and cancellation",
}


def identity(row):
    return row["mint"], row["unit"], row["keyset"]


DESCRIPTIONS = {
    "metered-coding": "For agents such as Goose. The model can request a tool call. Your application decides whether to execute it.",
    "metered": "For conversations and generated text, including code. These offers do not include tool calls.",
    "fixed": "Pay a set price per request. Tool support applies only to the payment options marked below.",
    "decisions": "Ask a question and receive a structured decision.",
    "briefings": "Choose a compact news summary from the standard feeds or the GDELT edition.",
    "collections": "Request a dated collection of curated cards through the API.",
}


def price_label(row):
    if "output_per_million" not in row:
        price = f"{row['price']:,} per request"
        if row.get("lightning_sats"):
            price += f"<small>or {row['lightning_sats']:,} sats via Lightning</small>"
        return price

    rate = row["output_per_million"]
    inputs = f"{row['input_per_million']:,} input"
    if "cached_input_per_million" in row:
        inputs = (
            f"{row['input_per_million']:,} uncached input · "
            f"{row['cached_input_per_million']:,} cached input"
        )
    summary = ""
    if (
        row["input_per_million"] == 0
        and row.get("cached_input_per_million", 0) == 0
        and rate
        and 1_000_000 % rate == 0
    ):
        tokens = 1_000_000 // rate
        unit = "output token" if tokens == 1 else f"{tokens:,} output tokens"
        summary = f"<b>1 credit per {unit}</b><small>Free input</small>"
    rates = f"{inputs} · {rate:,} output"
    if summary:
        return f"{summary}<details><summary>Rates per million tokens</summary>{rates}</details>"
    return f"<b>Credits per million tokens</b><small>{rates}</small>"


def offer_row(name, row, names, simulated, status):
    asset = escape(row.get("friendly_name") or names.get(identity(row)) or row["unit"])
    model = row["model"]
    route = row.get("route_id", "")
    provider = hosted.NAMES[hosted.provider_for(model)]
    if name == "collections":
        provider = "Clear402"
    elif simulated:
        provider = "No model connected"
    elif metered.BOUMSTER_MODELS.get(route) == model:
        provider = "Boumster · Ollama"
    coding = row.get("coding") or {}
    tags = [status[route]] if route in status else []
    if coding.get("tools"):
        tags.append("Tool calls")
        if coding.get("image_input"):
            tags.append("Image input")
    elif name in ("metered", "fixed") and not simulated:
        tags.append("Chat only")
    if name == "briefings":
        tags.append("GDELT edition" if route == gdelt.ROUTE else "Standard edition")
    if coding.get("thinking") is False:
        tags.append("Thinking off")
    limit = row.get("output_limit", coding.get("max_tokens"))
    limits = []
    if limit:
        limits.append(f"Up to {limit:,} output tokens")
    if coding.get("context_tokens"):
        limits.append(f"{coding['context_tokens']:,}-token context")
    if row.get("max_charge_limit"):
        limits.append(f"Up to {row['max_charge_limit']:,} credits per call")
    if row.get("max_words"):
        limits.append(f"Up to {row['max_words']:,} words")
    badges = "".join(f'<span class="badge">{tag}</span>' for tag in tags)
    route_label = f"<small>{escape(route)}</small>" if route else ""
    details = "".join(f"<small>{line}</small>" for line in limits)
    return (
        f"<li><div><b>{escape(model)}</b>{route_label}"
        f'<div class="features">{provider}{badges}</div></div>'
        f"<div>{asset}<small>{escape(row['mint'])}</small>{details}</div>"
        f"<div>{price_label(row)}</div></li>"
    )


def render(template, info, offers, credits, preview, stub, status, unavailable):
    services = info["services"]
    names = {
        identity(r): r["friendly_name"] for r in info["routes"] if r["friendly_name"]
    }
    sections = []
    jumps = []
    for name, description in DESCRIPTIONS.items():
        rows = offers.get(name)
        if not rows:
            continue
        service = services[name]
        title = TITLES[name]
        jumps.append(f'<a href="#{name}">{title} <span>{len(rows)}</span></a>')
        cells = "".join(
            offer_row(name, row, names, preview or stub, status) for row in rows
        )
        if name.startswith("metered"):
            description += " Charges round up to whole credits per call. Your budget and context can reduce the output limit."
        sections.append(
            f'<section id="{name}"><h2>{title}</h2><p>{description}</p><ul>{cells}</ul>'
            f'<footer><a href="{escape(service["catalogue"])}">View terms (JSON)</a>'
            f"<code>POST {service['post']}</code></footer></section>"
        )
    if "vectors" in services:
        service = services["vectors"]
        offer = service["offer"]
        jumps.append('<a href="#vectors">Vector graphics <span>1</span></a>')
        sections.append(
            '<section id="vectors"><h2>Vector graphics</h2>'
            f"<p>Recraft V4 · Cheaper Inference · One native SVG · {escape(offer['model'])}</p>"
            f"<p>{offer['output_per_million']:,} Inference Credits per million delivered SVG tokens · "
            f"Free input · Up to {offer['max_charge']:,} credits per image</p>"
            "<p>Clear402 counts the entire SVG file, including metadata, with the Qwen3 tokenizer. "
            "Requires a Prepaid Key funded with Clear Brazil Inference Credits. Download for 24 hours while the session remains open.</p>"
            f"<footer><code>GET {service['catalogue']}</code><code>POST {service['post']}</code></footer></section>"
        )
    if "images" in services:
        service = services["images"]
        offer = service["offer"]
        price = (
            f"{offer['price']:,} Inference Credits per image"
            if "price" in offer
            else f"{offer['output_per_million']:,} Inference Credits per million output tokens · Free input · "
            f"Up to {offer['max_charge']:,} credits per image"
        )
        jumps.append('<a href="#images">Image generation <span>1</span></a>')
        sections.append(
            '<section id="images"><h2>Image generation</h2>'
            f"<p>{escape(offer['model'])} · OpenRouter · One 1,024 × 1,024 PNG · Low quality</p>"
            f"<p>{price} · Requires a Prepaid Key funded with Clear Brazil Inference Credits. "
            "Download for 24 hours while the session remains open.</p>"
            f"<footer><code>GET {service['catalogue']}</code><code>POST {service['post']}</code></footer></section>"
        )
    if credits:
        jumps.append(
            f'<a href="#funding">Funding gateway <span>{len(credits)}</span></a>'
        )
        cells = []
        for row in credits:
            key = row["mint"], row["unit"], row["keyset_id"]
            independent = row.get("session_funding", {})
            label = escape(independent.get("name") or names.get(key) or row["unit"])
            limit = row.get("max_quote_amount", row["max_amount"])
            actions = [
                title
                for field, title in (
                    ("quote", f"QR top-up limit {limit:,}"),
                    ("status", "Status"),
                    ("claim", "Claim"),
                    ("refresh", "Refresh"),
                    ("split", "Split"),
                    ("checkstate", "Check proofs"),
                )
                if field in row
            ]
            if independent.get("allow_without_models"):
                actions.append("Session funding without a model")
            cells.append(
                f"<li><div><b>{label}</b><small>{escape(row['unit'])}</small></div>"
                f"<div>{escape(row['mint'])}</div><div>{' · '.join(actions)}</div></li>"
            )
        sections.append(
            f'<section id="funding"><h2>Funding gateway</h2><ul>{"".join(cells)}</ul>'
            '<footer><a href="/info">Credit identities, limits and endpoints (JSON)</a></footer></section>'
        )
    operations = []
    for name, service in services.items():
        if "endpoints" in service:
            paths = "".join(
                f"<code>{e['method']} {e['path']}</code>" for e in service["endpoints"]
            )
            operations.append(f"<div><h3>{TITLES[name]}</h3>{paths}</div>")
    links = "".join(
        f'<a href="{path}">{title}</a>'
        for key, title in (
            ("chat", "Chat"),
            ("decisions", "Decisions"),
            ("briefings", "World Brief"),
            ("gdelt", "GDELT edition"),
            ("rates", "Rates"),
            ("health", "Health"),
        )
        if (path := info["links"].get(key))
    )
    note = (
        "Preview only. No payment is collected."
        if preview
        else (
            "Payment test. Real payments buy scripted replies."
            if stub
            else "Compare active offers, model capabilities and accepted credits. Browsing is free."
        )
    )
    notice = ""
    if unavailable:
        models = "".join(
            f'<div><b>{escape(model)}</b> <span class="badge">{state}</span></div>'
            for model, state in unavailable
        )
        notice = (
            '<aside role="status"><strong>Boumster · Ollama</strong>'
            f"{models}<p>New requests for these models are unavailable. "
            "Refresh the page to check again. Saved payments can still be recovered.</p></aside>"
        )
    return template.substitute(
        notice=notice,
        note=note,
        jumps="".join(jumps),
        links=links,
        sections="".join(sections),
        operations="".join(operations),
    )
