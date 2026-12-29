# Little Owl News

The news service behind the Little Owl Gazette, a tiny daily news companion displayed on a Waveshare ESP32-S3 ePaper device.

## What it does

Little Owl selects two short news stories each day:

1. **Major World News** — an important event happening in the world.
2. **Culture & Discovery** — a story that offers a glimpse into culture, history, archaeology, science, technology, nature, heritage, creativity or meaningful human-interest.

Each story is condensed into one short English sentence, designed to fit the small ePaper display.

The Gazette is intended as a small daily glimpse of the wider world, not a replacement for reading the news in greater depth.

## News collection

Little Owl uses two separate collection pipelines.

### General News

General news articles are collected from the previous 12 hours.

Sources:

- NPR News
- France 24
- BBC World
- Tagesschau Ausland
- The Guardian – World

### Culture & Discovery

Culture & Discovery articles are collected from the previous 24 hours.

Sources:

- ScienceDaily – Top Science
- BBC Science & Environment
- HeritageDaily – Archaeology
- Euronews – Culture

## Editorial pipeline

The two types of stories follow separate collection and assessment paths before coming together for final ranking and selection.

### 1. Major World News

1. **Collection** — retrieve recent articles from the general-news RSS feeds.
2. **Grouping** — identify articles covering the same underlying event, including related coverage in different languages.
3. **Preparation** — create editorial candidates from grouped and individual articles.
4. **Assessment** — evaluate the candidates for significance, context and relevance.
5. **Eligibility** — a major-news candidate must have coverage from at least three distinct publishers.

Related coverage can contribute to a candidate's publisher count when it reports on the event, its aftermath or reactions. Background articles and roundups do not count towards this requirement.

### 2. Culture & Discovery

1. **Collection** — retrieve articles from the dedicated Culture & Discovery RSS feeds.
2. **Preparation** — create individual editorial candidates.
3. **Assessment** — evaluate their quality, relevance and suitability for the Gazette.

Culture & Discovery candidates do not need coverage from three publishers. They are assessed on their own editorial merits.

### 3. Final selection

The assessed candidates from both pipelines are brought together for ranking.

The selection process identifies:
- One eligible major-news story.
- One suitable Culture & Discovery story.
The two candidate pools remain separate during assessment. Final selection should avoid choosing the same story twice.

### 4. Sentence generation

The selected stories are passed through the same final generation process.

DeepSeek is used to create two concise English sentences. The generated sentences are checked for length and display fit before publication.

## Automation and publication

The daily pipeline is automated through GitHub Actions.

The workflow:
1. Collection
2. Grouping (general news)
3. Candidate preparation
4. Separate editorial assessments
5. Candidate eligibility and selection preparation
6. Combined ranking and final selection
7. Sentence generation and display-fit validation
The ESP32 firmware retrieves the published file from the repository's `main` branch and displays the two sentences on the ePaper screen.

## Project files

| Script | Purpose |
|---|---|
| `news_collector.py` | Collects general-news RSS articles |
| `discovery_collector.py` | Collects Culture & Discovery RSS articles |
| `ai_group_stories.py` | Groups general-news articles covering the same event |
| `prepare_editorial_candidates.py` | Prepares general-news candidates for assessment |
| `evaluate_stories.py` | Assesses general-news candidates |
| `evaluate_discovery.py` | Assesses Culture & Discovery candidates |
| `select_gazette_stories.py` | Selects eligible candidates for the Gazette |
| `rank_gazette_candidates.py` | Ranks candidates and chooses the two stories |
| `generate_gazette.py` | Coordinates the pipeline and generates the final Gazette |
| `api_helpers.py` | Provides shared API functionality |

## Output

The final output is:

`gazette_news.json`

It contains the two selected sentences and associated story information, along with API usage information.

The file is published in the repository and retrieved by the Little Owl device.

## Running locally

Create and activate a Python virtual environment, install the required dependencies, and provide a DeepSeek API key through the environment variable:

`DEEPSEEK_API_KEY`

The main pipeline is run through:

`python generate_gazette.py`

Keep API keys and other secrets out of the repository.

## Design principle

Little Owl is intended as a small daily glimpse of the wider world — combining awareness of important events with the richness of culture, discovery and human creativity.