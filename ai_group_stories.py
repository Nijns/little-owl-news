import os
import json
import re
from html.parser import HTMLParser
from datetime import datetime
from api_helpers import call_api_with_retries


API_KEY = os.getenv("DEEPSEEK_API_KEY")
API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"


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


def load_articles():
    with open("articles.json", "r", encoding="utf-8") as file:
        articles = json.load(file)

    prepared = []

    for number, article in enumerate(articles, start=1):
        prepared.append({
            "id": number,
            "source": article.get("source", ""),
            "title": article.get("title", ""),
            "description": clean_description(
                article.get("description", "")
            )
        })

    return prepared


def classify_stories(articles):
    system_prompt = """
    You are an experienced international news editor.

    Your task is to identify articles that report on the SAME SPECIFIC EVENT.

    Be conservative. Accurate classification is more important than
    creating large groups.

    CLASSIFICATIONS:

    SAME:
    Two or more articles report on the same identifiable event,
    incident, decision or occurrence.

    RELATED:
    Articles concern the same broader story, conflict, policy or
    political situation, but describe different events or developments.

    DIFFERENT:
    Articles concern unrelated events or subjects.

    UNCERTAIN:
    There is insufficient information to decide.

    STRICT EDITORIAL RULES:

    1. Sharing a country, conflict, person or organisation does not
   make two articles reports of the same event.

    2. A government decision and a court ruling responding to that
   decision are RELATED, not SAME.

    3. A warning about a possible future event and a report of an
   event that has already happened are RELATED, not SAME.

    4. Background articles, opinion pieces and explainers should not
   automatically be grouped with reports of the event they discuss.

    5. Different incidents in the same conflict must remain separate.

    6. An article about the aftermath of an event may be SAME if it
   clearly reports consequences of that exact event.

    7. Do not infer that two events are identical just because they
   have similar casualty figures or involve the same organisation.

    8. Only create a SAME group when the available evidence supports it.

    9. A group must contain at least two articles.

    10. Articles from the same publisher must not be counted as
    independent sources.

        MULTILINGUAL REPORTING:

    1. Articles may be written in different languages, including
    English, German and French.

    2. Understand and compare the meaning of articles across
    languages. Do not rely only on matching words or phrases.

    3. A difference in language is never, by itself, a reason
    to classify two articles as RELATED or DIFFERENT.

    4. Compare the underlying event, people, places, decisions
    and developments, regardless of the language used.

    5. Translate and interpret foreign-language headlines and
    descriptions as needed for classification.

    6. Write all event descriptions, relationships and reasons
    in clear English.

    7. Preserve the original article titles and descriptions.
    Do not translate or rewrite the supplied article data.

    For every article, assign one editorial role:

    EVENT_REPORT
    BACKGROUND
    PREVIEW
    REACTION
    AFTERMATH
    ROUNDUP
    UNCLEAR

    Return valid JSON only, using this structure:

    {
      "same_event_groups": [
        {
          "article_ids": [1, 2],
          "event": "Short description of the specific event",
          "confidence": "high",
          "reason": "Why these articles report the same event"
        }
      ],
      "related_pairs": [
        {
          "article_ids": [3, 4],
          "relationship": "Description of their broader connection",
          "reason": "Why these are different developments"
        }
      ],
      "uncertain_pairs": [
        {
          "article_ids": [5, 6],
          "reason": "Why the relationship is unclear"
        }
      ],
      "article_roles": [
        {
          "article_id": 1,
          "role": "EVENT_REPORT",
          "reason": "Brief explanation of the article's editorial role"
        }
      ]
    }

    Use the exact article IDs supplied.

    Do not invent facts or details.
    Do not force articles into groups.
    Do not repeat the same pair in multiple categories.
    Do not count multiple articles from one publisher as independent
    confirmation.
    """

    user_prompt = (
        "Compare the following international news articles.\n\n"
        + json.dumps(articles, ensure_ascii=False, indent=2)
    )

    headers = {
        "Authorization": "Bearer " + API_KEY,
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {"type": "json_object"},
        "stream": False
    }

    response = call_api_with_retries(API_URL, payload, headers)

    if not response.ok:
        print("\nDEEPSEEK SERVER ERROR")
        print("HTTP status:", response.status_code)
        print("Response:", response.text[:3000])
        raise RuntimeError("DeepSeek API request failed.")

    result = response.json()

    print("\nDEEPSEEK RESPONSE DIAGNOSTICS")
    print("Response keys:", list(result.keys()))
    print("Usage:", result.get("usage", {}))

    if not result.get("choices"):
        raise RuntimeError("DeepSeek returned no choices.")

    choice = result["choices"][0]
    message = choice.get("message")

    print("Finish reason:", choice.get("finish_reason"))

    if not isinstance(message, dict):
        raise RuntimeError("DeepSeek returned no valid message object.")

    answer = message.get("content")

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("DeepSeek returned empty or invalid content.")

    return json.loads(answer), result.get("usage", {})

def main():
    if not API_KEY:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    articles = load_articles()

    print("\nLITTLE OWL — AI STORY CLASSIFICATION")
    print("=" * 60)
    print("Articles to compare:", len(articles))
    print("Sending articles to DeepSeek...")

    classification, usage = classify_stories(articles)

    output = {
        "created": datetime.now().isoformat(),
        "article_count": len(articles),
        "articles": articles,
        "classification": classification,
        "usage": usage
    }

    with open("ai_story_groups.json", "w", encoding="utf-8") as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    groups = classification.get("same_event_groups", [])
    related = classification.get("related_pairs", [])
    uncertain = classification.get("uncertain_pairs", [])

    print("\nCLASSIFICATION COMPLETE")
    print("=" * 60)
    print("Same-event groups:", len(groups))
    print("Related pairs:", len(related))
    print("Uncertain pairs:", len(uncertain))

    for number, group in enumerate(groups, start=1):
        print("\nSAME EVENT GROUP", number)
        print("Event:", group.get("event", ""))
        print("Article IDs:", group.get("article_ids", []))
        print("Reason:", group.get("reason", ""))

    print("\nToken usage:", usage)
    print("\nSaved results to ai_story_groups.json")


if __name__ == "__main__":
    main()
