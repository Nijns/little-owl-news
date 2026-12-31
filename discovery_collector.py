
import json
import re
import html
from datetime import datetime, timedelta
from pathlib import Path

import news_collector as nc


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

OUTPUT_FILE = Path("discovery_articles.json")
WINDOW_HOURS = 24

FEED_WINDOW_HOURS = {
    "BBC Science & Environment": 12,
}


# --------------------------------------------------
# CULTURE & DISCOVERY SOURCES
# --------------------------------------------------

FEEDS = {
    "ScienceDaily":
        "https://www.sciencedaily.com/rss/top/science.xml",

    "BBC Science & Environment":
        "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml",

    "Euronews Culture":
        "https://www.euronews.com/rss?level=vertical&name=culture",
}


# --------------------------------------------------
# CLEAN HTML FROM DESCRIPTIONS
# --------------------------------------------------

def clean_description(text):

    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# --------------------------------------------------
# COLLECT CULTURE & DISCOVERY ARTICLES
# --------------------------------------------------

def collect_discovery_articles():

    now = datetime.now(nc.TIMEZONE)

    articles = []
    successful_feeds = 0
    excluded_old = 0
    excluded_undated = 0
    duplicates = 0

    print("\nLITTLE OWL — CULTURE & DISCOVERY")
    print("=" * 60)
    print("Default edition window: 24 hours")
    print(f"To:             {now:%Y-%m-%d %H:%M}")
    print("=" * 60)

    for source, url in FEEDS.items():

        feed_window_hours = FEED_WINDOW_HOURS.get(
            source,
            WINDOW_HOURS
        )

        window_start = now - timedelta(hours=feed_window_hours)

        print(f"\nReading {source}...")
        print(f"Collection window: {feed_window_hours} hours")

        feed = nc.read_feed(source, url)
        successful_feeds += 1

        feed_count = 0
        seen_titles = set()

        for article in feed.entries[:nc.MAX_ENTRIES_PER_FEED]:

            publication_date = nc.get_publication_date(article)

            if publication_date is None:
                excluded_undated += 1
                continue

            local_date = publication_date.astimezone(nc.TIMEZONE)

            if not (window_start <= local_date <= now):
                excluded_old += 1
                continue

            title = article.get("title", "Untitled").strip()
            key = title.casefold()

            if key in seen_titles:
                duplicates += 1
                continue

            seen_titles.add(key)

            description = (
                article.get("summary")
                or article.get("description")
                or ""
            )

            item = {
                "source": source,
                "title": title,
                "link": article.get("link", ""),
                "published": publication_date.isoformat(),
                "description": clean_description(description),
            }

            articles.append(item)
            feed_count += 1

        print(f"Collected {feed_count} recent articles.")

    print("\n" + "=" * 60)
    print("COLLECTION SUMMARY")
    print("=" * 60)
    print(f"Successful feeds: {successful_feeds}")
    print(f"Articles collected: {len(articles)}")
    print(f"Duplicate headlines excluded: {duplicates}")
    print(f"Outside feed window: {excluded_old}")
    print(f"Without publication date: {excluded_undated}")

    if successful_feeds != len(FEEDS):
        raise RuntimeError("Discovery collection incomplete.")

    if not articles:
        raise RuntimeError("Discovery collection produced no articles.")

    temporary_file = OUTPUT_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(articles, file, indent=2, ensure_ascii=False)

    temporary_file.replace(OUTPUT_FILE)

    print(f"\nSaved {len(articles)} articles to {OUTPUT_FILE}")


if __name__ == "__main__":
    collect_discovery_articles()

