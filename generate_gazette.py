
import json
import os
import requests
from pathlib import Path

SELECTION_FILE = Path("gazette_selection.json")
RANKING_FILE = Path("gazette_ranking.json")
OUTPUT_FILE = Path("gazette_news.json")

API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"


def load_selection():
    """
    Load and validate the selected Gazette stories.
    """

    # Load the selection file.
    try:
        with SELECTION_FILE.open(encoding="utf-8") as f:
            selection = json.load(f)
    except FileNotFoundError as e:
        raise ValueError(
            f"Selection file not found: {SELECTION_FILE}"
        ) from e
    except json.JSONDecodeError as e:
        raise ValueError(
            "Selection file contains invalid JSON."
        ) from e

    if not isinstance(selection, dict):
        raise ValueError(
            "Selection file must contain a JSON object."
        )

    # Check that both candidate lists exist.
    candidate_ids = {}

    for category in (
        "major_news_candidates",
        "hopeful_news_candidates"
    ):
        candidates = selection.get(category)

        if not isinstance(candidates, list):
            raise ValueError(
                f"{category} must be a list."
            )

        ids = set()

        for story in candidates:
            if not isinstance(story, dict):
                raise ValueError(
                    f"An entry in {category} is not a JSON object."
                )

            story_id = story.get("story_id")

            if not isinstance(story_id, str) or not story_id.strip():
                raise ValueError(
                    f"A candidate in {category} has an invalid story_id."
                )

            ids.add(story_id)

        candidate_ids[category] = ids

    # Load the ranking file.
    try:
        with RANKING_FILE.open(encoding="utf-8") as f:
            ranking = json.load(f)
    except FileNotFoundError as e:
        raise ValueError(
            f"Ranking file not found: {RANKING_FILE}"
        ) from e
    except json.JSONDecodeError as e:
        raise ValueError(
            "Ranking file contains invalid JSON."
        ) from e

    if not isinstance(ranking, dict):
        raise ValueError(
            "Ranking file must contain a JSON object."
        )

    ranking_data = ranking.get("ranking")

    if not isinstance(ranking_data, dict):
        raise ValueError(
            "Ranking file has no valid ranking object."
        )

    selected = ranking_data.get("selected")

    if not isinstance(selected, dict):
        raise ValueError(
            "Ranking file has no valid selected object."
        )

    # Check the two selected story IDs.
    for key in ("sentence_1", "sentence_2"):
        story_id = selected.get(key)

        if not isinstance(story_id, str) or not story_id.strip():
            raise ValueError(
                f"No valid story ID was selected for {key}."
            )

    if selected["sentence_1"] == selected["sentence_2"]:
        raise ValueError(
            "The same story was selected twice."
        )

    # Check that each story belongs to the correct category.
    if selected["sentence_1"] not in candidate_ids["major_news_candidates"]:
        raise ValueError(
            "Selected major news story was not found in the candidate list."
        )

    if selected["sentence_2"] not in candidate_ids["hopeful_news_candidates"]:
        raise ValueError(
            "Selected hopeful/cultural story was not found in the candidate list."
        )

    return selection, selected


def find_story(data, story_id):
    if not isinstance(data, dict):
        raise ValueError("Story data must be a dictionary.")

    if not isinstance(story_id, str) or not story_id.strip():
        raise ValueError("Story ID must be a non-empty string.")

    for category in (
        "major_news_candidates",
        "hopeful_news_candidates"
    ):
        for story in data[category]:
            if story["story_id"] == story_id:
                return story

    raise ValueError(f"Story not found: {story_id}")


