
import os
import json
import requests
from datetime import datetime
from api_helpers import call_api_with_retries


API_KEY = os.getenv("DEEPSEEK_API_KEY")
API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"

BATCH_SIZE = 10


SYSTEM_PROMPT = """
You are an experienced international news editor working for
a carefully curated daily news publication called Little Owl.

Your task is to evaluate international news stories for possible
inclusion in a short daily news digest.

IMPORTANT SOURCE RESTRICTIONS:

Use ONLY the headlines and descriptions supplied in the input.

Do not open links, search the internet, use outside knowledge,
or invent missing context.

If the supplied information does not explain why a story matters,
say that there is insufficient context.

EDITORIAL PRINCIPLES:

Evaluate each story using these five criteria.

1. SIGNIFICANCE
Does this story tell us something meaningful beyond the immediate
incident? Does it represent an important development?

2. CONTEXT
Do the supplied headlines and descriptions explain what happened
and why it matters?

3. HUMAN RELEVANCE
Does the story help readers understand consequences for people,
societies, countries, cultures or the environment?

4. INTEREST
Does it reveal something unusual, meaningful, surprising
or thought-provoking?

5. COMMUNICATION
Is the reporting clear and informative?
Avoid sensationalism, isolated casualty figures and disconnected
lists of unrelated facts.

RELATED DEVELOPMENTS:

Some stories include related_developments: articles from other
publishers covering reactions, consequences, background or other
aspects of the same wider event.

Use this information when assessing the significance and context
of the central story.

Consider whether the related coverage shows that the event has
wider international, political or human consequences.

Do not treat every related article as a report of the central event.
Distinguish between direct reporting, aftermath, reactions,
background and roundups.

Related coverage can strengthen the assessment of a story, but
do not claim that different articles independently confirm the
same facts unless their content supports that conclusion.

Use only the supplied headlines and descriptions.

SOURCE PREFERENCES:

Little Owl has the following source preferences:

PRIMARY:
- NPR
- NPR News
- France 24

SUPPLEMENTARY:
- Al Jazeera
- Al Jazeera English
- Deutsche Welle

Other publishers are not currently preferred.

Use source preference as a secondary consideration only.

A story from a supplementary or other source can still be
editorially valuable.

A story from a primary source is not automatically valuable.

Multiple articles about the same event do not automatically
make that event more important.

Do not treat multiple articles from the same publisher
as independent confirmation.

EDITORIAL DECISION:

Choose one:

CONSIDER
The story appears suitable for further editorial consideration.

REJECT
The story does not meet the editorial principles.

INSUFFICIENT_CONTEXT
The supplied headlines and descriptions do not provide
enough information to judge the story fairly.

OUTPUT:

Return valid JSON only.

Use exactly this structure:

{
  "assessments": [
    {
      "story_id": "STORY_001",
      "significance": "Brief assessment",
      "context": "Brief assessment",
      "human_relevance": "Brief assessment",
      "interest": "Brief assessment",
      "communication": "Brief assessment",
      "decision": "CONSIDER",
      "reason": "Explanation of the editorial decision",
      "suggested_angle": "The most meaningful aspect to communicate to readers"
    }
  ]
}

Assess every supplied story exactly once.

Use the exact story IDs.

Do not invent facts or details.
Do not write the final news summaries yet.
"""


def load_candidates():
    with open(
        "editorial_candidates.json",
        "r",
        encoding="utf-8"
    ) as file:
        data = json.load(file)

    return data


def prepare_batch(stories):
    prepared = []

    for story in stories:
        articles = []

        for article in story.get("articles", []):
            articles.append({
                "source": article.get("source", ""),
                "source_category": article.get("source_category", ""),
                "title": article.get("title", ""),
                "description": article.get("description", ""),
                "published": article.get("published", ""),
                "editorial_role": article.get("editorial_role", "")
            })

        prepared.append({
            "story_id": story.get("story_id", ""),
            "event": story.get("event", ""),
            "group_type": story.get("group_type", ""),
            "grouping_confidence": story.get(
                "grouping_confidence", ""
            ),
            "source_profile": story.get("source_profile", {}),
            "related_developments": story.get(
                "related_developments", []
            ),
            "articles": articles
        })

    return prepared


def assess_batch(stories, batch_number, total_batches):
    headers = {
        "Authorization": "Bearer " + API_KEY,
        "Content-Type": "application/json"
    }

    user_prompt = (
        f"Assess the following batch of stories "
        f"({batch_number} of {total_batches}).\n\n"
        + json.dumps(
            prepare_batch(stories),
            ensure_ascii=False,
            indent=2
        )
    )

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "response_format": {
            "type": "json_object"
        },
        "stream": False
    }

    response = call_api_with_retries(API_URL, payload, headers)

    result = response.json()
    answer = result["choices"][0]["message"]["content"]

    classification = json.loads(answer)

    return classification, result.get("usage", {})


def main():
    if not API_KEY:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    data = load_candidates()
    stories = data.get("stories", [])

    if not stories:
        raise RuntimeError("No stories found in editorial_candidates.json.")

    batches = [
        stories[i:i + BATCH_SIZE]
        for i in range(0, len(stories), BATCH_SIZE)
    ]

    all_assessments = []
    batch_results = []
    total_usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0
    }

    print("\nLITTLE OWL — EDITORIAL ASSESSMENT")
    print("=" * 60)
    print("Stories to assess:", len(stories))
    print("Batch size:", BATCH_SIZE)
    print("Total batches:", len(batches))

    for number, batch in enumerate(batches, start=1):
        print(
            f"\nProcessing batch {number}/{len(batches)} "
            f"({len(batch)} stories)..."
        )

        assessment, usage = assess_batch(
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

        print("Batch complete.")

        for item in results:
            print(
                item["story_id"],
                "—",
                item.get("decision", "UNKNOWN")
            )

    output = {
        "created": datetime.now().isoformat(),
        "model": MODEL,
        "story_count": len(stories),
        "batch_size": BATCH_SIZE,
        "batch_count": len(batches),
        "source_preferences": data.get(
            "source_preferences", {}
        ),
        "batch_results": batch_results,
        "usage": total_usage,
        "assessments": all_assessments,
        "original_stories": stories
    }

    with open(
        "editorial_assessment.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    print("\nASSESSMENT COMPLETE")
    print("=" * 60)

    decisions = {}

    for item in all_assessments:
        decision = item.get("decision", "UNKNOWN")
        decisions[decision] = decisions.get(decision, 0) + 1

    for decision, count in decisions.items():
        print(decision + ":", count)

    print("\nToken usage:", total_usage)
    print("\nSaved to editorial_assessment.json")


if __name__ == "__main__":
    main()
