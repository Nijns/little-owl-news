
import os
import json
import requests
from pathlib import Path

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

SENTENCE 2 — HOPEFUL / CULTURAL NEWS:

Rank hopeful and culturally meaningful candidates.
Prefer stories with genuine human, cultural or social value.

Do not force a hopeful interpretation.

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
  "hopeful_news_ranking": [
    {
      "story_id": "STORY_002",
      "rank": 1,
      "reason": "Brief explanation"
    }
  ],
  "selected": {
    "sentence_1": "STORY_001",
    "sentence_2": "STORY_002"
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


def main():
    if not API_KEY:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    with INPUT_FILE.open(encoding="utf-8") as file:
        data = json.load(file)

    major = data.get("major_news_candidates", [])
    hopeful = data.get("hopeful_news_candidates", [])

    if not major and not hopeful:
        raise RuntimeError("No candidates available to rank.")

    candidates = {
        "major_news_candidates": major,
        "hopeful_news_candidates": hopeful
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
    print("Hopeful/cultural candidates:", len(hopeful))
    print("\nAsking DeepSeek to compare the candidates...")

    response = requests.post(
        API_URL,
        headers={
            "Authorization": "Bearer " + API_KEY,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=120
    )

    response.raise_for_status()

    result = response.json()
    ranking = json.loads(
        result["choices"][0]["message"]["content"]
    )

    # Check that every candidate appears exactly once.
    for key, expected in [
        ("major_news_ranking", major),
        ("hopeful_news_ranking", hopeful)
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

    # Check that selections are eligible and belong to the right category.
    selected = ranking.get("selected", {})

    major_ids = {item["story_id"] for item in major}
    hopeful_ids = {item["story_id"] for item in hopeful}

    sentence_1 = selected.get("sentence_1")
    sentence_2 = selected.get("sentence_2")

    if sentence_1 is not None and sentence_1 not in major_ids:
        raise RuntimeError("Sentence 1 selection is not a major candidate.")

    if sentence_2 is not None and sentence_2 not in hopeful_ids:
        raise RuntimeError("Sentence 2 selection is not a hopeful/cultural candidate.")

    if sentence_1 is not None and sentence_1 == sentence_2:
        raise RuntimeError("The same story was selected twice.")

    output = {
        "model": MODEL,
        "input_file": str(INPUT_FILE),
        "candidate_counts": {
            "major_news": len(major),
            "hopeful_cultural": len(hopeful)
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

    print("\nHOPEFUL / CULTURAL RANKING")
    print("-" * 55)

    for item in ranking["hopeful_news_ranking"]:
        print(item["rank"], item["story_id"], "—", item["reason"])

    print("\nSELECTED STORIES")
    print("-" * 55)
    print("Sentence 1:", sentence_1)
    print("Sentence 2:", sentence_2)
    print("\nSaved to", OUTPUT_FILE)


if __name__ == "__main__":
    main()