def prepare_story(story):
    if not isinstance(story, dict):
        raise ValueError("Story must be a dictionary.")

    story_id = story.get("story_id")

    if not isinstance(story_id, str) or not story_id.strip():
        raise ValueError("Story must have a non-empty story ID.")

    story_articles = story.get("articles")

    if not isinstance(story_articles, list) or not story_articles:
        raise ValueError(
            f"Story {story_id} must contain at least one article."
        )

    articles = []

    for index, article in enumerate(story_articles):
        if not isinstance(article, dict):
            raise ValueError(
                f"Article {index} in {story_id} must be a dictionary."
            )

        source = article.get("source")
        title = article.get("title")
        description = article.get("description", "")

        if not isinstance(source, str) or not source.strip():
            raise ValueError(
                f"Article {index} in {story_id} has an invalid source."
            )

        if not isinstance(title, str) or not title.strip():
            raise ValueError(
                f"Article {index} in {story_id} has an invalid title."
            )

        if not isinstance(description, str):
            raise ValueError(
                f"Article {index} in {story_id} has an invalid description."
            )

        articles.append({
            "source": source,
            "headline": title,
            "rss_summary": description
        })

    return {
        "story_id": story_id,
        "articles": articles
    }


def check_gazette_fit(text):
    """
    Reproduce the ESP32 Gazette wrapping logic.
    Returns the lines the display would produce.
    """
    if not isinstance(text, str):
        raise ValueError("Gazette text must be a string.")

    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        candidate = f"{current_line} {word}".strip()
        candidate_width = len(candidate) * 9 - 2

        if current_line and candidate_width > 184:
            lines.append(current_line)
            current_line = word
        else:
            current_line = candidate

    if current_line:
        lines.append(current_line)

    fits = (
        len(lines) <= 3
        and all(len(line) * 9 - 2 <= 184 for line in lines)
    )

    return fits, lines

def extract_response_content(result):
    """
    Safely extract the text content from a DeepSeek API response.
    """

    if not isinstance(result, dict):
        raise ValueError(
            "DeepSeek response must be a JSON object."
        )

    choices = result.get("choices")

    if not isinstance(choices, list) or not choices:
        raise ValueError(
            "DeepSeek response contains no choices."
        )

    if not isinstance(choices[0], dict):
        raise ValueError(
            "DeepSeek response contains an invalid choice."
        )

    message = choices[0].get("message")

    if not isinstance(message, dict):
        raise ValueError(
            "DeepSeek response contains no valid message."
        )

    content = message.get("content")

    if not isinstance(content, str) or not content.strip():
        raise ValueError(
            "DeepSeek returned empty or invalid message content."
        )

    return content


def validate_summaries(summaries):
    """
    Validate the AI-generated sentences before they can be saved.
    """
    if not isinstance(summaries, dict):
        raise ValueError("AI response must be a JSON object.")

    for key in ("sentence_1", "sentence_2"):

        if key not in summaries:
            raise ValueError(f"Missing {key} in AI response.")

        text = summaries[key]

        if not isinstance(text, str):
            raise ValueError(f"{key} must be a text string.")

        text = text.strip()
        summaries[key] = text

        if not text:
            raise ValueError(f"{key} is empty.")

        word_count = len(text.split())

        if word_count > 7:
            raise ValueError(
                f"{key} has {word_count} words. Maximum is 7."
            )

        fits, lines = check_gazette_fit(text)

        print(f"\nChecking {key} ({word_count} words):")

        for line in lines:
            print("  " + line)

        if not fits:
            raise ValueError(
                f"{key} does not fit the Gazette display."
            )

        print("  VALID — fits the display.")


def validate_output(output):
    """
    Validate the complete Gazette JSON structure.
    """

    if not isinstance(output, dict):
        raise ValueError("Gazette output must be a JSON object.")

    for key in ("sentence_1", "sentence_2"):
        if key not in output:
            raise ValueError(f"Missing {key} in Gazette output.")

        entry = output[key]

        if not isinstance(entry, dict):
            raise ValueError(f"{key} must be an object.")

        story_id = entry.get("story_id")

        if not isinstance(story_id, str) or not story_id.strip():
            raise ValueError(f"{key} has an invalid story ID.")

        if "text" not in entry:
            raise ValueError(f"{key} has no text field.")

    if output["sentence_1"]["story_id"] == output["sentence_2"]["story_id"]:
        raise ValueError("Both sentences refer to the same story.")

    # Validate the actual sentence text again.
    validate_summaries({
        "sentence_1": output["sentence_1"]["text"],
        "sentence_2": output["sentence_2"]["text"]
    })

    if not isinstance(output.get("usage"), dict):
        raise ValueError("Usage information must be a JSON object.")

    print("\nComplete Gazette output is valid.")


