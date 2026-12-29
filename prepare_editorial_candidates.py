
import json
import re
from datetime import datetime
from html.parser import HTMLParser


PRIMARY_SOURCES = [
    "NPR",
    "France 24"
]

SUPPLEMENTARY_SOURCES = [
    "Al Jazeera",
    "Deutsche Welle"
]


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def clean_description(text):
    parser = TextExtractor()
    parser.feed(text or "")
    text = parser.get_text()
    return re.sub(r"\s+", " ", text).strip()


def get_source_category(source):
    source_lower = source.strip().lower()

    primary_aliases = [
        "npr",
        "npr news",
        "france 24"
    ]

    supplementary_aliases = [
        "al jazeera",
        "al jazeera english",
        "deutsche welle"
    ]

    if source_lower in primary_aliases:
        return "PRIMARY"

    if source_lower in supplementary_aliases:
        return "SUPPLEMENTARY"

    return "OTHER"


def load_articles():
    with open("articles.json", "r", encoding="utf-8") as file:
        raw_articles = json.load(file)

    articles = {}

    for number, article in enumerate(raw_articles, start=1):
        articles[number] = {
            "id": number,
            "source": article.get("source", ""),
            "source_category": get_source_category(
                article.get("source", "")
            ),
            "title": article.get("title", ""),
            "link": article.get("link", ""),
            "published": article.get("published", ""),
            "description": clean_description(
                article.get("description", "")
            )
        }

    return articles


def build_stories(articles, classification):
    stories = []
    assigned_ids = set()

    same_event_groups = classification.get(
        "same_event_groups", []
    )

    article_roles = {
        item["article_id"]: item
        for item in classification.get("article_roles", [])
    }

    related_pairs = classification.get("related_pairs", [])

    # First, assemble confirmed same-event groups.

    for group in same_event_groups:
        article_ids = group.get("article_ids", [])

        story_articles = []

        for article_id in article_ids:
            if article_id not in articles:
                continue

            article = articles[article_id].copy()

            role = article_roles.get(article_id, {})
            article["editorial_role"] = role.get("role", "UNCLEAR")
            article["role_reason"] = role.get("reason", "")

            story_articles.append(article)
            assigned_ids.add(article_id)

        if not story_articles:
            continue

        stories.append({
            "group_type": "SAME_EVENT",
            "event": group.get("event", ""),
            "grouping_confidence": group.get("confidence", ""),
            "grouping_reason": group.get("reason", ""),
            "articles": story_articles
        })

    # Next, keep every remaining article as its own story.
    # Related articles are deliberately NOT merged.

    for article_id, original_article in articles.items():
        if article_id in assigned_ids:
            continue

        article = original_article.copy()

        role = article_roles.get(article_id, {})
        article["editorial_role"] = role.get("role", "UNCLEAR")
        article["role_reason"] = role.get("reason", "")

        stories.append({
            "group_type": "SINGLE_ARTICLE",
            "event": article.get("title", ""),
            "grouping_confidence": "",
            "grouping_reason": "No same-event group was assigned.",
            "articles": [article]
        })

    # Add source profiles and related-development information.

    for number, story in enumerate(stories, start=1):
        story["story_id"] = f"STORY_{number:03d}"

        sources = sorted(set(
            article["source"] for article in story["articles"]
        ))

        story["source_profile"] = {
            "primary": [
                s for s in sources
                if get_source_category(s) == "PRIMARY"
            ],
            "supplementary": [
                s for s in sources
                if get_source_category(s) == "SUPPLEMENTARY"
            ],
            "other": [
                s for s in sources
                if get_source_category(s) == "OTHER"
            ]
        }

        story_article_ids = {
            article["id"] for article in story["articles"]
        }

        story["related_developments"] = []

        for pair in related_pairs:
            pair_ids = set(pair.get("article_ids", []))

            if not story_article_ids.intersection(pair_ids):
                continue

            other_ids = pair_ids - story_article_ids

            other_articles = []

            for other_id in other_ids:
                if other_id not in articles:
                    continue

                other_article = articles[other_id]
                role = article_roles.get(other_id, {})

                other_articles.append({
                    "id": other_article["id"],
                    "source": other_article["source"],
                    "title": other_article["title"],
                    "description": other_article.get("description", ""),
                    "editorial_role": role.get("role", "UNCLEAR"),
                    "role_reason": role.get("reason", "")
                })

            story["related_developments"].append({
                "relationship": pair.get("relationship", ""),
                "reason": pair.get("reason", ""),
                "other_articles": other_articles
            })

    return stories


def main():
    with open("ai_story_groups.json", "r", encoding="utf-8") as file:
        grouping_data = json.load(file)

    articles = load_articles()
    classification = grouping_data.get("classification", {})

    stories = build_stories(articles, classification)

    output = {
        "created": datetime.now().isoformat(),
        "article_count": len(articles),
        "story_count": len(stories),
        "source_preferences": {
            "primary": PRIMARY_SOURCES,
            "supplementary": SUPPLEMENTARY_SOURCES
        },
        "stories": stories
    }

    with open(
        "editorial_candidates.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    print("\nLITTLE OWL — EDITORIAL CANDIDATES")
    print("=" * 60)
    print("Articles:", len(articles))
    print("Distinct stories:", len(stories))

    same_event = sum(
        1 for story in stories
        if story["group_type"] == "SAME_EVENT"
    )

    single_articles = sum(
        1 for story in stories
        if story["group_type"] == "SINGLE_ARTICLE"
    )

    print("Same-event groups:", same_event)
    print("Individual stories:", single_articles)

    print("\nSaved to editorial_candidates.json")


if __name__ == "__main__":
    main()
