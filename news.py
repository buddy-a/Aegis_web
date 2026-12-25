"""Public RSS headlines. No API keys. Feeds are read-only and fetched only when an analyst or admin syncs."""
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx
from defusedxml import ElementTree as SafeET

# Public feeds. If one moves, edit the URL here. A failing feed does not stop the others.
NEWS_FEEDS: dict[str, str] = {
    "CISA advisories": "https://www.cisa.gov/cybersecurity-advisories/all.xml",
    "BBC Technology": "https://feeds.bbci.co.uk/news/technology/rss.xml",
    "Krebs on Security": "https://krebsonsecurity.com/feed/",
}
MAX_ITEMS_PER_FEED = 50
_TAGS = re.compile(r"<[^>]+>")


class NewsFeedError(Exception):
    pass


def _parse_date(text: str | None) -> datetime:
    if text:
        try:
            parsed = parsedate_to_datetime(text)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            pass
    return datetime.now(timezone.utc)


def parse_rss(xml_text: str, source: str) -> list[dict]:
    """Read RSS 2.0 items. Items without a title or link are skipped. HTML is stripped from summaries."""
    root = SafeET.fromstring(xml_text)
    items: list[dict] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not title or not link.startswith(("http://", "https://")):
            continue
        summary = _TAGS.sub("", item.findtext("description") or "").strip()
        items.append({
            "source": source[:120],
            "title": title[:300],
            "link": link[:500],
            "summary": summary[:500],
            "published_at": _parse_date(item.findtext("pubDate")),
        })
        if len(items) >= MAX_ITEMS_PER_FEED:
            break
    return items


def fetch_feed(url: str) -> str:
    try:
        res = httpx.get(url, timeout=10, follow_redirects=True,
                        headers={"User-Agent": "AegisNewsReader/1.5"})
        res.raise_for_status()
    except httpx.HTTPError as exc:
        raise NewsFeedError(f"could not reach {url}") from exc
    return res.text
