import json
from pathlib import Path

NEWS_INPUT_FILE = Path("editorial_assessment.json")
DISCOVERY_INPUT_FILE = Path("discovery_assessment.json")
OUTPUT_FILE = Path("gazette_selection.json")

MIN_SOURCES = 3
FALLBACK_MIN_SOURCES = 2


def distinct_sources(story):
    """Count publishers with substantive event or reaction coverage."""

    eligible_roles = {
        "EVENT_REPORT",
        "AFTERMATH",
        "REACTION"
    }

    sources = set()

    # Count eligible articles in the central story.
    for article in story.get("articles", []):
        if article.get("editorial_role") not in eligible_roles:
            continue

        source = article.get("source", "").strip()
        if source:
            sources.add(source)

    # Count eligible articles in related developments.
    for development in story.get("related_developments", []):
        for article in development.get("other_articles", []):
            if article.get("editorial_role") not in eligible_roles:
                continue

            source = article.get("source", "").strip()
            if source:
                sources.add(source)

    return sorted(sources)


def build_candidates(data, require_multiple_sources=False, minimum_sources=MIN_SOURCES):
    stories = {
        story["story_id"]: story
        for story in data.get("original_stories", [])
    }

    assessments = {
        item["story_id"]: item
        for item in data.get("assessments", [])
    }

    candidates = []

    for story_id, story in stories.items():
        assessment = assessments.get(story_id, {})

        if assessment.get("decision") != "CONSIDER":
            continue

        if require_multiple_sources:
            sources = distinct_sources(story)
        else:
            sources = sorted({
                article["source"].strip()
                for article in story.get("articles", [])
                if article.get("source")
            })

        if require_multiple_sources and len(sources) < minimum_sources:
            continue

        candidates.append({
            "story_id": story_id,
            "source_count": len(sources),
            "sources": sources,
            "significance": assessment.get("significance", ""),
            "context": assessment.get("context", ""),
            "human_relevance": assessment.get("human_relevance", ""),
            "interest": assessment.get("interest", ""),
            "communication": assessment.get("communication", ""),
            "reason": assessment.get("reason", ""),
            "suggested_angle": assessment.get("suggested_angle", ""),
            "articles": story.get("articles", [])
        })

    return candidates


def main():
    with NEWS_INPUT_FILE.open(encoding="utf-8") as f:
        news_data = json.load(f)

    with DISCOVERY_INPUT_FILE.open(encoding="utf-8") as f:
        discovery_data = json.load(f)

    major_candidates = build_candidates(
        news_data,
        require_multiple_sources=True,
        minimum_sources=MIN_SOURCES
    )

    major_news_fallback_used = False

    if not major_candidates:
        major_candidates = build_candidates(
            news_data,
            require_multiple_sources=True,
            minimum_sources=FALLBACK_MIN_SOURCES
        )
        major_news_fallback_used = bool(major_candidates)

    discovery_candidates = build_candidates(
        discovery_data,
        require_multiple_sources=False
    )

    selection = {
        "selection_rules": {
            "minimum_publishers_for_major_news": MIN_SOURCES,
            "fallback_minimum_publishers_for_major_news": FALLBACK_MIN_SOURCES,
            "major_news_fallback_used": major_news_fallback_used,
            "minimum_publishers_for_discovery": 1,
            "uncertain_stories_allowed_for_major_news": True
        },
        "major_news_candidates": major_candidates,
        "discovery_news_candidates": discovery_candidates,
        "selected": {
            "sentence_1": None,
            "sentence_2": None
        },
        "notes": [
            "Candidate lists are not final selections.",
            "Publisher count measures coverage breadth, not independent verification.",
            "Culture & Discovery candidates are assessed separately from general news.",
            "Culture & Discovery does not require multiple publishers.",
            "Final selection should avoid using the same story twice."
        ]
    }

    OUTPUT_FILE.write_text(
        json.dumps(selection, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("LITTLE OWL — GAZETTE CANDIDATES")
    print("=" * 55)

    print("\nSENTENCE 1 — MAJOR NEWS")
    print("-" * 55)

    for candidate in major_candidates:
        print(
            f"{candidate['story_id']} | "
            f"{candidate['source_count']} publishers"
        )

    print("\nSENTENCE 2 — CULTURE & DISCOVERY")
    print("-" * 55)

    for candidate in discovery_candidates:
        print(
            f"{candidate['story_id']} | "
            f"{candidate['source_count']} publishers"
        )

    print("\nSaved to", OUTPUT_FILE)


if __name__ == "__main__":
    main()