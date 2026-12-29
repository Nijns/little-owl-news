import os
import json
from pathlib import Path
from api_helpers import call_api_with_retries

API_KEY = os.getenv("DEEPSEEK_API_KEY")
API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"

INPUT_FILE = Path("gazette_selection.json")
OUTPUT_FILE = Path("gazette_ranking.json")


SYSTEM_PROMPT = """
You are the final editorial editor of Little Owl,
a carefully curated daily international news publication.

Your task is to rank candidate stories for two short
daily news sentences.

Use ONLY the information supplied in the input.
Do not search the internet or use outside knowledge.
Do not invent facts.

EDITORIAL PRIORITIES:

1. SIGNIFICANCE
Prefer stories representing meaningful developments
rather than isolated incidents.

2. HUMAN RELEVANCE
Prefer stories that help readers understand consequences
for people, societies, countries, cultures or the environment.

3. CONTEXT
Prefer stories whose supplied information explains
what happened and why it matters.

4. INTEREST
Prefer stories that are unusual, meaningful,
surprising or thought-provoking.

5. COMMUNICATION
Prefer stories whose meaning can be communicated
clearly in one very short sentence.

Do not confuse drama, tragedy or the number of articles
with editorial importance.

Publisher count is an eligibility threshold, not a ranking score.

Do not invent context to make a story seem more important.

SENTENCE 1 — MAJOR NEWS:

Rank the strongest major news candidates.
Choose the story with the greatest significance
and human relevance, provided there is enough context
to communicate its meaning.

SENTENCE 2 — CULTURE & DISCOVERY:

Rank stories offering meaningful cultural, historical,
scientific, archaeological, environmental or human interest.

Look for distinctive discoveries, cultural achievements,
heritage, traditions, language, art and meaningful
developments in human or natural history.

A story does not need to be explicitly hopeful or positive.
Do not favour a story merely because it sounds cheerful.

SEPARATION:

The same story must not be selected for both sentences.

OUTPUT:

Return valid JSON only, using this structure:

{
  "major_news_ranking": [
    {
      "story_id": "STORY_001",
      "rank": 1,
      "reason": "Brief explanation"
    }
  ],
  "discovery_news_ranking": [
    {
      "story_id": "DISC_001",
      "rank": 1,
      "reason": "Brief explanation"
    }
  ],
  "selected": {
    "sentence_1": "STORY_001",
    "sentence_2": "DISC_001"
  },
  "editorial_note": "Brief explanation of the overall choice"
}

Rank every supplied candidate exactly once in its
respective category.

Use only the exact story IDs supplied.

If no suitable candidate exists for a category,
return an empty ranking and null selection.

Do not write the final news sentences.
"""


def compact_candidates(candidates):
    """Exclude full article records to reduce ranking tokens."""

    fields = [
        "story_id",
        "source_count",
        "sources",
        "significance",
        "context",
        "human_relevance",
        "interest",
        "communication",
        "reason",
        "suggested_angle"
    ]

    return [
        {
            field: candidate.get(field, "")
            for field in fields
        }
        for candidate in candidates
    ]


def main():
    if not API_KEY:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    with INPUT_FILE.open(encoding="utf-8") as file:
        data = json.load(file)

    major = data.get("major_news_candidates", [])
    discovery = data.get("discovery_news_candidates", [])

    if not major and not discovery:
        raise RuntimeError("No candidates available to rank.")

    candidates = {
        "major_news_candidates": compact_candidates(major),
        "discovery_news_candidates": compact_candidates(discovery)
    }

    user_prompt = (
        "Rank the following Little Owl candidates:\n\n"
        + json.dumps(candidates, ensure_ascii=False, indent=2)
    )

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {"type": "json_object"},
        "stream": False
    }

    print("\nLITTLE OWL — EDITORIAL RANKING")
    print("=" * 55)
    print("Major candidates:", len(major))
    print("Culture & Discovery candidates:", len(discovery))
    print("\nAsking DeepSeek to compare the candidates...")

    response = call_api_with_retries(
        API_URL,
        payload,
        {
            "Authorization": "Bearer " + API_KEY,
            "Content-Type": "application/json"
        }
    )

    result = response.json()
    ranking = json.loads(
        result["choices"][0]["message"]["content"]
    )

    # Check that every candidate appears exactly once.
    for key, expected in [
        ("major_news_ranking", major),
        ("discovery_news_ranking", discovery)
    ]:
        expected_ids = {item["story_id"] for item in expected}
        returned_ids = [
            item.get("story_id") for item in ranking.get(key, [])
        ]

        if (
            len(returned_ids) != len(expected_ids)
            or set(returned_ids) != expected_ids
        ):
            raise RuntimeError(
                f"Invalid ranking in {key}. "
                "Expected every candidate exactly once."
            )

    # Check that selections belong to the correct category.
    selected = ranking.get("selected", {})

    major_ids = {item["story_id"] for item in major}
    discovery_ids = {item["story_id"] for item in discovery}

    sentence_1 = selected.get("sentence_1")
    sentence_2 = selected.get("sentence_2")

    if sentence_1 is not None and sentence_1 not in major_ids:
        raise RuntimeError("Sentence 1 selection is not a major candidate.")

    if sentence_2 is not None and sentence_2 not in discovery_ids:
        raise RuntimeError(
            "Sentence 2 selection is not a Culture & Discovery candidate."
        )

    if sentence_1 is not None and sentence_1 == sentence_2:
        raise RuntimeError("The same story was selected twice.")

    output = {
        "model": MODEL,
        "input_file": str(INPUT_FILE),
        "candidate_counts": {
            "major_news": len(major),
            "culture_discovery": len(discovery)
        },
        "ranking": ranking,
        "usage": result.get("usage", {})
    }

    OUTPUT_FILE.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nMAJOR NEWS RANKING")
    print("-" * 55)

    for item in ranking["major_news_ranking"]:
        print(item["rank"], item["story_id"], "—", item["reason"])

    print("\nCULTURE & DISCOVERY RANKING")
    print("-" * 55)

    for item in ranking["discovery_news_ranking"]:
        print(item["rank"], item["story_id"], "—", item["reason"])

    print("\nSELECTED STORIES")
    print("-" * 55)
    print("Sentence 1:", sentence_1)
    print("Sentence 2:", sentence_2)
    print("\nToken usage:", result.get("usage", {}))
    print("\nSaved to", OUTPUT_FILE)


if __name__ == "__main__":
    main()