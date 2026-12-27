"""Public prices derived from the gateway's active checkout policies."""

from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlencode

from aiohttp import web

from .hosted import NAMES, provider_for


def chat_link(policy, text, *, sats=False):
    query = {"mint": policy.mint, "unit": policy.unit}
    if policy.route_id:
        query["route"] = policy.route_id
    if sats:
        query["pay"] = "sats"
    return f'<a href="./?{escape(urlencode(query))}">{text}</a>'


def metered_table(offers):
    rows = []
    for offer in offers:
        if offer.paused:
            continue
        terms = offer.describe()
        rows.append(f"""<tr><th scope="row">{escape(offer.model)}<small>{escape(offer.route)}</small></th>
            <td>{"Coding" if offer.structured else "Chat"}</td>
            <td><details><summary>{escape(offer.friendly_name)}</summary>
            <small>{escape(terms["mint"])}<br>{escape(terms["unit"])}</small></details></td>
            <td>{offer.input_rate:,}</td><td>{offer.output_rate:,}</td>
            <td>{offer.tender_limit:,}</td></tr>""")
    if not rows:
        return ""
    return f"""<h2>Metered API rates</h2>
    <p>Input and output prices are credits per million tokens. Each call rounds up once to whole credits.
    Maximum tender is the largest token you can send. You set a separate spending limit per call.</p>
    <section tabindex="0" aria-label="Compare metered API rates"><table>
    <thead><tr><th scope="col">Model and route</th><th scope="col">Use</th>
    <th scope="col">Credit</th><th scope="col">Input / 1M</th><th scope="col">Output / 1M</th>
    <th scope="col">Maximum tender</th></tr></thead><tbody>{"".join(rows)}</tbody>
    </table></section>"""


def rates_handler(routes, describe, preview, paid_stub, briefing=None, meters=()):
    template = Template(Path(__file__).with_name("rates.html").read_text())
    models = {}
    credits = {}
    for policy, model in routes.items():
        currency = (policy.mint, policy.unit)
        credits.setdefault(currency, describe(policy)["friendly_name"] or policy.unit)
        models.setdefault(model, {})[currency] = policy

    columns = []
    for (mint, unit), name in credits.items():
        columns.append(f"""<th scope="col"><details>
            <summary>{escape(name)}</summary>
            <small>{escape(mint)}<br>{escape(unit)}</small>
            </details></th>""")
    lightning = any("lightning_sats" in describe(p) for p in routes)
    if lightning:
        columns.append('<th scope="col">Lightning</th>')

    rows = []
    for model, offers in models.items():
        first = next(iter(offers.values()))
        name = provider_for(model)
        label = describe(first)["model"].removeprefix(name + "://")
        provider = NAMES[name]
        if preview or paid_stub:
            provider = "No model connected"
        cells = []
        for currency in credits:
            policy = offers.get(currency)
            if policy:
                value = chat_link(policy, f"{policy.price:,} CMU")
            else:
                value = '<span aria-label="Unavailable">—</span>'
            cells.append(f"<td>{value}</td>")
        if lightning:
            link = (
                chat_link(first, f"{first.lightning_sats:,} sats", sats=True)
                if first.lightning_sats is not None
                else '<span aria-label="Unavailable">—</span>'
            )
            cells.append(f'<td class="sats">{link}</td>')
        rows.append(f"""<tr><th scope="row">{escape(label)}<small>{provider}</small></th>
            {"".join(cells)}</tr>""")
    note = "Choose a price to open the chat. You can review the total before paying."
    if preview:
        note = "Preview only. Prices are simulated and no payment is collected."
    elif paid_stub:
        note = "Payment test. These prices buy scripted replies using real payments."
    page = template.substitute(note=note, columns="".join(columns), rows="".join(rows))

    if briefing:
        asset = escape(briefing.friendly_name or briefing.policy.unit)
        page = page.replace("</table>", f'</table><p><a href="briefings">World Brief · Mistral Small 3.2</a> — {briefing.policy.price} {asset} per briefing</p>', 1)

        if briefing.wire:
            page = page.replace("</table>", f'</table><p><a href="/briefings/gdelt">World Brief · GDELT · Nemotron 3.5 Super VL</a> — 1 {asset} per briefing</p>', 1)

    page = page.replace("</main>", metered_table(meters) + "</main>")

    async def rates(request):
        return web.Response(
            text=page,
            content_type="text/html",
            headers={
                "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
            },
        )

    return rates
