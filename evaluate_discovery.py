import json
from datetime import datetime
from pathlib import Path

import evaluate_stories as evaluator


INPUT_FILE = Path("discovery_articles.json")
OUTPUT_FILE = Path("discovery_assessment.json")


SYSTEM_PROMPT = """
You are an experienced editor working for Little Owl,
a carefully curated daily publication.

Your task is to evaluate articles for a daily
CULTURE & DISCOVERY section.

IMPORTANT SOURCE RESTRICTIONS:

Use ONLY the headlines and descriptions supplied.

Do not open links, search the internet, use outside
knowledge, or invent missing context.

If the supplied information does not explain why
a story matters, say that there is insufficient context.

EDITORIAL SCOPE:

Suitable subjects include:

- Archaeology, history and historical discoveries
- Cultural heritage and its preservation
- Literature, art, music, film and architecture
- Languages, traditions and traditional crafts
- Scientific and technological discoveries
- Nature, wildlife and the environment
- Communities and meaningful human-interest stories

A story does not need to be explicitly positive
or globally important.

Look for stories that offer readers something
meaningful, interesting, distinctive or thought-provoking.

EDITORIAL CRITERIA:

Evaluate each story using these five criteria.

1. SIGNIFICANCE
Does this story reveal something meaningful
about culture, history, science, nature or humanity?

2. CONTEXT
Do the supplied headline and description explain
what happened and why it matters?

3. HUMAN RELEVANCE
Does the story help readers understand people,
societies, cultures, knowledge or the natural world?

4. INTEREST
Does it reveal something unusual, meaningful,
surprising or thought-provoking?

5. COMMUNICATION
Is the reporting clear and informative?
Is there enough substance to communicate the story
in a very short daily news sentence?

EDITORIAL DECISION:

Choose one:

CONSIDER
The story appears suitable for further consideration.

REJECT
The story does not meet the editorial principles.

INSUFFICIENT_CONTEXT
The supplied information does not provide
enough information to judge the story fairly.

OUTPUT:

Return valid JSON only.

Use exactly this structure:

{
  "assessments": [
    {
      "story_id": "DISC_001",
      "significance": "Brief assessment",
      "context": "Brief assessment",
      "human_relevance": "Brief assessment",
      "interest": "Brief assessment",
      "communication": "Brief assessment",
      "decision": "CONSIDER",
      "reason": "Explanation of the editorial decision",
      "suggested_angle": "The most meaningful aspect to communicate"
    }
  ]
}

Assess every supplied story exactly once.

Use the exact story IDs.

Do not invent facts or details.
Do not write the final news summaries yet.
"""


def load_articles():
    with INPUT_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def prepare_stories(articles):
    stories = []

    for number, article in enumerate(articles, start=1):
        stories.append({
            "story_id": f"DISC_{number:03d}",
            "event": article.get("title", ""),
            "group_type": "SINGLE_ARTICLE",
            "articles": [article]
        })

    return stories


def main():
    if not evaluator.API_KEY:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    articles = load_articles()

    if not articles:
        raise RuntimeError("No discovery articles found.")

    stories = prepare_stories(articles)

    # Reuse the existing evaluator's API and batching functions,
    # but use the Culture & Discovery editorial prompt.
    evaluator.SYSTEM_PROMPT = SYSTEM_PROMPT

    batches = [
        stories[i:i + evaluator.BATCH_SIZE]
        for i in range(0, len(stories), evaluator.BATCH_SIZE)
    ]

    all_assessments = []
    batch_results = []

    total_usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0
    }

    print("\nLITTLE OWL — CULTURE & DISCOVERY ASSESSMENT")
    print("=" * 60)
    print("Articles to assess:", len(stories))
    print("Batch size:", evaluator.BATCH_SIZE)
    print("Total batches:", len(batches))

    for number, batch in enumerate(batches, start=1):

        print(
            f"\nProcessing batch {number}/{len(batches)} "
            f"({len(batch)} articles)..."
        )

        assessment, usage = evaluator.assess_batch(
            batch,
            number,
            len(batches)
        )

        results = assessment.get("assessments", [])

        expected_ids = {
            story["story_id"] for story in batch
        }

        returned_ids = [
            item.get("story_id") for item in results
        ]

        if (
            len(returned_ids) != len(expected_ids)
            or set(returned_ids) != expected_ids
        ):
            raise RuntimeError(
                f"Batch {number} returned missing, duplicate "
                "or unexpected story IDs. "
                "No final output file was saved."
            )

        all_assessments.extend(results)

        batch_results.append({
            "batch": number,
            "story_count": len(batch),
            "usage": usage
        })

        for key in total_usage:
            total_usage[key] += usage.get(key, 0)

        for item in results:
            print(
                item["story_id"],
                "—",
                item.get("decision", "UNKNOWN")
            )

    output = {
        "created": datetime.now().isoformat(),
        "model": evaluator.MODEL,
        "story_count": len(stories),
        "batch_size": evaluator.BATCH_SIZE,
        "batch_count": len(batches),
        "batch_results": batch_results,
        "usage": total_usage,
        "assessments": all_assessments,
        "original_stories": stories
    }

    OUTPUT_FILE.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nASSESSMENT COMPLETE")
    print("=" * 60)

    decisions = {}

    for item in all_assessments:
        decision = item.get("decision", "UNKNOWN")
        decisions[decision] = decisions.get(decision, 0) + 1

    for decision, count in decisions.items():
        print(decision + ":", count)

    print("\nToken usage:", total_usage)
    print("\nSaved to", OUTPUT_FILE)


if __name__ == "__main__":
    main()
