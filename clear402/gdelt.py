"""GDELT Article List discovery. Never fetch article URLs or trust headline text."""

import asyncio
import re
from datetime import UTC
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

from aiohttp import ClientError, ClientSession, ClientTimeout
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

FEED = "https://data.gdeltproject.org/gdeltv3/gal/feed.rss"
CREDIT = "https://www.gdeltproject.org/"
MODEL = "openrouter://nvidia/nemotron-3.5-super-vl:free"
ROUTE = "world-brief-gdelt"
MAX_BYTES = 4 * 1024 * 1024
WINDOW = 30 * 60
# English-language publications with international coverage. Match domain boundaries.
DOMAINS = frozenset(
    [
        "reuters.com",
        "apnews.com",
        "afp.com",
        "bbc.com",
        "bbc.co.uk",
        "dw.com",
        "france24.com",
        "euronews.com",
        "aljazeera.com",
        "theguardian.com",
        "independent.co.uk",
        "ft.com",
        "politico.eu",
        "politico.com",
        "cnn.com",
        "cbsnews.com",
        "abcnews.go.com",
        "nbcnews.com",
        "npr.org",
        "nytimes.com",
        "washingtonpost.com",
        "bloomberg.com",
        "cbc.ca",
        "ctvnews.ca",
        "globalnews.ca",
        "abc.net.au",
        "sbs.com.au",
        "rnz.co.nz",
        "scmp.com",
        "channelnewsasia.com",
        "straitstimes.com",
        "nhk.or.jp",
        "japantimes.co.jp",
        "nikkei.com",
        "thehindu.com",
        "indianexpress.com",
        "hindustantimes.com",
        "dawn.com",
        "arabnews.com",
        "thenationalnews.com",
        "timesofisrael.com",
        "jpost.com",
        "al-monitor.com",
        "aa.com.tr",
        "africanews.com",
        "dailynewsegypt.com",
        "news24.com",
        "allafrica.com",
        "premiumtimesng.com",
        "nation.africa",
        "en.mercopress.com",
        "kyivindependent.com",
        "ukrinform.net",
        "themoscowtimes.com",
        "un.org",
    ]
)
TOPIC = re.compile(
    r"\b(war|ceasefire|invasion|treaty|summit|diploma\w+|peace|talks|veto|tariffs?|"
    r"sanctions?|parliament|elections?|ballot|military|defen[cs]e|missiles?|nuclear|"
    r"drones?|airstrikes?|blockade|hostages?|protests?|refugees?|humanitarian|"
    r"coup|troops?|border|embassy|navy|nato|united nations|white house|"
    r"president|minister|government|ukraine|russia|iran|gaza|israel|taiwan|china|"
    r"earthquake|tsunami|typhoon|hurricane)\b",
    re.IGNORECASE,
)
NOISE = re.compile(
    r"\b(soccer|football|cricket|nba|nfl|horoscope|celebrity|opinion|quiz|betting)\b",
    re.IGNORECASE,
)


class RateLimited(Exception):
    """OpenRouter rejected the request before model execution."""


def parse(raw, now):
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversized GDELT feed")
    root = ElementTree.fromstring(raw, forbid_dtd=True)
    rows = []
    for item in root.findall("channel/item")[:16000]:
        title = " ".join((item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        if not (
            20 <= len(title) <= 220 and title.isprintable() and TOPIC.search(title)
        ):
            continue
        if NOISE.search(title) or re.search(r"https?://|[<>]", title, re.IGNORECASE):
            continue
        try:
            dt = parsedate_to_datetime(item.findtext("pubDate") or "")
            if not dt.tzinfo or not now - WINDOW < dt.timestamp() <= now:
                continue
            url = urlsplit(link)
            if (
                url.scheme != "https"
                or url.username is not None
                or url.port not in (443, None)
                or len(link) > 1024
                or not link.isprintable()
                or re.search(r'[\s\\<>"]', link)
            ):
                continue
            host = url.hostname or ""
            publisher = next(
                (
                    domain
                    for domain in DOMAINS
                    if host == domain or host.endswith("." + domain)
                ),
                None,
            )
            if not publisher:
                continue
        except (ValueError, TypeError, OverflowError, OSError):
            continue
        rows.append(
            {
                "publisher": publisher,
                "title": title,
                "url": link,
                "observed_at": dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
    return select(rows)


def select(rows):
    result, seen, links, counts = [], set(), set(), {}
    for row in sorted(rows, key=lambda r: r["observed_at"], reverse=True):
        key = re.sub(r"\W+", "", row["title"].casefold())
        host = row["publisher"]
        if key in seen or row["url"] in links or counts.get(host, 0) >= 2:
            continue
        seen.add(key)
        links.add(row["url"])
        counts[host] = counts.get(host, 0) + 1
        result.append(dict(row, id=f"s{len(result) + 1}"))
        if len(result) >= 12:
            break
    return result


async def collect(now):
    try:
        async with (
            ClientSession(
                timeout=ClientTimeout(total=8),
                auto_decompress=False,
                headers={
                    "Accept-Encoding": "identity",
                    "User-Agent": "Clear402-World-Brief/1",
                },
            ) as client,
            client.get(FEED, allow_redirects=False) as response,
        ):
            if (
                response.status != 200
                or response.headers.get("Content-Encoding", "identity") != "identity"
            ):
                return []
            raw = bytearray()
            async for chunk in response.content.iter_chunked(32768):
                if len(raw) + len(chunk) > MAX_BYTES:
                    return []
                raw.extend(chunk)
        return await asyncio.to_thread(parse, bytes(raw), now)
    except (
        ValueError,
        ClientError,
        TimeoutError,
        ParseError,
        DefusedXmlException,
        LookupError,
    ):
        return []
