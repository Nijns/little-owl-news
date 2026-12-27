import feedparser
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

TIMEZONE = ZoneInfo("Europe/Amsterdam")

MAX_ENTRIES_PER_FEED = 30

OUTPUT_FILE = Path("articles.json")


# --------------------------------------------------
# NEWS SOURCES
# --------------------------------------------------

FEEDS = {
    # Main sources
    "NPR News": "https://feeds.npr.org/1004/rss.xml",
    "France 24": "https://www.france24.com/en/rss",

    # Additional international coverage
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Deutsche Welle": "https://rss.dw.com/rdf/rss-en-world",
    "The Guardian World": "https://www.theguardian.com/world/rss",
}


# --------------------------------------------------
# PUBLICATION DATE
# --------------------------------------------------

def get_publication_date(article):

    published = (
        article.get("published_parsed")
        or article.get("updated_parsed")
    )

    if not published:
        return None

    date_utc = datetime(
        *published[:6],
        tzinfo=timezone.utc
    )

    return date_utc


# --------------------------------------------------
# COLLECT NEWS
# --------------------------------------------------

def collect_headlines():

    now = datetime.now(TIMEZONE)

    window_start = now - timedelta(hours=24)

    articles = []

    successful_feeds = 0
    failed_feeds = 0
    excluded_old = 0
    excluded_undated = 0

    print("\nLITTLE OWL — INTERNATIONAL NEWS")
    print("=" * 60)

    print("Edition window:")
    print(window_start.strftime("%Y-%m-%d %H:%M %Z"))
    print("to")
    print(now.strftime("%Y-%m-%d %H:%M %Z"))

    print("=" * 60)

    for source, url in FEEDS.items():

        print(f"\nReading {source}...")

        try:

            feed = feedparser.parse(url)

            if feed.bozo and not feed.entries:
                print("Could not read this feed.")
                failed_feeds += 1
                continue

            successful_feeds += 1

            feed_count = 0

            for article in feed.entries[:MAX_ENTRIES_PER_FEED]:

                publication_date = get_publication_date(article)

                if publication_date is None:
                    excluded_undated += 1
                    continue

                local_date = publication_date.astimezone(TIMEZONE)

                if not (window_start <= local_date <= now):
                    excluded_old += 1
                    continue

                item = {
                    "source": source,
                    "title": article.get("title", "Untitled"),
                    "link": article.get("link", ""),
                    "published": publication_date.isoformat(),
                    "description": article.get("summary", ""),
                }

                articles.append(item)
                feed_count += 1

            print(f"Collected {feed_count} recent articles.")

        except Exception as error:

            print("Error:", error)
            failed_feeds += 1

    print("\n" + "=" * 60)

    print("COLLECTION SUMMARY")
    print("=" * 60)

    print(f"Successful feeds: {successful_feeds}")
    print(f"Failed feeds: {failed_feeds}")
    print(f"Articles collected: {len(articles)}")
    print(f"Excluded (outside 24 hours): {excluded_old}")
    print(f"Excluded (no publication date): {excluded_undated}")

    # Never replace the previous collection with an empty file.
    if not articles:
        print("\nNo articles collected.")
        print("Existing articles.json has been left unchanged.")
        raise RuntimeError("News collection produced no articles.")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(articles, file, indent=2, ensure_ascii=False)

    print(f"\nSaved {len(articles)} articles to {OUTPUT_FILE}")


if __name__ == "__main__":
    collect_headlines()