# Little Owl News

The news service behind the Little Owl Gazette, a tiny daily news companion displayed on an ESP32-S3 ePaper device.

## What it does

Little Owl selects two short news stories each day:

1. **A major news story** — an important event happening in the world.
2. **A hopeful or culturally meaningful story** — a positive development, cultural achievement, or story that offers a different perspective.

Each story is condensed into one short sentence, designed to fit the small ePaper display.

## News sources

The service collects RSS articles from:

- NPR News
- France 24
- BBC World
- Deutsche Welle
- The Guardian – World

Articles are collected from the previous 24 hours.

## Editorial pipeline

The news selection process consists of several stages:

1. **Collection** — retrieve recent articles from RSS feeds.
2. **Grouping** — identify articles covering the same event.
3. **Preparation** — create editorial candidates from grouped and individual articles.
4. **Assessment** — evaluate significance, context, relevance and emotional character.
5. **Selection** — identify eligible major and hopeful/cultural stories.
6. **Ranking** — compare candidates and select the two stories.
7. **Generation** — create two short sentences and check their display fit.

DeepSeek Flash is used for the AI-assisted editorial stages.

## Project files

| Script                            | Purpose                                 |
|-----------------------------------|-----------------------------------------|
| `news_collector.py`               | Collects recent RSS articles            |
| `ai_group_stories.py`             | Groups articles covering the same event |
| `prepare_editorial_candidates.py` | Prepares stories for assessment         |
| `evaluate_stories.py`             | Assesses editorial candidates           |
| `select_gazette_stories.py`       | Selects eligible candidates             |
| `rank_gazette_candidates.py`      | Ranks and chooses stories               |
| `generate_gazette.py`             | Generates the final two sentences       |

## Output

The final output is:

`gazette_news.json`

This file is published in the repository and retrieved by the Little Owl device.

The ESP32 firmware uses the published JSON file to display the daily news.

## Running locally

Create and activate a Python virtual environment, install the required dependencies, and provide a DeepSeek API key through the environment variable:

`DEEPSEEK_API_KEY`

The pipeline scripts are run in the order listed above.

Keep API keys and other secrets out of the repository.

## Design principle

Little Owl is intended as a small daily glimpse of the wider world — combining awareness of important events with stories that offer hope, culture and human perspective.