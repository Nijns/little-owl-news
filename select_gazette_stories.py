
import json
from pathlib import Path

INPUT_FILE = Path("editorial_assessment.json")
OUTPUT_FILE = Path("gazette_selection.json")

MIN_SOURCES = 3

# Emotional categories suitable for the second sentence.
HOPEFUL_CATEGORIES = {
    "HOPEFUL_POSITIVE",
    "CULTURALLY_MEANINGFUL"
}


def distinct_sources(story):
    """Count publishers, not individual articles."""
    return sorted({
        article["source"].strip()
        for article in story.get("articles", [])
        if article.get("source")
    })


def assessment_for(story_id, assessments):
    return assessments.get(story_id, {})


def main():
    with INPUT_FILE.open(encoding="utf-8") as f:
        data = json.load(f)

    stories = {
        story["story_id"]: story
        for story in data["original_stories"]
    }

    assessments = {
        item["story_id"]: item
        for item in data["assessments"]
    }

    candidates = []

    for story_id, story in stories.items():
        assessment = assessment_for(story_id, assessments)

        if assessment.get("decision") != "CONSIDER":
            continue

        sources = distinct_sources(story)

        candidates.append({
            "story_id": story_id,
            "source_count": len(sources),
            "sources": sources,
            "emotional_character": assessment.get(
                "emotional_character"
            ),
            "significance": assessment.get("significance", ""),
            "context": assessment.get("context", ""),
            "human_relevance": assessment.get("human_relevance", ""),
            "interest": assessment.get("interest", ""),
            "reason": assessment.get("reason", ""),
            "suggested_angle": assessment.get("suggested_angle", ""),
            "articles": story.get("articles", [])
        })

    # Sentence 1: major development, at least 3 publishers.
    major_candidates = [
        candidate
        for candidate in candidates
        if candidate["source_count"] >= MIN_SOURCES
    ]

    # Sentence 2: hopeful or culturally meaningful.
    hopeful_candidates = [
        candidate
        for candidate in candidates
        if candidate["emotional_character"] in HOPEFUL_CATEGORIES
    ]

    # Keep candidate lists visible for human editorial review.
    selection = {
        "selection_rules": {
            "minimum_publishers_for_major_news": MIN_SOURCES,
            "hopeful_categories": sorted(HOPEFUL_CATEGORIES),
            "uncertain_stories_allowed_for_major_news": True
        },
        "major_news_candidates": major_candidates,
        "hopeful_news_candidates": hopeful_candidates,
        "selected": {
            "sentence_1": None,
            "sentence_2": None
        },
        "notes": [
            "Candidate lists are not final selections.",
            "Publisher count measures coverage breadth, not independent verification.",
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
            f"{candidate['source_count']} publishers | "
            f"{candidate['emotional_character']}"
        )

    print("\nSENTENCE 2 — HOPEFUL / CULTURAL")
    print("-" * 55)

    for candidate in hopeful_candidates:
        print(
            f"{candidate['story_id']} | "
            f"{candidate['source_count']} publishers | "
            f"{candidate['emotional_character']}"
        )

    print("\nSaved to", OUTPUT_FILE)


if __name__ == "__main__":
    main()