def generate_summaries(stories):
    api_key = os.environ.get("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    
    prompt = """
    You are writing two very short news sentences for the Little Owl Gazette.

    Write exactly one sentence for each supplied story.

    DISPLAY LIMITS:
    - Each sentence must fit within THREE lines on a 200x200 ePaper display.
    - The three-line limit is absolute; word count alone does not guarantee a fit.
    - Each line has approximately 20 characters available, but available space depends on word lengths.
    - Aim for 4-5 words per sentence; never exceed 7.
    - Prefer short words and natural phrasing.
    - Avoid long words when a shorter equivalent is available.
    - Avoid words longer than 10 characters unless essential.
    - Do not use more words than necessary.
    - The sentence must be complete and understandable within these limits.
    - Never leave the reader expecting a missing final word.

    EDITORIAL STYLE:
    - Concise, clear and factual.
    - Preserve the central event and its essential meaning.
    - Prefer straightforward language.
    - Do not use introductory phrases or commentary.
    - Do not use sensationalist language.
    - Write natural, grammatically complete English.
    - Preserve important names and identifying details.
    - Prefer concise but meaningful sentences over compressed headlines.

    FACTUAL RULES:
    - Use ONLY the supplied headlines and RSS summaries.
    - Do not introduce facts from your own knowledge.
    - Do not speculate about causes, consequences or future developments.
    - Do not invent explanations that the sources do not provide.
    - Where reports differ, use wording supported by the supplied material.
    - Do not combine separate developments into one sentence.

    Return valid JSON in exactly this structure:

    {
      "sentence_1": "...",
      "sentence_2": "..."
    }

    Do not include Markdown or any explanation.
    """


    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": prompt
            },
            {
                "role": "user",
                "content": json.dumps(stories, ensure_ascii=False)
            }
        ],
        "temperature": 0.2
    }

    response = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=90
    )

    response.raise_for_status()

    try:
        result = response.json()
    except ValueError as e:
        raise ValueError(
            "DeepSeek returned a response that was not valid JSON."
        ) from e

    content = extract_response_content(result)

    # Handle possible JSON code fences.
    content = content.strip()
    if content.startswith("```"):
        content = content.split("\n", 1)[1]
        content = content.rsplit("```", 1)[0].strip()

    try:
        summaries = json.loads(content)
    except json.JSONDecodeError as e:
        raise ValueError(
            "DeepSeek returned text that was not valid Gazette JSON."
        ) from e

    validate_summaries(summaries)
    usage = result.get("usage", {})

    if not isinstance(usage, dict):
        raise ValueError(
            "DeepSeek usage information must be a JSON object."
        )
    return summaries, usage

def main():
    data, selected_stories = load_selection()

    selected = {}

    for sentence, story_id in selected_stories.items():
        story = find_story(data, story_id)
        selected[sentence] = prepare_story(story)

    summaries, usage = generate_summaries(selected)

    output = {
        "sentence_1": {
            "story_id": selected_stories["sentence_1"],
            "text": summaries["sentence_1"]
        },
        "sentence_2": {
            "story_id": selected_stories["sentence_2"],
            "text": summaries["sentence_2"]
        },
        "usage": usage
    }

    validate_output(output)

    temporary_file = OUTPUT_FILE.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # Read back the temporary file.
    with temporary_file.open(encoding="utf-8") as f:
        saved_output = json.load(f)

    # Validate the actual saved contents.
    validate_output(saved_output)

    # Replace the previous output only after all checks pass.
    temporary_file.replace(OUTPUT_FILE)

    print("\nLITTLE OWL — GAZETTE NEWS")
    print("=" * 50)
    print("\nSENTENCE 1:")
    print(output["sentence_1"]["text"])
    print("\nSENTENCE 2:")
    print(output["sentence_2"]["text"])
    print("\nSaved to", OUTPUT_FILE)

if __name__ == "__main__":
    main()
