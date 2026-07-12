import feedparser
import requests
import trafilatura

from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 "
        "(Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) "
        "Chrome/137.0 Safari/537.36 "
        "Atlas Intelligence Engine/1.0"
    )
}


REQUEST_TIMEOUT = 15


def fetch_rss_feed(
    feed_url: str
):

    feed = feedparser.parse(
        feed_url
    )

    articles = []

    session = requests.Session()

    session.headers.update(
        HEADERS
    )

    for entry in feed.entries:

        url = entry.get(
            "link",
            ""
        )

        title = entry.get(
            "title",
            ""
        ).strip()

        text = ""

        try:

            response = session.get(
                url,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True
            )

            response.raise_for_status()

            extracted = trafilatura.extract(

                response.text,

                include_comments=False,

                include_tables=False,

                include_links=False,

                favor_precision=True

            )

            if extracted:

                text = extracted.strip()

            else:

                raw_summary = entry.get(
                    "summary",
                    ""
                )

                text = BeautifulSoup(
                    raw_summary,
                    "html.parser"
                ).get_text(
                    separator=" ",
                    strip=True
                )

        except Exception:

            raw_summary = entry.get(
                "summary",
                ""
            )

            text = BeautifulSoup(
                raw_summary,
                "html.parser"
            ).get_text(
                separator=" ",
                strip=True
            )

        if not title:
            continue

        if not text:
            continue

        if len(text) < 150:
            continue

        articles.append(
            {
                "title": title,
                "content": text,
                "url": url
            }
        )

    session.close()

    return articles