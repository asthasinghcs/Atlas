from datetime import datetime, timezone
from urllib.parse import urlsplit

import feedparser
import requests
from bs4 import BeautifulSoup

from schemas.document import DocumentCreate

REQUEST_TIMEOUT = (5, 15)
MAX_FEED_BYTES = 2_000_000
MAX_FEED_ENTRIES = 100


def fetch_rss_feed(source: dict) -> list[DocumentCreate]:
    """Read a configured feed. Entry links are retained for provenance."""
    feed_url = source["rss"]
    if urlsplit(feed_url).scheme != "https":
        raise ValueError("Configured feed URL must use HTTPS")

    with requests.get(
        feed_url,
        headers={"User-Agent": "Atlas/1.0 (RSS reader)"},
        timeout=REQUEST_TIMEOUT,
        allow_redirects=False,
        stream=True,
    ) as response:
        if response.status_code != 200:
            raise requests.HTTPError(f"Feed returned HTTP {response.status_code}")
        body = bytearray()
        for chunk in response.iter_content(32_768):
            body.extend(chunk)
            if len(body) > MAX_FEED_BYTES:
                raise ValueError("Feed exceeds the configured size limit")

    feed = feedparser.parse(bytes(body))
    if not feed.entries and feed.bozo:
        raise ValueError("Unable to parse feed")

    articles = []
    for entry in feed.entries[:MAX_FEED_ENTRIES]:
        url = entry.get("link")
        if not url:
            continue
        fragments = entry.get("content", [])
        html = fragments[0].get("value", "") if fragments else entry.get("summary", "")
        content = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
        published = entry.get("published_parsed") or entry.get("updated_parsed")
        try:
            article = DocumentCreate(
                title=entry.get("title", ""),
                content=content[:100_000],
                source=source["name"],
                source_type=source["category"],
                url=url,
                published_at=datetime(*published[:6], tzinfo=timezone.utc) if published else None,
            )
        except ValueError:
            continue
        articles.append(article)
    return articles
