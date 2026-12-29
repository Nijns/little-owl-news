import feedparser
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

TIMEZONE = ZoneInfo("Europe/Amsterdam")

MAX_ENTRIES_PER_FEED = 30

FEED_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 5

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
    "Tagesschau Ausland": "https://www.tagesschau.de/ausland/index~rss2.xml",
    "The Guardian World": "https://www.theguardian.com/world/rss",
}


# --------------------------------------------------
# READ RSS FEED WITH RETRIES
# --------------------------------------------------


def read_feed(source, url):

    for attempt in range(1, FEED_ATTEMPTS + 1):

        try:
            feed = feedparser.parse(url)

            if getattr(feed, "status", 200) >= 400:
                raise ValueError(
                    f"HTTP error {feed.status}"
                )

            if feed.bozo and not feed.entries:
                raise ValueError("Feed could not be parsed.")

            return feed

        except Exception as error:

            print(
                f"Attempt {attempt}/{FEED_ATTEMPTS} "
                f"failed for {source}: {error}"
            )

            if attempt < FEED_ATTEMPTS:
                print(f"Retrying in {RETRY_DELAY_SECONDS} seconds...")
                time.sleep(RETRY_DELAY_SECONDS)

    raise RuntimeError(
        f"Could not read feed from {source} after "
        f"{FEED_ATTEMPTS} attempts."
    )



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

    window_start = now - timedelta(hours=12)

    articles = []

    successful_feeds = 0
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

        feed = read_feed(source, url)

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


    print("\n" + "=" * 60)

    print("COLLECTION SUMMARY")
    print("=" * 60)

    print(f"Successful feeds: {successful_feeds}")
    print(f"Articles collected: {len(articles)}")
    print(f"Excluded (outside 12 hours): {excluded_old}")
    print(f"Excluded (no publication date): {excluded_undated}")

    if successful_feeds != len(FEEDS):
        print("\nNot all news feeds were read successfully.")
        print("Existing articles.json has been left unchanged.")
        raise RuntimeError("News collection incomplete.")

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